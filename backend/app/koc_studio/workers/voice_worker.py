import asyncio
import logging
from uuid import UUID

from app.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.koc_studio.services.voice_service import VoiceService, VoiceSynthesisError

logger = logging.getLogger("voice_worker")

async def _async_generate_voice_sample(
    koc_id: str,
    voice_config: dict,
    speaking_style: dict | None,
    sample_script: str | None
) -> dict:
    """Async orchestrator managing local DB context maps."""
    voice_service = VoiceService()
    async with AsyncSessionLocal() as db:
        try:
            res = await voice_service.generate_voice_sample(
                db=db,
                koc_id=UUID(koc_id),
                voice_config=voice_config,
                speaking_style=speaking_style,
                sample_script=sample_script
            )
            return res
        except Exception as e:
            logger.error(f"Error executing generate_voice_sample service pipeline: {e}")
            raise

@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=30,
    autoretry_for=(VoiceSynthesisError, TimeoutError),
    name="workers.voice_worker.generate_voice_sample"
)
def generate_voice_sample_task(
    self,
    koc_id: str,
    voice_config: dict,
    speaking_style: dict | None = None,
    sample_script: str | None = None
) -> dict:
    """Sync Celery interface bridge to async VoiceService."""
    try:
        return asyncio.run(_async_generate_voice_sample(koc_id, voice_config, speaking_style, sample_script))
    except Exception as exc:
        logger.warning(f"Voice generation task failed, retrying: {exc}")
        raise self.retry(exc=exc)
