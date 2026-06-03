import asyncio
import logging
from uuid import UUID
from celery.exceptions import Ignore

from app.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.koc_studio.services.voice_service import VoiceService
from app.koc_studio.workers.exceptions import VoiceSynthesisError, VoiceConfigError, VoiceAssetNotFoundError

logger = logging.getLogger("voice_worker")

async def _async_generate_voice(
    koc_id: str,
    voice_config: dict,
    speaking_style: dict | None,
    sample_script: str | None,
    sample_index: int,
) -> dict:
    """
    Tạo async DB session.
    Gọi VoiceService.generate_voice_sample().
    Return result dict.
    """
    voice_service = VoiceService()
    async with AsyncSessionLocal() as db:
        try:
            res = await voice_service.generate_voice_sample(
                db=db,
                koc_id=UUID(koc_id),
                voice_config=voice_config,
                speaking_style=speaking_style,
                sample_script=sample_script,
                sample_index=sample_index
            )
            return res
        except Exception as e:
            logger.error(f"Error inside _async_generate_voice: {e}")
            raise

@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=30,
    autoretry_for=(VoiceSynthesisError,),
    dont_autoretry_for=(VoiceConfigError, VoiceAssetNotFoundError),
    name="workers.voice_worker.generate_voice_sample"
)
def generate_voice_sample_task(
    self,
    koc_id: str,
    voice_config: dict,
    speaking_style: dict | None = None,
    sample_script: str | None = None,
    sample_index: int = 1,
) -> dict:
    """Sync wrapper."""
    try:
        return asyncio.run(_async_generate_voice(
            koc_id, voice_config, speaking_style, sample_script, sample_index
        ))
    except (VoiceConfigError, VoiceAssetNotFoundError) as exc:
        # Những lỗi này KHÔNG retry — là config error, không phải network error
        logger.error(f"Voice config error (no retry): {exc}")
        raise
    except Exception as exc:
        logger.warning(f"Voice generation task retry trigger due to exception: {exc}")
        raise self.retry(exc=exc)
