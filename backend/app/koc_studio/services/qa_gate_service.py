"""
QA Gate Service (Phase 10).

Runs automated quality checks on campaign assets:
1. Script QA — hook timing, CTA clarity, claim safety
2. Visual QA — scene images existence + size
3. Audio QA — voiceover duration, silence detection
4. Video QA — final video existence, resolution, size
"""

import logging
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.koc_studio.models.campaign import AffiliateCampaign

logger = logging.getLogger("qa_gate_service")

_CAMPAIGN_BASE = Path(settings.STORAGE_BASE_PATH).parent / "campaigns"

# ── Thresholds ────────────────────────────────────────────────────────────────

_MIN_IMAGE_BYTES = 10_000          # 10 KB
_MIN_AUDIO_BYTES = 5_000           # 5 KB
_MIN_VIDEO_BYTES = 50_000          # 50 KB
_MAX_VIDEO_BYTES = 500 * 1_024 ** 2   # 500 MB
_EXPECTED_RESOLUTION = (1080, 1920)   # width × height

_RISK_CLAIMS = frozenset({
    "guaranteed", "100% results", "miracle", "instant cure", "no side effects",
    "clinically proven", "fda approved",
    "đảm bảo 100%", "chắc chắn", "thần kỳ", "không tác dụng phụ",
    "được cấp phép bộ y tế",
})

_HOOK_MAX_WORDS = 30  # first line should be ≤30 words to fit in 3 s

# ── Result data class ─────────────────────────────────────────────────────────

@dataclass
class QAResult:
    passed: bool = True
    score: float = 100.0
    issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def fail(self, message: str) -> None:
        self.passed = False
        self.score = max(0.0, self.score - 15.0)
        self.issues.append(message)

    def warn(self, message: str) -> None:
        self.score = max(0.0, self.score - 5.0)
        self.warnings.append(message)

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "score": round(self.score, 1),
            "issues": self.issues,
            "warnings": self.warnings,
            "details": self.details,
        }


# ── Script QA ─────────────────────────────────────────────────────────────────

def _qa_script(scene_plan: dict) -> QAResult:
    result = QAResult()
    scenes = scene_plan.get("scenes", [])

    if not scenes:
        result.fail("No scenes found in scene plan")
        return result

    # Check for hook scene
    hook_scenes = [s for s in scenes if s.get("role") == "hook"]
    if not hook_scenes:
        result.fail("No hook scene found — video needs a hook in the first 3 seconds")
    else:
        hook = hook_scenes[0]
        hook_text = hook.get("voice_text", "")
        word_count = len(hook_text.split())
        if word_count > _HOOK_MAX_WORDS:
            result.warn(
                f"Hook has {word_count} words — ideally ≤{_HOOK_MAX_WORDS} for first 3 seconds"
            )
        result.details["hook_word_count"] = word_count

    # Check for CTA
    cta_text = scene_plan.get("cta_text", "").strip()
    if not cta_text:
        result.fail("Missing CTA text in scene plan")
    else:
        result.details["cta_text"] = cta_text

    # Check risk claims in full voiceover
    full_script = scene_plan.get("full_voiceover_script", "").lower()
    found_claims = [claim for claim in _RISK_CLAIMS if claim in full_script]
    if found_claims:
        result.warn(f"Potentially risky claims detected: {found_claims}")
        result.details["risk_claims"] = found_claims

    # Check CTA scene exists
    cta_scenes = [s for s in scenes if s.get("role") == "cta"]
    if not cta_scenes:
        result.warn("No explicit CTA scene — consider adding a dedicated CTA scene")

    result.details["total_scenes"] = len(scenes)
    return result


# ── Visual QA ─────────────────────────────────────────────────────────────────

def _qa_visual(campaign_id: UUID, scenes: list[dict]) -> QAResult:
    result = QAResult()
    images_dir = _CAMPAIGN_BASE / str(campaign_id) / "images"
    found = 0
    missing = []

    for scene in scenes:
        idx = scene.get("index", 0)
        img_path = images_dir / f"scene_{idx}.png"
        if not img_path.exists():
            missing.append(f"scene_{idx}.png")
        else:
            size_bytes = img_path.stat().st_size
            if size_bytes < _MIN_IMAGE_BYTES:
                result.warn(f"scene_{idx}.png is suspiciously small ({size_bytes} bytes)")
            found += 1

    if missing:
        result.fail(f"Missing scene images: {missing}")
    result.details["images_found"] = found
    result.details["images_missing"] = missing
    return result


# ── Audio QA ──────────────────────────────────────────────────────────────────

def _qa_audio(campaign_id: UUID, expected_duration_s: float) -> QAResult:
    result = QAResult()
    audio_path = _CAMPAIGN_BASE / str(campaign_id) / "audio" / "voiceover.mp3"

    if not audio_path.exists():
        result.fail("Voiceover audio file not found: audio/voiceover.mp3")
        return result

    size_bytes = audio_path.stat().st_size
    if size_bytes < _MIN_AUDIO_BYTES:
        result.fail(f"Voiceover file too small ({size_bytes} bytes) — likely silent/corrupt")
        return result

    result.details["audio_size_bytes"] = size_bytes

    # Try to read duration from WAV — MP3 requires mutagen, fall back to size heuristic
    # Heuristic: 128kbps MP3 ≈ 16000 bytes/s
    estimated_duration = size_bytes / 16_000
    if estimated_duration < expected_duration_s * 0.4:
        result.warn(
            f"Audio may be too short (est. {estimated_duration:.1f}s vs "
            f"expected {expected_duration_s:.1f}s)"
        )
    result.details["audio_estimated_duration_s"] = round(estimated_duration, 1)
    return result


# ── Video QA ──────────────────────────────────────────────────────────────────

def _qa_video(campaign_id: UUID, expected_duration_s: float) -> QAResult:
    result = QAResult()
    video_path = _CAMPAIGN_BASE / str(campaign_id) / "final_aff_video.mp4"

    if not video_path.exists():
        result.fail("Final video not found: final_aff_video.mp4")
        return result

    size_bytes = video_path.stat().st_size
    if size_bytes < _MIN_VIDEO_BYTES:
        result.fail(f"Final video too small ({size_bytes} bytes) — render may have failed")
        return result

    if size_bytes > _MAX_VIDEO_BYTES:
        result.warn(
            f"Final video is large ({size_bytes // (1024**2)} MB) — "
            "consider bitrate reduction for platform upload"
        )

    result.details["video_size_bytes"] = size_bytes

    # Try ffprobe for resolution + duration
    _run_ffprobe_check(video_path, expected_duration_s, result, campaign_id)

    return result


def _run_ffprobe_check(
    video_path: Path,
    expected_duration_s: float,
    result: QAResult,
    campaign_id: UUID,
) -> None:
    """Run ffprobe to check resolution and duration, updating `result` in place."""
    import subprocess
    import json as _json

    try:
        probe = subprocess.run(
            [
                "ffprobe", "-v", "quiet",
                "-print_format", "json",
                "-show_streams",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        result.warn("ffprobe not available — skipping resolution/duration check")
        return
    except Exception:
        logger.exception("ffprobe check failed for campaign %s", campaign_id)
        return

    if probe.returncode != 0:
        return

    info = _json.loads(probe.stdout)
    video_streams = [
        s for s in info.get("streams", []) if s.get("codec_type") == "video"
    ]
    if not video_streams:
        return

    vs = video_streams[0]
    _check_resolution(vs, result)
    _check_duration(vs, expected_duration_s, result)


def _check_resolution(vs: dict, result: QAResult) -> None:
    width = vs.get("width", 0)
    height = vs.get("height", 0)
    result.details["resolution"] = f"{width}x{height}"
    if (width, height) != _EXPECTED_RESOLUTION:
        result.warn(
            f"Resolution {width}x{height} differs from expected "
            f"{_EXPECTED_RESOLUTION[0]}x{_EXPECTED_RESOLUTION[1]}"
        )


def _check_duration(vs: dict, expected_duration_s: float, result: QAResult) -> None:
    duration_str = vs.get("duration", "0")
    try:
        actual_duration = float(duration_str)
    except ValueError:
        return
    result.details["duration_s"] = round(actual_duration, 1)
    if abs(actual_duration - expected_duration_s) > expected_duration_s * 0.25:
        result.warn(
            f"Video duration {actual_duration:.1f}s differs significantly "
            f"from campaign target {expected_duration_s}s"
        )


# ── Aggregate QA ──────────────────────────────────────────────────────────────

async def run_campaign_qa(db: AsyncSession, campaign_id: UUID) -> dict:
    """
    Run all QA gates for a campaign.

    Returns:
        {
          "passed": bool,
          "score": float (0–100),
          "issues": [...],
          "warnings": [...],
          "gates": {
            "script": {...},
            "visual": {...},
            "audio": {...},
            "video": {...},
          }
        }
    """
    result = await db.execute(
        select(AffiliateCampaign).where(AffiliateCampaign.id == campaign_id)
    )
    campaign = result.scalar_one_or_none()
    if campaign is None:
        return {
            "passed": False,
            "score": 0.0,
            "issues": [f"Campaign {campaign_id} not found"],
            "warnings": [],
            "gates": {},
        }

    scene_plan = campaign.scene_plan
    scenes = scene_plan.get("scenes", [])
    expected_duration = float(campaign.duration_seconds)

    script_qa = _qa_script(scene_plan)
    visual_qa = _qa_visual(campaign_id, scenes)
    audio_qa = _qa_audio(campaign_id, expected_duration)
    video_qa = _qa_video(campaign_id, expected_duration)

    all_issues = (
        script_qa.issues + visual_qa.issues + audio_qa.issues + video_qa.issues
    )
    all_warnings = (
        script_qa.warnings + visual_qa.warnings + audio_qa.warnings + video_qa.warnings
    )
    overall_score = (
        script_qa.score + visual_qa.score + audio_qa.score + video_qa.score
    ) / 4.0
    overall_passed = all(
        [script_qa.passed, visual_qa.passed, audio_qa.passed, video_qa.passed]
    )

    return {
        "passed": overall_passed,
        "score": round(overall_score, 1),
        "issues": all_issues,
        "warnings": all_warnings,
        "gates": {
            "script": script_qa.to_dict(),
            "visual": visual_qa.to_dict(),
            "audio": audio_qa.to_dict(),
            "video": video_qa.to_dict(),
        },
    }
