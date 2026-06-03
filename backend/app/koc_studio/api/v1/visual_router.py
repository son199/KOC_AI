import os
import shutil
import logging
from uuid import UUID
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.database import get_db
from app.celery_app import celery_app
from app.core.config import settings
from app.koc_studio.services.koc_service import KOCService
from app.koc_studio.services.visual_prompt_service import VisualPromptService
from app.koc_studio.workers.google_labs_worker import generate_koc_visuals
from app.koc_studio.models.schemas import (
    GenerateVisualRequest,
    GenerateVisualResponse,
    SelectMainVisualRequest,
    TaskStatusResponse,
    KOCProfileResponse
)

logger = logging.getLogger("visual_router")
router = APIRouter(prefix="/visual", tags=["Visual Identity"])
visual_prompt_service = VisualPromptService()

@router.post(
    "/{koc_id}/generate",
    response_model=GenerateVisualResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger image generation for KOC portrait"
)
async def generate_visual(
    koc_id: UUID,
    body: GenerateVisualRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        # 1. Fetch KOC profile or raise 404
        koc = await KOCService.get_koc_or_404(db, koc_id)

        session_file = Path(settings.GOOGLE_SESSION_FILE)
        if not settings.GOOGLE_FLOW_CDP_URL and not session_file.exists():
            raise HTTPException(
                status_code=status.HTTP_412_PRECONDITION_FAILED,
                detail=(
                    "Google Labs session is missing. Run "
                    "`cd backend && python scripts/auth_generator_google.py`, "
                    "then restart backend/celery."
                )
            )

        # 2. Build creative batch prompts using visual prompt service
        prompts = await visual_prompt_service.generate_batch_prompts(koc, count=body.count)

        # 3. Trigger async Celery worker task (non-blocking)
        task = generate_koc_visuals.delay(str(koc.id), prompts, body.count)

        return GenerateVisualResponse(
            task_id=task.id,
            koc_id=koc.id,
            message="KOC portrait generation task queued successfully.",
            estimated_time_seconds=body.count * 60 # approx 60 seconds per image
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while launching generation task: {str(e)}"
        )

@router.get(
    "/{koc_id}/status/{task_id}",
    response_model=TaskStatusResponse,
    summary="Get visual generation task status"
)
async def get_task_status(koc_id: UUID, task_id: str):
    try:
        # Check Celery task state
        res = celery_app.AsyncResult(task_id)
        
        status_val = res.state
        result_data = None
        error_val = None

        if status_val == "SUCCESS":
            result_data = res.result
        elif status_val == "FAILURE":
            error_val = str(res.result)

        return TaskStatusResponse(
            task_id=task_id,
            status=status_val,
            result=result_data,
            error=error_val
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to query celery task status: {str(e)}"
        )

@router.get(
    "/{koc_id}/assets",
    summary="List all generated visual assets"
)
async def list_visual_assets(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        # Validate KOC profile exists
        await KOCService.get_koc_or_404(db, koc_id)

        assets_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets"
        if not assets_dir.exists():
            return []

        # Find all .png files
        files = []
        for file in assets_dir.glob("*.png"):
            # Exclude the master 'portrait.png' to show raw generated images only
            if file.name == "portrait.png":
                continue
            if file.name.startswith("error_"):
                continue
            stat = file.stat()
            files.append({
                "filename": file.name,
                "url": f"/api/v1/visual/{koc_id}/assets/{file.name}",
                "size_bytes": stat.st_size,
                "created_at": stat.st_mtime
            })
        
        # Sort by creation time desc
        files.sort(key=lambda x: x["created_at"], reverse=True)
        return files
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to index visual assets: {str(e)}"
        )

@router.get(
    "/{koc_id}/assets/{filename}",
    summary="Get visual asset image directly"
)
async def get_visual_asset(koc_id: UUID, filename: str):
    # Prevent directory traversal attacks
    if ".." in filename or filename.startswith("/") or "\\" in filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid visual asset filename."
        )

    file_path = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / filename
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visual asset file not found."
        )

    return FileResponse(str(file_path), media_type="image/png")

@router.post(
    "/{koc_id}/select-main",
    response_model=KOCProfileResponse,
    summary="Select generated portrait as the main reference"
)
async def select_main_visual(
    koc_id: UUID,
    body: SelectMainVisualRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)

        # 1. Locate selected file
        assets_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets"
        selected_file = assets_dir / body.selected_filename

        if not selected_file.exists():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Selected visual asset {body.selected_filename} not found."
            )

        # 2. Make copy as 'portrait.png' to satisfy readiness checks
        master_portrait = assets_dir / "portrait.png"
        shutil.copy2(selected_file, master_portrait)

        # 3. Update ORM properties
        if koc.asset_paths is None:
            koc.asset_paths = {}
        if koc.phase_status is None:
            koc.phase_status = {}

        koc.asset_paths["main_koc_reference"] = body.selected_filename
        koc.phase_status["phase_2"] = "passed"

        flag_modified(koc, "asset_paths")
        flag_modified(koc, "phase_status")

        await db.commit()
        await db.refresh(koc)

        return koc
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to confirm main visual asset: {str(e)}"
        )
