"""
FastAPI router for KOC Test Video (Phase 7).
prefix="/videos", tags=["KOC Test Video"]
"""

import json
import logging
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified
from typing import Annotated

from app.database import get_db
from app.core.config import settings
from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.models.schemas import (
    GenerateTestVideoRequest,
    GenerateTestVideoResponse,
    TaskStatusResponse,
    TestVideoManifest,
    ConfirmTestVideoRequest,
    KOCProfileResponse,
)
from app.celery_app import celery_app
from app.koc_studio.workers.test_video_worker import generate_test_video_task

logger = logging.getLogger("video_router")

router = APIRouter(prefix="/videos", tags=["KOC Test Video"])


# ── Helpers ──────────────────────────────────────────────────────────────────

async def _get_koc_or_404(koc_id: UUID, db: AsyncSession) -> KOCProfile:
    result = await db.execute(select(KOCProfile).where(KOCProfile.id == koc_id))
    koc: KOCProfile | None = result.scalar_one_or_none()
    if koc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"KOC {koc_id} not found",
        )
    return koc


def _koc_dir(koc_id: UUID) -> Path:
    return Path(settings.STORAGE_BASE_PATH) / str(koc_id)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/{koc_id}/generate-test-video",
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        400: {"description": "Prerequisite phases not passed"},
        404: {"description": "KOC not found"},
        500: {"description": "Internal server error"},
    },
    summary="Dispatch Celery task to render a 9:16 KOC test video",
)
async def generate_test_video(
    koc_id: UUID,
    body: GenerateTestVideoRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> GenerateTestVideoResponse:
    """
    Non-blocking endpoint.  Dispatches a Celery task immediately.
    Poll `/videos/{koc_id}/status/{task_id}` to track progress.
    """
    koc = await _get_koc_or_404(koc_id, db)

    # Quick pre-validation — full validation happens inside the worker
    phase_status: dict = koc.phase_status or {}
    required = ["phase_2", "phase_3", "phase_5", "phase_6"]
    missing = [p for p in required if phase_status.get(p) != "passed"]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot generate test video — phases not passed: {missing}",
        )

    try:
        task = generate_test_video_task.delay(
            str(koc_id),
            body.model_dump(),
        )
    except Exception:
        logger.exception("Failed to dispatch generate_test_video_task for KOC %s", koc_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to dispatch render task",
        )

    return GenerateTestVideoResponse(
        task_id=task.id,
        koc_id=koc_id,
        message="Test video render task dispatched. Poll /status/{task_id} for progress.",
        estimated_time_seconds=120,
    )


@router.get(
    "/{koc_id}/status/{task_id}",
    responses={
        404: {"description": "KOC not found"},
        500: {"description": "Internal server error"},
    },
    summary="Poll Celery task status for test video generation",
)
async def get_task_status(
    koc_id: UUID,
    task_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TaskStatusResponse:
    await _get_koc_or_404(koc_id, db)  # Validate KOC exists

    try:
        result = celery_app.AsyncResult(task_id)
        return TaskStatusResponse(
            task_id=task_id,
            status=result.state,
            result=result.result if result.state == "SUCCESS" else None,
            error=str(result.result) if result.state == "FAILURE" else None,
        )
    except Exception:
        logger.exception("Error fetching task status %s", task_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch task status",
        )


@router.get(
    "/{koc_id}/test-video",
    responses={
        404: {"description": "KOC not found or test video not yet rendered"},
        500: {"description": "Internal server error"},
    },
    summary="Stream the rendered KOC test video (MP4)",
)
async def get_test_video(
    koc_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FileResponse:
    koc = await _get_koc_or_404(koc_id, db)

    video_filename: str | None = (koc.asset_paths or {}).get("koc_test_video")
    if not video_filename:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test video not found. Generate it first.",
        )

    # Path traversal guard
    if ".." in video_filename or "/" in video_filename or "\\" in video_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename",
        )

    video_path = _koc_dir(koc_id) / "videos" / video_filename
    if not video_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Video file not found on disk: {video_filename}",
        )

    return FileResponse(path=str(video_path), media_type="video/mp4", filename=video_filename)


@router.get(
    "/{koc_id}/manifest",
    responses={
        404: {"description": "KOC not found or no manifest yet"},
        500: {"description": "Internal server error"},
    },
    summary="Return the latest test video manifest JSON",
)
async def get_manifest(
    koc_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TestVideoManifest:
    koc = await _get_koc_or_404(koc_id, db)

    manifest_filename: str | None = (koc.asset_paths or {}).get("test_video_manifest")
    if not manifest_filename:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No test video manifest found. Generate a test video first.",
        )

    # Path traversal guard
    if ".." in manifest_filename or "/" in manifest_filename or "\\" in manifest_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename",
        )

    manifest_path = _koc_dir(koc_id) / "videos" / manifest_filename
    if not manifest_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Manifest file not found on disk: {manifest_filename}",
        )

    try:
        return TestVideoManifest.model_validate(
            json.loads(manifest_path.read_text(encoding="utf-8"))
        )
    except Exception:
        logger.exception("Failed to parse manifest %s", manifest_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to read manifest file",
        )


@router.post(
    "/{koc_id}/confirm-test-video",
    responses={
        400: {"description": "Video not accepted or not yet generated"},
        404: {"description": "KOC not found"},
        500: {"description": "Internal server error"},
    },
    summary="User confirms the test video — marks phase_7 as passed",
)
async def confirm_test_video(
    koc_id: UUID,
    body: ConfirmTestVideoRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> KOCProfileResponse:
    koc = await _get_koc_or_404(koc_id, db)

    if not body.accepted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Video not accepted. Regenerate or adjust settings.",
        )

    # Must have a test video on disk
    video_filename: str | None = (koc.asset_paths or {}).get("koc_test_video")
    if not video_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No test video found. Generate one first.",
        )

    phase_status: dict = dict(koc.phase_status or {})
    phase_status["phase_7"] = "passed"
    koc.phase_status = phase_status
    flag_modified(koc, "phase_status")

    try:
        await db.commit()
        await db.refresh(koc)
    except Exception:
        logger.exception("DB error confirming test video for KOC %s", koc_id)
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error",
        )

    return KOCProfileResponse.model_validate(koc)
