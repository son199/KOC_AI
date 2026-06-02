"""
FFmpeg-based test video renderer for KOC Test Video (Phase 7).

Composes a 9:16 vertical video from:
  - A portrait image (looped / zoompan animated)
  - An audio track
  - Burned subtitles from an .srt or .ass caption file

No Node.js or Remotion dependency.  Pure FFmpeg subprocess.
"""

import asyncio
import logging
import shutil
import subprocess
from pathlib import Path

logger = logging.getLogger("test_video_renderer")

# Target resolution for TikTok / Reels
_TARGET_W = 1080
_TARGET_H = 1920

# Encoding presets
_LIBX264_PRESET = "fast"
_CRF = "23"

# Subtitle ASS style → filter mapping
_SUBTITLE_EXT_MAP = {".ass": "ass", ".srt": "subtitles"}


class VideoRenderError(Exception):
    """Raised when FFmpeg fails to produce the output video."""


def has_nvenc() -> bool:
    """Return True if h264_nvenc encoder is available on this system."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    try:
        result = subprocess.run(
            [ffmpeg, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return "h264_nvenc" in result.stdout
    except Exception:
        return False


def ffprobe_duration(path: Path) -> float:
    """
    Use ffprobe to get the duration of a media file in seconds.
    Raises VideoRenderError if ffprobe fails.
    """
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise VideoRenderError("ffprobe not found. Install FFmpeg suite.")
    try:
        result = subprocess.run(
            [
                ffprobe,
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return float(result.stdout.strip())
    except Exception as exc:
        raise VideoRenderError(f"ffprobe failed on {path}: {exc}") from exc


def build_ffmpeg_command(
    portrait_path: Path,
    audio_path: Path,
    caption_path: Path,
    output_path: Path,
    audio_duration: float,
    background_style: str,
    caption_style: str,
    use_nvenc: bool,
) -> list[str]:
    """
    Build the FFmpeg command list.

    Filter graph strategy:
    1. Scale portrait to fill 1080x1920 (padding if needed).
    2. Apply subtle zoompan animation.
    3. Optionally blur & composite for "studio" backgrounds.
    4. Burn subtitle file.
    5. Mix audio.

    Args:
        portrait_path:    Path to source image (PNG/JPG).
        audio_path:       Path to voice audio (MP3/WAV).
        caption_path:     Path to subtitle file (.srt or .ass).
        output_path:      Destination MP4.
        audio_duration:   Audio length in seconds (controls loop length).
        background_style: "studio" | "lifestyle" | "gradient" | "clean_product"
        caption_style:    "tiktok" | "minimal" | "bold" | "clean"
        use_nvenc:        If True use h264_nvenc encoder.
    """
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"

    # Determine subtitle filter string
    cap_ext = caption_path.suffix.lower()
    sub_filter_name = _SUBTITLE_EXT_MAP.get(cap_ext, "subtitles")
    # FFmpeg needs forward slashes even on Windows; escape colons in path
    cap_path_str = str(caption_path).replace("\\", "/").replace(":", "\\:")
    subtitle_filter = f"{sub_filter_name}=filename='{cap_path_str}'"

    # ── Video filter chain ──────────────────────────────────────────────────
    # [0:v] = portrait image streamed as video via -loop 1

    if background_style == "gradient":
        # Generate gradient background from lavfi, overlay portrait centred
        video_filter = (
            f"color=c=0x1a1a2e:s={_TARGET_W}x{_TARGET_H}:r=30[bg];"
            f"[0:v]scale={_TARGET_W}:{_TARGET_H}:force_original_aspect_ratio=decrease,"
            f"pad={_TARGET_W}:{_TARGET_H}:(ow-iw)/2:(oh-ih)/2:color=0x1a1a2e[portrait];"
            f"[bg][portrait]overlay=0:0,"
            f"zoompan=z='min(zoom+0.0015,1.06)':d={int(audio_duration * 30)}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={_TARGET_W}x{_TARGET_H}:fps=30,"
            f"{subtitle_filter}"
        )
    elif background_style == "studio":
        # Blurred copy as background + sharp portrait centred
        video_filter = (
            f"[0:v]scale={_TARGET_W}:{_TARGET_H}:force_original_aspect_ratio=increase,"
            f"crop={_TARGET_W}:{_TARGET_H},"
            f"boxblur=20:5[blurred];"
            f"[0:v]scale=-2:{_TARGET_H}[sharp];"
            f"[blurred][sharp]overlay=(W-w)/2:0,"
            f"zoompan=z='min(zoom+0.001,1.04)':d={int(audio_duration * 30)}:x='iw/2-(iw/zoom/2)':y='ih/4-(ih/zoom/4)':s={_TARGET_W}x{_TARGET_H}:fps=30,"
            f"{subtitle_filter}"
        )
    else:
        # Generic: scale-and-pad to 9:16, then zoom
        video_filter = (
            f"[0:v]scale={_TARGET_W}:{_TARGET_H}:force_original_aspect_ratio=decrease,"
            f"pad={_TARGET_W}:{_TARGET_H}:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"zoompan=z='min(zoom+0.001,1.03)':d={int(audio_duration * 30)}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={_TARGET_W}x{_TARGET_H}:fps=30,"
            f"{subtitle_filter}"
        )

    # ── Encoder ─────────────────────────────────────────────────────────────
    if use_nvenc:
        video_enc = ["-c:v", "h264_nvenc", "-preset", "fast", "-b:v", "4M"]
    else:
        video_enc = ["-c:v", "libx264", "-preset", _LIBX264_PRESET, "-crf", _CRF]

    cmd = [
        ffmpeg,
        "-y",  # overwrite output
        "-loop", "1",
        "-i", str(portrait_path),
        "-i", str(audio_path),
        "-filter_complex", video_filter,
        "-map", "0:v",
        "-map", "1:a",
        "-c:a", "aac",
        "-b:a", "128k",
        "-t", str(audio_duration),
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-shortest",
        *video_enc,
        str(output_path),
    ]
    return cmd


class TestVideoRenderer:
    """Orchestrates building a KOC test video via FFmpeg."""

    async def render_test_video(
        self,
        portrait_path: Path,
        audio_path: Path,
        caption_path: Path,
        output_path: Path,
        background_style: str = "studio",
        caption_style: str = "tiktok",
    ) -> Path:
        """
        Render a 9:16 test video.

        Args:
            portrait_path:    KOC portrait image.
            audio_path:       Voice audio file.
            caption_path:     Subtitle file (.srt or .ass).
            output_path:      Target .mp4 path.
            background_style: Visual background mode.
            caption_style:    Subtitle appearance.

        Returns:
            output_path on success.

        Raises:
            VideoRenderError on failure.
        """
        return await asyncio.to_thread(
            self._sync_render,
            portrait_path,
            audio_path,
            caption_path,
            output_path,
            background_style,
            caption_style,
        )

    def _sync_render(
        self,
        portrait_path: Path,
        audio_path: Path,
        caption_path: Path,
        output_path: Path,
        background_style: str,
        caption_style: str,
        timeout: int = 300,
    ) -> Path:
        """Blocking render, safe to call via asyncio.to_thread."""
        if not shutil.which("ffmpeg"):
            raise VideoRenderError(
                "ffmpeg not found in PATH. Install FFmpeg: https://ffmpeg.org/download.html"
            )

        # Validate inputs
        for p in (portrait_path, audio_path, caption_path):
            if not p.exists():
                raise VideoRenderError(f"Required input not found: {p}")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Probe audio duration
        audio_duration = ffprobe_duration(audio_path)
        if audio_duration <= 0:
            raise VideoRenderError(f"Invalid audio duration: {audio_duration}")

        use_nvenc = has_nvenc()
        if use_nvenc:
            logger.info("h264_nvenc available — using GPU encoder")
        else:
            logger.info("h264_nvenc not available — falling back to libx264")

        cmd = build_ffmpeg_command(
            portrait_path=portrait_path,
            audio_path=audio_path,
            caption_path=caption_path,
            output_path=output_path,
            audio_duration=audio_duration,
            background_style=background_style,
            caption_style=caption_style,
            use_nvenc=use_nvenc,
        )

        logger.info("FFmpeg command: %s", " ".join(cmd))

        exit_code = self._run_ffmpeg(cmd, timeout)

        # If nvenc failed, retry with libx264
        if exit_code != 0 and use_nvenc:
            logger.warning("nvenc render failed (exit %d), retrying with libx264", exit_code)
            cmd = build_ffmpeg_command(
                portrait_path=portrait_path,
                audio_path=audio_path,
                caption_path=caption_path,
                output_path=output_path,
                audio_duration=audio_duration,
                background_style=background_style,
                caption_style=caption_style,
                use_nvenc=False,
            )
            exit_code = self._run_ffmpeg(cmd, timeout)

        if exit_code != 0:
            raise VideoRenderError(f"FFmpeg exited with code {exit_code}")

        # Verify output file size
        if not output_path.exists() or output_path.stat().st_size < 100_000:
            raise VideoRenderError(
                f"Output file too small or missing: {output_path} "
                f"({output_path.stat().st_size if output_path.exists() else 0} bytes)"
            )

        actual_duration = ffprobe_duration(output_path)
        logger.info(
            "Video rendered: %s (%.1fs, %.1f MB)",
            output_path,
            actual_duration,
            output_path.stat().st_size / 1_048_576,
        )
        return output_path

    @staticmethod
    def _run_ffmpeg(cmd: list[str], timeout: int) -> int:
        """Run FFmpeg, stream stderr to logger, return exit code."""
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            if proc.returncode != 0:
                logger.error("FFmpeg stderr:\n%s", proc.stderr[-4000:])
            return proc.returncode
        except subprocess.TimeoutExpired:
            raise VideoRenderError(f"FFmpeg timed out after {timeout}s")
        except Exception as exc:
            raise VideoRenderError(f"FFmpeg process error: {exc}") from exc
