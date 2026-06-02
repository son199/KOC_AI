"""
Campaign Renderer (Phase 9).

FFmpeg-based final video renderer for affiliate campaigns.
Concatenates scene clips, adds voiceover, burns subtitles,
overlays CTA text, and encodes the final video.
"""

import asyncio
import json
import logging
import os
import subprocess
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import settings
from app.koc_studio.models.campaign import AffiliateCampaign

logger = logging.getLogger("campaign_renderer")

_CAMPAIGN_BASE = Path(settings.STORAGE_BASE_PATH).parent / "campaigns"
_TARGET_WIDTH = 1080
_TARGET_HEIGHT = 1920
_TARGET_FPS = 30
_CTA_DURATION_S = 4   # seconds to show CTA overlay at the end


def _campaign_dir(campaign_id: UUID) -> Path:
    return _CAMPAIGN_BASE / str(campaign_id)


class CampaignRenderError(Exception):
    """Raised when final campaign render fails."""


# ── Public API ────────────────────────────────────────────────────────────────

async def render_final_video(db: AsyncSession, campaign_id: UUID) -> Path:
    """
    Assemble the final affiliate video:
    1. Normalise all scene clips.
    2. Concatenate.
    3. Add voiceover.
    4. Burn subtitles.
    5. Overlay CTA text.
    6. Encode final MP4.
    Returns path to final_aff_video.mp4.
    """
    result = await db.execute(
        select(AffiliateCampaign).where(AffiliateCampaign.id == campaign_id)
    )
    campaign = result.scalar_one_or_none()
    if campaign is None:
        raise CampaignRenderError(f"Campaign {campaign_id} not found")

    output_path = await asyncio.to_thread(_sync_render, campaign)

    # Update DB
    stat = output_path.stat()
    campaign.asset_paths["final_video"] = str(output_path)
    campaign.render_report.update(
        {
            "final_video_size_bytes": stat.st_size,
            "final_video_path": str(output_path),
        }
    )
    campaign.status = "completed"
    flag_modified(campaign, "asset_paths")
    flag_modified(campaign, "render_report")
    await db.commit()

    logger.info("Final video rendered: %s (%d bytes)", output_path, stat.st_size)
    return output_path


# ── Sync render (runs in thread) ──────────────────────────────────────────────

def _sync_render(campaign: AffiliateCampaign) -> Path:
    campaign_id = campaign.id
    work_dir = _campaign_dir(campaign_id)
    work_dir.mkdir(parents=True, exist_ok=True)

    scene_clips: dict = campaign.asset_paths.get("scene_clips", {})
    if not scene_clips:
        raise CampaignRenderError("No scene clips found — run generate-clips first")

    voiceover_path = campaign.asset_paths.get("voiceover")
    subtitle_path = campaign.asset_paths.get("subtitles")
    cta_text = campaign.scene_plan.get("cta_text", "")

    # Sorted clip paths
    sorted_indices = sorted(scene_clips.keys(), key=lambda k: int(k))
    clip_paths = [Path(scene_clips[k]) for k in sorted_indices]

    # Validate clips exist
    missing = [str(p) for p in clip_paths if not p.exists()]
    if missing:
        raise CampaignRenderError(f"Missing clip files: {missing}")

    use_nvenc = _has_nvenc()
    encoder = "h264_nvenc" if use_nvenc else "libx264"
    warnings: list[str] = []
    if not use_nvenc:
        warnings.append("h264_nvenc not available — using libx264 (slower)")

    # Step 1 — normalise clips
    normalised = _normalise_clips(clip_paths, work_dir, encoder)

    # Step 2 — concatenate
    concat_path = work_dir / "concat.mp4"
    _concat_clips(normalised, concat_path)

    # Step 3 — compose final video
    output_path = work_dir / "final_aff_video.mp4"
    _compose_final(
        concat_path=concat_path,
        output_path=output_path,
        voiceover_path=Path(voiceover_path) if voiceover_path else None,
        subtitle_path=Path(subtitle_path) if subtitle_path else None,
        cta_text=cta_text,
        encoder=encoder,
        warnings=warnings,
    )

    # Collect duration
    duration = _ffprobe_duration(output_path)
    campaign.render_report.update(
        {
            "duration_seconds": duration,
            "resolution": f"{_TARGET_WIDTH}x{_TARGET_HEIGHT}",
            "clips_count": len(clip_paths),
            "encoder": encoder,
            "warnings": warnings,
        }
    )
    return output_path


# ── FFmpeg helpers ────────────────────────────────────────────────────────────

def _has_nvenc() -> bool:
    try:
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return "h264_nvenc" in result.stdout
    except Exception:
        return False


def _ffprobe_duration(path: Path) -> float:
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        data = json.loads(result.stdout)
        return float(data.get("format", {}).get("duration", 0))
    except Exception:
        return 0.0


def _run_ffmpeg(args: list[str]) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + args
    logger.debug("FFmpeg: %s", " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise CampaignRenderError(f"FFmpeg failed:\n{proc.stderr}")


def _normalise_clips(clip_paths: list[Path], work_dir: Path, encoder: str) -> list[Path]:
    """Normalise each clip to 1080x1920 30fps yuv420p, no audio."""
    normalised: list[Path] = []
    norm_dir = work_dir / "normalised"
    norm_dir.mkdir(exist_ok=True)

    for i, clip in enumerate(clip_paths):
        out = norm_dir / f"norm_{i:03d}.mp4"
        _run_ffmpeg([
            "-i", str(clip),
            "-vf", (
                f"scale={_TARGET_WIDTH}:{_TARGET_HEIGHT}:force_original_aspect_ratio=decrease,"
                f"pad={_TARGET_WIDTH}:{_TARGET_HEIGHT}:(ow-iw)/2:(oh-ih)/2:black,"
                f"fps={_TARGET_FPS},format=yuv420p"
            ),
            "-an",
            "-c:v", encoder,
            str(out),
        ])
        normalised.append(out)
        logger.debug("Normalised clip %d → %s", i, out)

    return normalised


def _concat_clips(clip_paths: list[Path], output: Path) -> None:
    """Concatenate normalised clips using FFmpeg concat demuxer."""
    list_file = output.parent / "concat_list.txt"
    list_file.write_text(
        "\n".join(f"file '{p}'" for p in clip_paths),
        encoding="utf-8",
    )
    _run_ffmpeg([
        "-f", "concat",
        "-safe", "0",
        "-i", str(list_file),
        "-c", "copy",
        str(output),
    ])


def _compose_final(
    concat_path: Path,
    output_path: Path,
    voiceover_path: Path | None,
    subtitle_path: Path | None,
    cta_text: str,
    encoder: str,
    warnings: list[str],
) -> None:
    """
    Build the final video:
    - Mux voiceover (if available).
    - Burn subtitles (if available).
    - Add CTA text overlay in the last _CTA_DURATION_S seconds.
    """
    inputs = ["-i", str(concat_path)]
    audio_mapping = ["-an"]

    if voiceover_path and voiceover_path.exists():
        inputs += ["-i", str(voiceover_path)]
        audio_mapping = ["-map", "0:v:0", "-map", "1:a:0", "-shortest"]
    else:
        warnings.append("No voiceover found — video has no audio")

    # Build video filter chain
    total_duration = _ffprobe_duration(concat_path)
    vf_parts: list[str] = []

    if subtitle_path and subtitle_path.exists():
        escaped = str(subtitle_path).replace("\\", "/").replace(":", "\\:")
        vf_parts.append(f"subtitles='{escaped}':force_style='FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,MarginV=80'")

    if cta_text and total_duration > 0:
        cta_start = max(0.0, total_duration - _CTA_DURATION_S)
        safe_cta = cta_text.replace("'", "\\'").replace(":", "\\:")
        vf_parts.append(
            f"drawtext=text='{safe_cta}':fontsize=40:fontcolor=white"
            f":x=(w-text_w)/2:y=h-200"
            f":box=1:boxcolor=black@0.6:boxborderw=10"
            f":enable='gte(t,{cta_start:.2f})'"
        )

    vf_arg = ",".join(vf_parts) if vf_parts else "null"

    encode_opts = (
        ["-c:v", encoder, "-preset", "fast", "-crf", "23"]
        if encoder == "libx264"
        else ["-c:v", encoder, "-preset", "p4", "-rc", "vbr", "-cq", "23"]
    )

    _run_ffmpeg(
        inputs
        + ["-vf", vf_arg]
        + audio_mapping
        + encode_opts
        + ["-pix_fmt", "yuv420p", str(output_path)]
    )
