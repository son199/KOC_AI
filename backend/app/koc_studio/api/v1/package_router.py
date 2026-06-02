"""
FastAPI router for KOC Package Export (Phase 8).

Prefix: /packages
Tags:   KOC Package Export
"""

import logging
from typing import Annotated
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database import get_db
from app.koc_studio.models.schemas import ExportKOCPackageResponse
from app.koc_studio.services import koc_package_service

logger = logging.getLogger("package_router")

router = APIRouter(prefix="/packages", tags=["KOC Package Export"])

DBSession = Annotated[AsyncSession, Depends(get_db)]


# ── GET /{koc_id}/readiness ──────────────────────────────────────────────────

@router.get(
    "/{koc_id}/readiness",
    responses={
        404: {"description": "KOC not found"},
    },
)
async def check_readiness(
    koc_id: str,
    db: DBSession,
) -> ExportKOCPackageResponse:
    """
    Check whether all phases and assets are in place for a package export.
    Does not write any files.
    """
    try:
        return await koc_package_service.validate_package(koc_id=koc_id, db=db)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# ── POST /{koc_id}/build ─────────────────────────────────────────────────────

@router.post(
    "/{koc_id}/build",
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "KOC not found"},
        422: {"description": "Validation error"},
    },
)
async def build_package(
    koc_id: str,
    db: DBSession,
) -> ExportKOCPackageResponse:
    """
    Build the KOC JSON package and write it to disk.
    Does not require all phases to be passed — use /readiness to check first.
    Returns ready=True only when all required phases and assets are present.
    """
    try:
        return await koc_package_service.build_package(koc_id=koc_id, db=db)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Error building package for KOC %s", koc_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Package build failed",
        ) from exc


# ── GET /{koc_id}/download-json ──────────────────────────────────────────────

@router.get(
    "/{koc_id}/download-json",
    responses={
        404: {"description": "Package JSON not built yet"},
    },
)
async def download_json(koc_id: str) -> FileResponse:
    """
    Download the KOC JSON package file.
    Calls /build first if the file does not exist yet.
    """
    package_path = Path(settings.STORAGE_BASE_PATH) / koc_id / "package" / "koc_package.json"

    # Validate path stays within STORAGE_BASE_PATH (no traversal)
    try:
        package_path.resolve().relative_to(Path(settings.STORAGE_BASE_PATH).resolve())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid koc_id",
        ) from exc

    if not package_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Package JSON not found. Call POST /build first.",
        )

    return FileResponse(
        path=str(package_path),
        media_type="application/json",
        filename=f"koc_{koc_id}_package.json",
    )


# ── GET /{koc_id}/download-zip ───────────────────────────────────────────────

@router.get(
    "/{koc_id}/download-zip",
    responses={
        404: {"description": "KOC not found"},
        500: {"description": "ZIP export failed"},
    },
)
async def download_zip(koc_id: str, db: DBSession) -> FileResponse:
    """
    Build and download the full KOC export ZIP (JSON package + all binary assets).
    """
    try:
        result = await koc_package_service.export_package_zip(koc_id=koc_id, db=db)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Error exporting ZIP for KOC %s", koc_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="ZIP export failed",
        ) from exc

    if not result.zip_path:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="ZIP path not returned",
        )

    zip_path = Path(result.zip_path)
    if not zip_path.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="ZIP file was not created",
        )

    return FileResponse(
        path=str(zip_path),
        media_type="application/zip",
        filename=f"koc_{koc_id}_export.zip",
    )


# ── POST /{koc_id}/mark-ready ─────────────────────────────────────────────────

@router.post(
    "/{koc_id}/mark-ready",
    responses={
        404: {"description": "KOC not found"},
        409: {"description": "Not all required phases passed"},
    },
)
async def mark_ready(
    koc_id: str,
    db: DBSession,
) -> ExportKOCPackageResponse:
    """
    Validate readiness and, if fully ready, set phase_status['phase_8'] = 'passed'.
    Returns 409 if any required phases or assets are still missing.
    """
    from sqlalchemy import select
    from sqlalchemy.orm.attributes import flag_modified
    from app.koc_studio.models.koc_profile import KOCProfile

    result = await db.execute(select(KOCProfile).where(KOCProfile.id == koc_id))
    koc: KOCProfile | None = result.scalar_one_or_none()
    if koc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="KOC not found")

    readiness = await koc_package_service.validate_package(koc_id=koc_id, db=db)
    if not readiness.ready:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "KOC is not fully ready for export",
                "missing_items": readiness.missing_items,
            },
        )

    phase_status: dict = koc.phase_status or {}
    phase_status["phase_8"] = "passed"
    koc.phase_status = phase_status
    flag_modified(koc, "phase_status")
    await db.commit()

    logger.info("KOC %s marked as phase_8=passed", koc_id)

    return ExportKOCPackageResponse(
        koc_id=koc.id,
        package_path=readiness.package_path,
        zip_path=None,
        ready=True,
        missing_items=[],
    )
