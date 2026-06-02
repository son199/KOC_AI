"""
Caption generation service for KOC Test Video.

Converts a ReviewScript into time-stamped SRT/ASS caption files
that FFmpeg can burn into video.
"""

import logging
import re
from pathlib import Path

from app.koc_studio.models.schemas import CaptionSegment, ReviewScript

logger = logging.getLogger("caption_service")

# Maximum characters per caption line before wrapping
_MAX_LINE_CHARS = 42
# Minimum segment duration in seconds
_MIN_SEG_DURATION = 0.5


def _srt_timestamp(seconds: float) -> str:
    """Convert float seconds → SRT timestamp HH:MM:SS,mmm."""
    millis = int(round(seconds * 1000))
    hh = millis // 3_600_000
    millis %= 3_600_000
    mm = millis // 60_000
    millis %= 60_000
    ss = millis // 1_000
    ms = millis % 1_000
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def _split_text(text: str, max_chars: int = _MAX_LINE_CHARS) -> str:
    """
    Break long text into lines of at most max_chars characters.
    Returns the lines joined by '\\n'.
    """
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip() if current else word
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return "\n".join(lines)


def _get_text_chunks(script_text: str) -> list[str]:
    """
    Split script_text into short phrase chunks suitable for captioning.
    Splits on sentence boundaries first, then on commas for long phrases.
    """
    raw_chunks = re.split(r"(?<=[.!?\n])\s*", script_text.strip())
    chunks: list[str] = []
    for chunk in raw_chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        if len(chunk) > _MAX_LINE_CHARS * 2:
            sub = re.split(r"(?<=,)\s*", chunk)
            for s in sub:
                s = s.strip()
                if s:
                    chunks.append(s)
        else:
            chunks.append(chunk)
    return chunks


def estimate_caption_segments(
    script_text: str,
    audio_duration: float,
) -> list[CaptionSegment]:
    """
    Split script_text into caption segments timed to fit audio_duration.

    Strategy:
    - Split on sentence boundaries first (. ! ? newline).
    - Then further split long sentences on commas if line > MAX_LINE_CHARS.
    - Assign timing proportionally by character count.
    - Clamp each segment to MIN_SEG_DURATION.
    """
    if not script_text.strip():
        return []

    chunks = _get_text_chunks(script_text)

    if not chunks:
        return []

    total_chars = sum(len(c) for c in chunks)
    if total_chars == 0:
        return []

    segments: list[CaptionSegment] = []
    cursor = 0.0
    for idx, chunk in enumerate(chunks):
        proportion = len(chunk) / total_chars
        raw_duration = audio_duration * proportion
        duration = max(raw_duration, _MIN_SEG_DURATION)
        start = cursor
        end = min(cursor + duration, audio_duration)
        # Avoid zero-length segment at end
        if end <= start:
            end = start + _MIN_SEG_DURATION
        segments.append(
            CaptionSegment(
                index=idx,
                start=round(start, 3),
                end=round(end, 3),
                text=_split_text(chunk),
            )
        )
        cursor = end

    return segments


def estimate_caption_segments_from_review_script(
    script: ReviewScript,
    audio_duration: float,
) -> list[CaptionSegment]:
    """
    Build captions using per-segment timing from ReviewScript when available.
    Falls back to estimate_caption_segments if timing is missing.
    """
    segs = script.segments
    if not segs:
        return estimate_caption_segments(script.full_script, audio_duration)

    cursor = 0.0
    caption_segs: list[CaptionSegment] = []
    total_script_duration = sum(s.estimated_seconds for s in segs)
    scale = audio_duration / total_script_duration if total_script_duration > 0 else 1.0

    for idx, seg in enumerate(segs):
        duration = max(seg.estimated_seconds * scale, _MIN_SEG_DURATION)
        start = cursor
        end = min(cursor + duration, audio_duration)
        if end <= start:
            end = start + _MIN_SEG_DURATION
        caption_segs.append(
            CaptionSegment(
                index=idx,
                start=round(start, 3),
                end=round(end, 3),
                text=_split_text(seg.text),
            )
        )
        cursor = end

    return caption_segs


def write_srt(segments: list[CaptionSegment], output_path: Path) -> Path:
    """Write segments to a .srt subtitle file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for seg in segments:
        lines.append(str(seg.index + 1))
        lines.append(f"{_srt_timestamp(seg.start)} --> {_srt_timestamp(seg.end)}")
        lines.append(seg.text)
        lines.append("")  # blank line between entries
    output_path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("SRT written: %s (%d segments)", output_path, len(segments))
    return output_path


def write_ass(
    segments: list[CaptionSegment],
    output_path: Path,
    style: str = "tiktok",
) -> Path:
    """
    Write segments to an .ass (Advanced SubStation Alpha) file.
    FFmpeg can burn these with richer styling than SRT.
    """
    style_defs = {
        "tiktok": (
            "Style: Default,Arial,52,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,"
            "0,0,0,0,100,100,0,0,1,2.5,1.5,2,10,10,30,1"
        ),
        "minimal": (
            "Style: Default,Arial,40,&H00FFFFFF,&H000000FF,&H00000000,&HA0000000,"
            "0,0,0,0,100,100,0,0,1,1.5,0.5,2,10,10,25,1"
        ),
        "bold": (
            "Style: Default,Arial Black,56,&H00FFFF00,&H000000FF,&H00000000,&H80000000,"
            "-1,0,0,0,100,100,0,0,1,3,1.5,2,10,10,30,1"
        ),
        "clean": (
            "Style: Default,Helvetica Neue,44,&H00FFFFFF,&H000000FF,&H00000000,&H60000000,"
            "0,0,0,0,100,100,0,0,1,2,1,2,10,10,28,1"
        ),
    }
    chosen_style = style_defs.get(style, style_defs["tiktok"])

    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding\n"
        f"{chosen_style}\n"
        "\n"
        "[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )

    def ass_time(s: float) -> str:
        total_cs = int(round(s * 100))
        hh = total_cs // 360_000
        total_cs %= 360_000
        mm = total_cs // 6_000
        total_cs %= 6_000
        ss = total_cs // 100
        cs = total_cs % 100
        return f"{hh:01d}:{mm:02d}:{ss:02d}.{cs:02d}"

    events: list[str] = []
    for seg in segments:
        # Replace newlines with ASS line break
        text = seg.text.replace("\n", r"\N")
        events.append(
            f"Dialogue: 0,{ass_time(seg.start)},{ass_time(seg.end)},Default,,0,0,0,,{text}"
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    logger.info("ASS written: %s (%d segments)", output_path, len(segments))
    return output_path


def validate_captions(segments: list[CaptionSegment]) -> list[str]:
    """
    Returns a list of validation issues.  Empty list = no problems.
    """
    issues: list[str] = []
    for i, seg in enumerate(segments):
        if seg.end <= seg.start:
            issues.append(f"Segment {i}: end ({seg.end}) <= start ({seg.start})")
        if not seg.text.strip():
            issues.append(f"Segment {i}: empty text")
        if i > 0:
            prev = segments[i - 1]
            if seg.start < prev.end - 0.05:  # allow 50ms overlap tolerance
                issues.append(
                    f"Segments {i - 1}–{i} overlap: "
                    f"prev ends {prev.end}, current starts {seg.start}"
                )
    return issues
