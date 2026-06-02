"""
Campaign Planner Service (Phase 9).

Generates a scene-by-scene plan for an affiliate campaign video using Gemini.
"""

import json
import logging
from pathlib import Path
from uuid import UUID

from jinja2 import Environment, FileSystemLoader
import google.generativeai as genai
from google.generativeai.types import GenerationConfig
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import settings
from app.koc_studio.models.campaign import AffiliateCampaign
from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.models.schemas import CampaignScene, CampaignScenePlan
from app.koc_studio.services.koc_package_service import build_package

logger = logging.getLogger("campaign_planner_service")

_PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
_CAMPAIGN_BASE = Path(settings.STORAGE_BASE_PATH).parent / "campaigns"

_MIN_SCENES = 4
_MAX_SCENES = 10


class CampaignPlannerError(Exception):
    """Raised when scene planning fails."""


# ── Internal helpers ──────────────────────────────────────────────────────────

def _campaign_dir(campaign_id: UUID) -> Path:
    return _CAMPAIGN_BASE / str(campaign_id)


def _load_campaign_sync(scene_plan_data: dict, campaign_id: UUID) -> None:
    """Save scene_plan.json to disk."""
    path = _campaign_dir(campaign_id) / "scene_plan.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(scene_plan_data, indent=2, ensure_ascii=False), encoding="utf-8")


def _validate_plan(plan: CampaignScenePlan, requested_duration: int) -> None:
    """Raise CampaignPlannerError on invalid plan content."""
    if not (_MIN_SCENES <= len(plan.scenes) <= _MAX_SCENES):
        raise CampaignPlannerError(
            f"Scene count {len(plan.scenes)} is outside [{_MIN_SCENES}, {_MAX_SCENES}]"
        )
    for scene in plan.scenes:
        if not scene.voice_text.strip():
            raise CampaignPlannerError(f"Scene {scene.index} has empty voice_text")
        if not scene.visual_description.strip():
            raise CampaignPlannerError(f"Scene {scene.index} has empty visual_description")

    duration_delta = abs(plan.total_duration_seconds - requested_duration)
    if duration_delta > requested_duration * 0.3:
        logger.warning(
            "Total duration %.1f differs from requested %d by %.0f%% — proceeding anyway",
            plan.total_duration_seconds,
            requested_duration,
            (duration_delta / requested_duration) * 100,
        )


# ── Public API ────────────────────────────────────────────────────────────────

async def create_scene_plan(db: AsyncSession, campaign_id: UUID) -> CampaignScenePlan:
    """
    Generate and persist a CampaignScenePlan for the given campaign.

    Steps:
    1. Load AffiliateCampaign + KOCProfile from DB.
    2. Build KOC package dict (reuses Phase 8 logic).
    3. Render Jinja2 prompt.
    4. Call Gemini with JSON mode.
    5. Parse + validate CampaignScenePlan.
    6. Persist scene_plan to DB and disk.
    """
    result = await db.execute(
        select(AffiliateCampaign).where(AffiliateCampaign.id == campaign_id)
    )
    campaign = result.scalar_one_or_none()
    if campaign is None:
        raise CampaignPlannerError(f"Campaign {campaign_id} not found")

    koc_result = await db.execute(
        select(KOCProfile).where(KOCProfile.id == campaign.koc_id)
    )
    koc = koc_result.scalar_one_or_none()
    if koc is None:
        raise CampaignPlannerError(f"KOC {campaign.koc_id} not found")

    # Build KOC package dict (validate=False to avoid blocking on incomplete phases)
    koc_package = await build_package(db, koc.id, validate=False)

    # Render Jinja2 prompt
    env = Environment(loader=FileSystemLoader(str(_PROMPTS_DIR)), autoescape=False)
    template = env.get_template("campaign_scene_plan.j2")
    prompt = template.render(
        koc_package_json=json.dumps(koc_package, ensure_ascii=False, default=str),
        product_info_json=json.dumps(campaign.product_info, ensure_ascii=False),
        sales_brain_json=json.dumps(koc.sales_brain, ensure_ascii=False),
        platform=campaign.platform,
        duration_seconds=campaign.duration_seconds,
        campaign_goal=campaign.campaign_goal,
        style_hint=campaign.style_hint,
    )

    # Gemini call (synchronous method)
    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content(
        prompt,
        generation_config=GenerationConfig(
            response_mime_type="application/json",
            temperature=0.7,
        ),
    )

    raw = (response.text or "").strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CampaignPlannerError(f"Gemini returned invalid JSON: {exc}") from exc

    # Normalise scene list — inject campaign_id before parsing
    parsed["campaign_id"] = str(campaign_id)
    plan = CampaignScenePlan.model_validate(parsed)

    _validate_plan(plan, campaign.duration_seconds)

    # Persist
    plan_dict = json.loads(plan.model_dump_json())
    campaign.scene_plan = plan_dict
    campaign.status = "scene_planned"
    flag_modified(campaign, "scene_plan")
    await db.commit()
    await db.refresh(campaign)

    _load_campaign_sync(plan_dict, campaign_id)
    logger.info("Scene plan created for campaign %s (%d scenes)", campaign_id, len(plan.scenes))
    return plan
