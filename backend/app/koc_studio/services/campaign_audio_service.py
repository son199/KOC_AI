"""
Campaign Audio Service (Phase 9).

Generates voiceover and subtitle files for an affiliate campaign,
reusing VoiceService from Phase 3 and caption logic from Phase 7.
"""

import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import settings
from app.koc_studio.models.campaign import AffiliateCampaign
from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.services.voice_service import VoiceService

logger = logging.getLogger("campaign_audio_service")

_CAMPAIGN_BASE = Path(settings.STORAGE_BASE_PATH).parent / "campaigns"


def _audio_dir(campaign_id: UUID) -> Path:
    return _CAMPAIGN_BASE / str(campaign_id) / "audio"


def _subtitle_dir(campaign_id: UUID) -> Path:
    return _CAMPAIGN_BASE / str(campaign_id) / "subtitles"


class CampaignAudioError(Exception):
    """Raised when campaign audio generation fails."""


# ── Voiceover ─────────────────────────────────────────────────────────────────

async def generate_campaign_voiceover(db: AsyncSession, campaign_id: UUID) -> Path:
    """
    Synthesise the full campaign voiceover using the KOC's voice_config.
    Returns the path to the saved voiceover.mp3.
    """
    campaign, koc = await _load_campaign_and_koc(db, campaign_id)

    full_script = campaign.scene_plan.get("full_voiceover_script", "").strip()
    if not full_script:
        raise CampaignAudioError("scene_plan.full_voiceover_script is empty — run plan-scenes first")

    if not koc.voice_config:
        raise CampaignAudioError(f"KOC {koc.id} has no voice_config — complete Phase 3 first")

    audio_dir = _audio_dir(campaign_id)
    audio_dir.mkdir(parents=True, exist_ok=True)
    output_path = audio_dir / "voiceover.mp3"

    voice_service = VoiceService()
    await voice_service.synthesize_omnivoice(
        text=full_script,
        voice_config=koc.voice_config,
        output_path=output_path,
    )

    if not output_path.exists() or output_path.stat().st_size < 1024:
        raise CampaignAudioError("Voiceover file was not created or is too small")

    campaign.asset_paths["voiceover"] = str(output_path)
    flag_modified(campaign, "asset_paths")
    await db.commit()

    logger.info("Campaign %s voiceover saved to %s", campaign_id, output_path)
    return output_path


# ── Subtitles ─────────────────────────────────────────────────────────────────

async def generate_campaign_subtitles(db: AsyncSession, campaign_id: UUID) -> Path:
    """
    Generate an SRT subtitle file derived from scene voice_text + duration.
    Returns the path to the saved subtitles.srt.
    """
    campaign, _ = await _load_campaign_and_koc(db, campaign_id)

    scenes = campaign.scene_plan.get("scenes", [])
    if not scenes:
        raise CampaignAudioError("No scenes found — run plan-scenes first")

    srt_content = _build_srt(scenes)

    subtitle_dir = _subtitle_dir(campaign_id)
    subtitle_dir.mkdir(parents=True, exist_ok=True)
    srt_path = subtitle_dir / "subtitles.srt"
    srt_path.write_text(srt_content, encoding="utf-8")

    campaign.asset_paths["subtitles"] = str(srt_path)
    flag_modified(campaign, "asset_paths")
    await db.commit()

    logger.info("Campaign %s subtitles saved to %s", campaign_id, srt_path)
    return srt_path


# ── SRT builder ───────────────────────────────────────────────────────────────

def _build_srt(scenes: list[dict]) -> str:
    """Build SRT content from scene voice_text + cumulative timing."""
    lines: list[str] = []
    cursor = 0.0
    for idx, scene in enumerate(scenes, start=1):
        duration = float(scene.get("duration_seconds", 5))
        start = cursor
        end = cursor + duration
        cursor = end
        lines.append(str(idx))
        lines.append(f"{_fmt_srt_time(start)} --> {_fmt_srt_time(end)}")
        lines.append(scene.get("voice_text", "").strip())
        lines.append("")
    return "\n".join(lines)


def _fmt_srt_time(seconds: float) -> str:
    """Convert float seconds to SRT timestamp HH:MM:SS,mmm."""
    ms = int((seconds % 1) * 1000)
    total_s = int(seconds)
    h = total_s // 3600
    m = (total_s % 3600) // 60
    s = total_s % 60
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


# ── DB helper ─────────────────────────────────────────────────────────────────

async def _load_campaign_and_koc(
    db: AsyncSession, campaign_id: UUID
) -> tuple[AffiliateCampaign, KOCProfile]:
    result = await db.execute(
        select(AffiliateCampaign).where(AffiliateCampaign.id == campaign_id)
    )
    campaign = result.scalar_one_or_none()
    if campaign is None:
        raise CampaignAudioError(f"Campaign {campaign_id} not found")

    koc_result = await db.execute(
        select(KOCProfile).where(KOCProfile.id == campaign.koc_id)
    )
    koc = koc_result.scalar_one_or_none()
    if koc is None:
        raise CampaignAudioError(f"KOC {campaign.koc_id} not found")
    return campaign, koc
