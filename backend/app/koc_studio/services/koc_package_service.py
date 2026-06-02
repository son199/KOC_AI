"""
KOC Package service (Phase 8).

Builds a portable JSON package from all confirmed KOC artefacts,
optionally zips it for download, and validates readiness.
"""

import json
import logging
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.models.schemas import ExportKOCPackageResponse, KOCPackage

logger = logging.getLogger("koc_package_service")

_PACKAGE_JSON_NAME = "koc_package.json"

# ── Required phases + asset keys for a "ready" package ───────────────────────

_REQUIRED_PHASES = ["phase_2", "phase_3", "phase_4", "phase_5", "phase_6", "phase_7"]

_REQUIRED_ASSET_KEYS = [
    "main_koc_reference",
    "sample_voice",
    "sales_brain",
    "test_review_script",
    "koc_test_video",
]


def _collect_missing(koc: KOCProfile) -> list[str]:
    """Return a list of human-readable missing items (phases + assets)."""
    phase_status: dict = koc.phase_status or {}
    asset_paths: dict = koc.asset_paths or {}
    missing: list[str] = []

    for phase in _REQUIRED_PHASES:
        if phase_status.get(phase) != "passed":
            missing.append(f"phase {phase} not passed (status: {phase_status.get(phase, 'not_started')})")

    for key in _REQUIRED_ASSET_KEYS:
        if not asset_paths.get(key):
            missing.append(f"asset_paths['{key}'] is missing")

    return missing


def _load_json_asset(koc_dir: Path, sub: str, filename: str) -> dict:
    """Load a JSON file from the KOC directory; return empty dict on failure."""
    path = koc_dir / sub / filename
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            logger.warning("Could not parse JSON asset %s", path)
    return {}


def _build_koc_package(koc: KOCProfile) -> KOCPackage:
    """Assemble a KOCPackage from the KOC model and its disk artefacts."""
    koc_dir = Path(settings.STORAGE_BASE_PATH) / str(koc.id)
    asset_paths: dict = koc.asset_paths or {}
    identity: dict = koc.identity or {}

    # Visual metadata from identity / asset_paths
    visual: dict = {
        "main_reference": asset_paths.get("main_koc_reference"),
        "style_variants": asset_paths.get("style_variants", []),
        "color_palette": identity.get("color_palette"),
        "visual_style": identity.get("visual_style"),
    }

    # Voice metadata
    voice: dict = {
        "sample_voice": asset_paths.get("sample_voice"),
        "voice_style": identity.get("voice_style"),
        "language": identity.get("language"),
        "accent": identity.get("accent"),
    }

    # Speaking style from JSON artefact
    speaking_style: dict = {}
    ss_filename = asset_paths.get("speaking_style")
    if ss_filename:
        speaking_style = _load_json_asset(koc_dir, "scripts", ss_filename)

    # Sales brain from JSON artefact
    sales_brain: dict = {}
    sb_filename = asset_paths.get("sales_brain")
    if sb_filename:
        sales_brain = _load_json_asset(koc_dir, "scripts", sb_filename)

    # Compliance rules from JSON artefact
    compliance_rules: dict = {}
    cr_filename = asset_paths.get("compliance_report")
    if cr_filename:
        compliance_rules = _load_json_asset(koc_dir, "compliance", cr_filename)

    # Test video info
    test_video: dict = {
        "video_file": asset_paths.get("koc_test_video"),
        "manifest_file": asset_paths.get("test_video_manifest"),
        "caption_file": asset_paths.get("koc_test_video_caption"),
    }

    return KOCPackage(
        koc_id=koc.id,
        name=koc.name,
        market=koc.market,
        niche=koc.niche,
        identity=identity,
        visual=visual,
        voice=voice,
        speaking_style=speaking_style,
        sales_brain=sales_brain,
        compliance_rules=compliance_rules,
        test_video=test_video,
        asset_paths=asset_paths,
        created_at=datetime.now(tz=timezone.utc),
    )


async def build_package(
    koc_id: str,
    db: AsyncSession,
) -> ExportKOCPackageResponse:
    """
    Build the KOC JSON package and write it to disk.

    Returns ExportKOCPackageResponse with the package path and readiness status.
    """
    result = await db.execute(select(KOCProfile).where(KOCProfile.id == koc_id))
    koc: KOCProfile | None = result.scalar_one_or_none()
    if koc is None:
        raise ValueError(f"KOC {koc_id} not found")

    missing_items = _collect_missing(koc)
    ready = len(missing_items) == 0

    package = _build_koc_package(koc)

    koc_dir = Path(settings.STORAGE_BASE_PATH) / str(koc.id)
    package_dir = koc_dir / "package"
    package_dir.mkdir(parents=True, exist_ok=True)

    package_path = package_dir / _PACKAGE_JSON_NAME
    package_path.write_text(package.model_dump_json(indent=2), encoding="utf-8")

    logger.info("KOC package written to %s", package_path)

    return ExportKOCPackageResponse(
        koc_id=koc.id,
        package_path=str(package_path),
        zip_path=None,
        ready=ready,
        missing_items=missing_items,
    )


async def export_package_zip(
    koc_id: str,
    db: AsyncSession,
) -> ExportKOCPackageResponse:
    """
    Build the JSON package (if not present), then bundle it with all binary
    artefacts into a ZIP archive.  Returns the path to the ZIP.
    """
    result = await db.execute(select(KOCProfile).where(KOCProfile.id == koc_id))
    koc: KOCProfile | None = result.scalar_one_or_none()
    if koc is None:
        raise ValueError(f"KOC {koc_id} not found")

    missing_items = _collect_missing(koc)
    ready = len(missing_items) == 0

    koc_dir = Path(settings.STORAGE_BASE_PATH) / str(koc.id)
    package_dir = koc_dir / "package"
    package_dir.mkdir(parents=True, exist_ok=True)

    package_path = package_dir / _PACKAGE_JSON_NAME
    if not package_path.exists():
        package = _build_koc_package(koc)
        package_path.write_text(package.model_dump_json(indent=2), encoding="utf-8")

    zip_path = package_dir / f"koc_{koc_id}_export.zip"

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(package_path, arcname="koc_package.json")

        asset_paths: dict = koc.asset_paths or {}
        _add_asset_to_zip(zf, koc_dir, asset_paths, "main_koc_reference", "assets")
        _add_asset_to_zip(zf, koc_dir, asset_paths, "sample_voice", "assets/voice")
        _add_asset_to_zip(zf, koc_dir, asset_paths, "koc_test_video", "videos")
        _add_asset_to_zip(zf, koc_dir, asset_paths, "test_video_manifest", "videos")
        _add_asset_to_zip(zf, koc_dir, asset_paths, "koc_test_video_caption", "captions")
        _add_asset_to_zip(zf, koc_dir, asset_paths, "test_review_script", "scripts")
        _add_asset_to_zip(zf, koc_dir, asset_paths, "sales_brain", "scripts")
        _add_asset_to_zip(zf, koc_dir, asset_paths, "compliance_report", "compliance")

    logger.info("KOC ZIP exported to %s", zip_path)

    return ExportKOCPackageResponse(
        koc_id=koc.id,
        package_path=str(package_path),
        zip_path=str(zip_path),
        ready=ready,
        missing_items=missing_items,
    )


def _add_asset_to_zip(
    zf: zipfile.ZipFile,
    koc_dir: Path,
    asset_paths: dict,
    key: str,
    sub_dir: str,
) -> None:
    """Add a single asset file into the ZIP under sub_dir/filename."""
    filename = asset_paths.get(key)
    if not filename:
        return
    for candidate in [
        koc_dir / sub_dir / filename,
        koc_dir / "assets" / filename,
        koc_dir / filename,
    ]:
        if candidate.exists():
            zf.write(candidate, arcname=f"{sub_dir}/{filename}")
            return


async def validate_package(
    koc_id: str,
    db: AsyncSession,
) -> ExportKOCPackageResponse:
    """
    Check readiness without writing any files.
    Returns the current missing_items list and ready flag.
    """
    result = await db.execute(select(KOCProfile).where(KOCProfile.id == koc_id))
    koc: KOCProfile | None = result.scalar_one_or_none()
    if koc is None:
        raise ValueError(f"KOC {koc_id} not found")

    missing_items = _collect_missing(koc)
    ready = len(missing_items) == 0

    koc_dir = Path(settings.STORAGE_BASE_PATH) / str(koc.id)
    package_path = koc_dir / "package" / _PACKAGE_JSON_NAME

    return ExportKOCPackageResponse(
        koc_id=koc.id,
        package_path=str(package_path),
        zip_path=None,
        ready=ready,
        missing_items=missing_items,
    )
