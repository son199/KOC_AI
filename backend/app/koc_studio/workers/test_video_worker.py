"""
Celery worker for KOC Test Video generation (Phase 7).

Wraps async logic in an asyncio.run() call so Celery (sync) can invoke it.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from app.celery_app import celery_app
from app.core.config import settings
from app.koc_studio.workers.exceptions import (
    ElementNotFoundError,
    ImageGenerationError,
    SessionExpiredError,
)

logger = logging.getLogger("test_video_worker")


@celery_app.task(
    bind=True,
    max_retries=2,
    default_retry_delay=60,
    name="workers.test_video_worker.generate_test_video",
)
def generate_test_video_task(self, koc_id: str, request_data: dict) -> dict:
    """Sync Celery wrapper — calls asyncio.run() on the real implementation."""
    try:
        return asyncio.run(_async_generate_test_video(koc_id, request_data))
    except (SessionExpiredError, ElementNotFoundError, ImageGenerationError):
        logger.exception("Non-retriable error generating test video for KOC %s", koc_id)
        raise
    except Exception as exc:
        logger.exception("Retriable error generating test video for KOC %s", koc_id)
        raise self.retry(exc=exc)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _resolve_audio_path(koc_dir: Path, asset_paths: dict) -> Path:
    """Return the voice audio path, raising ValueError if not found."""
    voice_filename = asset_paths.get("sample_voice")
    if not voice_filename:
        raise ValueError("sample_voice not set in asset_paths")
    for candidate in [
        koc_dir / "assets" / "voice" / voice_filename,
        koc_dir / "assets" / voice_filename,
    ]:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"Voice audio file not found for: {voice_filename}")


def _resolve_review_script(koc_dir: Path, asset_paths: dict, use_confirmed: bool, override: str | None):
    """Load ReviewScript from disk if use_confirmed is True; return (script, text)."""
    from app.koc_studio.models.schemas import ReviewScript  # local import to avoid circular

    review_script = None
    if use_confirmed and not override:
        script_filename = asset_paths.get("test_review_script")
        if script_filename:
            script_path = koc_dir / "scripts" / script_filename
            if script_path.exists():
                review_script = ReviewScript.model_validate(
                    json.loads(script_path.read_text(encoding="utf-8"))
                )

    if review_script:
        return review_script, review_script.full_script
    if override:
        return None, override
    raise ValueError("No script available. Provide script_text or confirm a script first.")


def _build_caption_files(
    koc_dir: Path,
    review_script,
    script_text: str,
    audio_duration: float,
    caption_style: str,
    timestamp: int,
):
    """Build SRT + ASS caption files; return (srt_path, ass_path)."""
    from app.koc_studio.services.caption_service import (
        estimate_caption_segments,
        estimate_caption_segments_from_review_script,
        write_ass,
        write_srt,
    )

    if review_script is not None:
        segments = estimate_caption_segments_from_review_script(review_script, audio_duration)
    else:
        segments = estimate_caption_segments(script_text, audio_duration)

    caption_dir = koc_dir / "captions"
    caption_dir.mkdir(parents=True, exist_ok=True)
    srt_path = caption_dir / f"caption_{timestamp}.srt"
    ass_path = caption_dir / f"caption_{timestamp}.ass"
    write_srt(segments, srt_path)
    write_ass(segments, ass_path, style=caption_style)
    return srt_path, ass_path


def _save_manifest(
    koc,
    portrait_path: Path,
    audio_path: Path,
    script_asset: str,
    koc_dir: Path,
    caption_path: Path,
    output_path: Path,
    duration: float,
    timestamp: int,
) -> Path:
    """Serialise TestVideoManifest to disk; return manifest path."""
    from app.koc_studio.models.schemas import TestVideoManifest

    manifest = TestVideoManifest(
        koc_id=koc.id,
        portrait_path=str(portrait_path),
        voice_audio_path=str(audio_path),
        script_path=str(koc_dir / "scripts" / (script_asset or "")),
        caption_path=str(caption_path),
        output_video_path=str(output_path),
        duration_seconds=duration,
        created_at=datetime.now(tz=timezone.utc),
    )
    manifest_path = koc_dir / "videos" / f"manifest_{timestamp}.json"
    manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    return manifest_path


# ── Main async implementation ─────────────────────────────────────────────────

async def _async_generate_test_video(koc_id: str, request_data: dict) -> dict:
    """Orchestrate test video generation for a KOC."""
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.orm.attributes import flag_modified
    from sqlalchemy import select
    from app.koc_studio.models.koc_profile import KOCProfile
    from app.koc_studio.services.test_video_renderer import (
        TestVideoRenderer,
        ffprobe_duration,
    )

    background_style: str = request_data.get("background_style", "studio")
    caption_style: str = request_data.get("caption_style", "tiktok")
    use_confirmed_script: bool = request_data.get("use_confirmed_script", True)
    duration_limit: int = request_data.get("duration_limit_seconds", 45)
    script_text_override: str | None = request_data.get("script_text")

    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as db:
        result = await db.execute(select(KOCProfile).where(KOCProfile.id == koc_id))
        koc: KOCProfile | None = result.scalar_one_or_none()
        if koc is None:
            raise ValueError(f"KOC {koc_id} not found")

        phase_status: dict = koc.phase_status or {}
        required_phases = ["phase_2", "phase_3", "phase_5", "phase_6"]
        missing_phases = [p for p in required_phases if phase_status.get(p) != "passed"]
        if missing_phases:
            raise ValueError(f"Cannot generate test video — phases not passed: {missing_phases}")

        asset_paths: dict = koc.asset_paths or {}
        koc_dir = Path(settings.STORAGE_BASE_PATH) / str(koc.id)

        # Portrait
        portrait_filename = asset_paths.get("main_koc_reference")
        if not portrait_filename:
            raise ValueError("main_koc_reference not set in asset_paths")
        portrait_path = koc_dir / "assets" / portrait_filename
        if not portrait_path.exists():
            raise FileNotFoundError(f"Portrait file not found: {portrait_path}")

        audio_path = _resolve_audio_path(koc_dir, asset_paths)
        review_script, script_text = _resolve_review_script(
            koc_dir, asset_paths, use_confirmed_script, script_text_override
        )

        try:
            audio_duration = ffprobe_duration(audio_path)
        except Exception:
            audio_duration = float(duration_limit)

        timestamp = int(datetime.now(tz=timezone.utc).timestamp())
        srt_path, ass_path = _build_caption_files(
            koc_dir, review_script, script_text, audio_duration, caption_style, timestamp
        )

        videos_dir = koc_dir / "videos"
        videos_dir.mkdir(parents=True, exist_ok=True)
        output_path = videos_dir / f"koc_test_video_{timestamp}.mp4"

        renderer = TestVideoRenderer()
        await renderer.render_test_video(
            portrait_path=portrait_path,
            audio_path=audio_path,
            caption_path=ass_path,
            output_path=output_path,
            background_style=background_style,
            caption_style=caption_style,
        )

        try:
            actual_duration = ffprobe_duration(output_path)
        except Exception:
            actual_duration = audio_duration

        manifest_path = _save_manifest(
            koc=koc,
            portrait_path=portrait_path,
            audio_path=audio_path,
            script_asset=asset_paths.get("test_review_script", ""),
            koc_dir=koc_dir,
            caption_path=ass_path,
            output_path=output_path,
            duration=actual_duration,
            timestamp=timestamp,
        )

        asset_paths["koc_test_video"] = output_path.name
        asset_paths["test_video_manifest"] = manifest_path.name
        asset_paths["koc_test_video_caption"] = srt_path.name
        koc.asset_paths = asset_paths
        flag_modified(koc, "asset_paths")

        phase_status["phase_7"] = "started"
        koc.phase_status = phase_status
        flag_modified(koc, "phase_status")

        await db.commit()

    await engine.dispose()

    return {
        "koc_id": koc_id,
        "output_video": str(output_path),
        "manifest": str(manifest_path),
        "caption_srt": str(srt_path),
        "duration_seconds": actual_duration,
        "status": "success",
    }



@celery_app.task(
    bind=True,
    max_retries=2,
    default_retry_delay=60,
    name="workers.test_video_worker.generate_test_video",
)
def generate_test_video_task(self, koc_id: str, request_data: dict) -> dict:
    """Sync Celery wrapper — calls asyncio.run() on the real implementation."""
    try:
        return asyncio.run(_async_generate_test_video(koc_id, request_data))
    except (SessionExpiredError, ElementNotFoundError, ImageGenerationError) as exc:
        # Non-retriable domain errors
        logger.exception("Non-retriable error generating test video for KOC %s", koc_id)
        raise
    except Exception as exc:
        logger.exception("Retriable error generating test video for KOC %s", koc_id)
        raise self.retry(exc=exc)
