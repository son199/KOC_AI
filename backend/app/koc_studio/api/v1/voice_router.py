import logging
from uuid import UUID
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.celery_app import celery_app
from app.core.config import settings
from app.koc_studio.services.koc_service import KOCService
from app.koc_studio.services.voice_service import VoiceService, VoiceSynthesisError, VoiceAssetNotFoundError
from app.koc_studio.workers.voice_worker import generate_voice_sample_task
from app.koc_studio.models.schemas import (
    GenerateVoiceSampleRequest,
    GenerateVoiceSampleResponse,
    TaskStatusResponse,
    VoiceAssetResponse,
    ConfirmVoiceRequest,
    KOCProfileResponse
)

logger = logging.getLogger("voice_router")
router = APIRouter(prefix="/voice", tags=["Voice Identity"])
voice_service = VoiceService()

PRESETS = [
    {
        "id": "female_young_warm",
        "name": "Hoài Mỹ (Young & Warm)",
        "gender": "female",
        "tone": "warm",
        "suitable_niches": ["beauty", "lifestyle", "fashion", "parenting"],
        "default_speed": 1.0,
        "default_pitch": 0
    },
    {
        "id": "female_energetic_sales",
        "name": "Thảo Vy (Energetic Sales)",
        "gender": "female",
        "tone": "energetic",
        "suitable_niches": ["beauty", "food", "fitness"],
        "default_speed": 1.05,
        "default_pitch": 1
    },
    {
        "id": "male_trustworthy_expert",
        "name": "Quốc Nam (Trustworthy Expert)",
        "gender": "male",
        "tone": "expert",
        "suitable_niches": ["tech", "finance", "health"],
        "default_speed": 0.95,
        "default_pitch": -1
    },
    {
        "id": "neutral_clean_narrator",
        "name": "Thanh Trí (Clean Narrator)",
        "gender": "neutral",
        "tone": "friendly",
        "suitable_niches": ["travel", "education", "lifestyle"],
        "default_speed": 1.0,
        "default_pitch": 0
    }
]

@router.get(
    "/presets",
    summary="Get all KOC voice presets"
)
async def get_voice_presets():
    return PRESETS

@router.post(
    "/{koc_id}/generate-sample",
    response_model=GenerateVoiceSampleResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate a KOC voice sample in background"
)
async def generate_voice_sample(
    koc_id: UUID,
    body: GenerateVoiceSampleRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        # Validate KOC profile exists
        await KOCService.get_koc_or_404(db, koc_id)

        # Dispatch Celery worker task (non-blocking)
        task = generate_voice_sample_task.delay(
            koc_id=str(koc_id),
            voice_config=body.voice_config.model_dump(),
            speaking_style=body.speaking_style.model_dump() if body.speaking_style else None,
            sample_script=body.sample_script
        )

        return GenerateVoiceSampleResponse(
            task_id=task.id,
            koc_id=koc_id,
            message="KOC voice identity synthesis task successfully queued.",
            estimated_time_seconds=30  # approx 30 seconds for TTS + LLM
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to dispatch voice generation task: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while launching voice generation task: {str(e)}"
        )

@router.get(
    "/{koc_id}/status/{task_id}",
    response_model=TaskStatusResponse,
    summary="Get voice generation task status"
)
async def get_task_status(koc_id: UUID, task_id: str):
    try:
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
    response_model=list[VoiceAssetResponse],
    summary="List all generated voice samples"
)
async def list_voice_assets(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        await KOCService.get_koc_or_404(db, koc_id)

        voice_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "voice"
        if not voice_dir.exists():
            return []

        assets = []
        for file in voice_dir.glob("*.mp3"):
            stat = file.stat()
            assets.append(VoiceAssetResponse(
                filename=file.name,
                url=f"/api/v1/voice/{koc_id}/assets/{file.name}",
                size_bytes=stat.st_size,
                created_at=stat.st_mtime
            ))

        # Sort by creation time desc
        assets.sort(key=lambda x: x.created_at, reverse=True)
        return assets
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve voice assets: {str(e)}"
        )

@router.get(
    "/{koc_id}/assets/{filename}",
    summary="Download specific voice sample MP3 directly"
)
async def get_voice_asset(koc_id: UUID, filename: str):
    # Path traversal protection
    if ".." in filename or filename.startswith("/") or "\\" in filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename path traversal patterns detected."
        )

    file_path = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "voice" / filename
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Voice asset file was not found on local storage."
        )

    return FileResponse(str(file_path), media_type="audio/mpeg")

@router.post(
    "/{koc_id}/confirm",
    response_model=KOCProfileResponse,
    summary="Confirm KOC voice sample reference"
)
async def confirm_voice(
    koc_id: UUID,
    body: ConfirmVoiceRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await voice_service.confirm_voice(
            db=db,
            koc_id=koc_id,
            selected_sample_filename=body.selected_sample_filename,
            voice_config=body.voice_config.model_dump(),
            speaking_style=body.speaking_style.model_dump()
        )
        return koc
    except VoiceAssetNotFoundError as vanf:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(vanf)
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while confirming KOC voice reference: {str(e)}"
        )
