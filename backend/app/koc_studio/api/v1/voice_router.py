import logging
from uuid import UUID
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
import os

from app.database import get_db
from app.celery_app import celery_app
from app.core.config import settings
from app.koc_studio.services.koc_service import KOCService
from app.koc_studio.services.voice_service import VoiceService, VOICE_PRESETS
from app.koc_studio.workers.voice_worker import generate_voice_sample_task
from app.koc_studio.workers.exceptions import VoiceSynthesisError, VoiceConfigError, VoiceAssetNotFoundError
from app.koc_studio.models.schemas import (
    VoicePreset,
    AutoGenerateSpeakingStyleRequest,
    GenerateVoiceSampleRequest,
    GenerateVoiceSampleResponse,
    TaskStatusResponse,
    VoiceAssetResponse,
    ConfirmVoiceRequest,
    KOCProfileResponse,
    Phase3StatusResponse
)

logger = logging.getLogger("voice_router")
router = APIRouter(prefix="/voice", tags=["Voice Identity"])
voice_service = VoiceService()

@router.get(
    "/presets",
    response_model=list[VoicePreset],
    summary="Get all global voice presets"
)
async def get_voice_presets():
    """Return danh sách VOICE_PRESETS từ VoiceService. Trả về list[VoicePreset]"""
    try:
        # Convert dictionary list to schema
        presets = []
        for p in VOICE_PRESETS:
            presets.append(VoicePreset(
                id=p["id"],
                name=p["name"],
                description=p["description"],
                gender=p["gender"],
                tone=p["tone"],
                age_tone=p["age_tone"],
                suitable_niches=p["suitable_niches"],
                default_speed=p["default_speed"],
                default_pitch=p["default_pitch"],
                default_emotion=p["default_emotion"],
                default_stability=p["default_stability"],
                preview_text=p["preview_text"]
            ))
        return presets
    except Exception as e:
        logger.error(f"Error fetching voice presets: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error listing presets: {str(e)}"
        )

@router.post(
    "/{koc_id}/speaking-style/auto-generate",
    summary="Auto-generate KOC speaking style synchronously"
)
async def auto_generate_speaking_style(
    koc_id: UUID,
    body: AutoGenerateSpeakingStyleRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    1. Validate phase_1 passed
    2. Gọi VoiceService.generate_speaking_style() TRỰC TIẾP
    3. Lưu speaking_style.json vào assets/voice/
    4. Update koc.speaking_style trong DB
    """
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)
        
        # Validate phase_1 passed
        p1 = koc.phase_status.get("phase_1")
        if p1 != "passed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot generate speaking style because phase_1 is: {p1}. Must be 'passed'."
            )

        speaking_style = await voice_service.generate_speaking_style(
            koc=koc,
            product_category_hint=body.product_category_hint
        )

        # Write to JSON file
        voice_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "voice"
        voice_dir.mkdir(parents=True, exist_ok=True)
        style_path = voice_dir / "speaking_style.json"
        import json
        style_path.write_text(json.dumps(speaking_style, indent=2, ensure_ascii=False), encoding="utf-8")

        # Update DB KOC
        koc.speaking_style = speaking_style
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(koc, "speaking_style")
        
        await db.commit()
        await db.refresh(koc)

        return speaking_style
    except VoiceConfigError as vce:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(vce)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error auto-generating speaking style: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal error: {str(e)}"
        )

@router.get(
    "/{koc_id}/speaking-style",
    summary="Get KOC speaking style"
)
async def get_speaking_style(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    """Return koc.speaking_style hiện tại. 404 nếu chưa có."""
    koc = await KOCService.get_koc_or_404(db, koc_id)
    if not koc.speaking_style:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Speaking style has not been generated yet for this KOC profile."
        )
    return koc.speaking_style

@router.post(
    "/{koc_id}/samples/generate",
    response_model=GenerateVoiceSampleResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue background voice sample generation"
)
async def generate_voice_sample_endpoint(
    koc_id: UUID,
    body: GenerateVoiceSampleRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    1. Validate koc tồn tại
    2. Tính sample_index = số file hiện có trong assets/voice/samples/ + 1
    3. Dispatch Celery task
    """
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)

        samples_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "voice" / "samples"
        sample_index = 1
        if samples_dir.exists():
            mp3_files = list(samples_dir.glob("*.mp3"))
            sample_index = len(mp3_files) + 1

        task = generate_voice_sample_task.delay(
            koc_id=str(koc.id),
            voice_config=body.voice_config.model_dump(),
            speaking_style=body.speaking_style.model_dump() if body.speaking_style else None,
            sample_script=body.sample_script,
            sample_index=sample_index
        )

        return GenerateVoiceSampleResponse(
            task_id=task.id,
            koc_id=koc.id,
            message="KOC voice synthesis task queued successfully.",
            estimated_time_seconds=60
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error queueing voice sample: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.get(
    "/{koc_id}/samples/status/{task_id}",
    response_model=TaskStatusResponse,
    summary="Get status of voice sample generation task"
)
async def get_voice_sample_status(koc_id: UUID, task_id: str):
    """Poll Celery task status."""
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
        logger.error(f"Error fetching task status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.get(
    "/{koc_id}/samples",
    response_model=list[VoiceAssetResponse],
    summary="List all sample MP3s in assets/voice/samples/"
)
async def list_voice_samples(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    """List tất cả MP3 trong assets/voice/samples/ với duration"""
    try:
        await KOCService.get_koc_or_404(db, koc_id)
        samples_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "voice" / "samples"
        if not samples_dir.exists():
            return []

        from datetime import datetime
        assets = []
        for file in samples_dir.glob("*.mp3"):
            stat = file.stat()
            duration = voice_service.get_audio_duration(file)
            assets.append(VoiceAssetResponse(
                filename=file.name,
                url=f"/api/v1/voice/{koc_id}/samples/{file.name}",
                size_bytes=stat.st_size,
                duration_seconds=duration,
                created_at=datetime.fromtimestamp(stat.st_mtime)
            ))

        # Sort desc by filename index/creation time
        assets.sort(key=lambda x: x.created_at, reverse=True)
        return assets
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing voice samples: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.get(
    "/{koc_id}/samples/{filename}",
    summary="Serve KOC voice sample audio file"
)
async def serve_voice_sample(koc_id: UUID, filename: str):
    """Serve MP3 file with path-traversal check."""
    # Path traversal protection
    if ".." in filename or filename.startswith("/") or "\\" in filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename path traversal patterns detected."
        )
    if not filename.endswith(".mp3"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .mp3 audio files are allowed."
        )

    file_path = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "voice" / "samples" / filename
    if not file_path.exists():
        # Fallback to main audio folder if they look for confirmed sample_voice.mp3
        file_path = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "voice" / filename
        if not file_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Voice asset file '{filename}' was not found."
            )

    return FileResponse(str(file_path), media_type="audio/mpeg")

@router.post(
    "/{koc_id}/preview",
    summary="Quick preview voice synthesis (synchronous, max 100 chars)"
)
async def preview_voice_synthesis(
    koc_id: UUID,
    body: dict,
    db: AsyncSession = Depends(get_db)
):
    """
    POST /voice/{koc_id}/preview
    Body: { "text": str (max 100 chars), "voice_config": dict }
    Generate TTS NGAY (synchronous, không qua Celery).
    Lưu tạm vào assets/voice/preview_temp.mp3 (overwrite mỗi lần)
    Response: FileResponse trả về audio trực tiếp
    """
    text = body.get("text")
    voice_config = body.get("voice_config")

    if not text or not voice_config:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Fields 'text' and 'voice_config' are required."
        )

    if len(text) > 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Text length for preview endpoint must not exceed 100 characters."
        )

    try:
        await KOCService.get_koc_or_404(db, koc_id)

        voice_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "voice"
        voice_dir.mkdir(parents=True, exist_ok=True)
        preview_path = voice_dir / "preview_temp.mp3"

        await voice_service.synthesize_omnivoice(text, voice_config, preview_path)
        return FileResponse(str(preview_path), media_type="audio/mpeg")
    except VoiceSynthesisError as vse:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(vse)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error synthesizing preview: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post(
    "/{koc_id}/confirm",
    response_model=KOCProfileResponse,
    summary="Confirm selected KOC voice candidate"
)
async def confirm_voice_endpoint(
    koc_id: UUID,
    body: ConfirmVoiceRequest,
    db: AsyncSession = Depends(get_db)
):
    """Confirm voice selection and transition status."""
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
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(vanf)
        )
    except VoiceConfigError as vce:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(vce)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error confirming voice: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.get(
    "/{koc_id}/status",
    response_model=Phase3StatusResponse,
    summary="Get status of Phase 3 Voice Identity"
)
async def get_phase3_status(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    """Return Phase3StatusResponse"""
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)

        samples_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "voice" / "samples"
        samples_count = 0
        if samples_dir.exists():
            samples_count = len(list(samples_dir.glob("*.mp3")))

        speaking_style_generated = bool(koc.speaking_style)
        sample_confirmed = koc.phase_status.get("phase_3") == "passed"
        
        phase_3 = koc.phase_status.get("phase_3", "not_started")
        
        # Check missing items
        missing_items = []
        if not speaking_style_generated:
            missing_items.append("speaking_style")
        if samples_count == 0:
            missing_items.append("voice_sample_candidates")
        if not sample_confirmed:
            missing_items.append("confirmed_sample_voice")

        return Phase3StatusResponse(
            koc_id=koc.id,
            speaking_style_generated=speaking_style_generated,
            samples_count=samples_count,
            sample_confirmed=sample_confirmed,
            phase_3=phase_3,
            voice_config=koc.voice_config or None,
            missing_items=missing_items
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error checking Phase 3 status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
