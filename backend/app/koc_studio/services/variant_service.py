"""
Variant Engine Service (Phase 10).

Generates script variants (hook + CTA), scene visual-direction variants,
and selects the best variant by score.
"""

import json
import logging
from pathlib import Path
from typing import Any
from uuid import UUID

import google.generativeai as genai
from google.generativeai.types import GenerationConfig
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import settings
from app.koc_studio.models.campaign import AffiliateCampaign

logger = logging.getLogger("variant_service")

_CAMPAIGN_BASE = Path(settings.STORAGE_BASE_PATH).parent / "campaigns"

# ── Exceptions ────────────────────────────────────────────────────────────────

class VariantServiceError(Exception):
    """Raised when variant generation fails."""


# ── Internal helpers ──────────────────────────────────────────────────────────

def _variants_dir(campaign_id: UUID) -> Path:
    d = _CAMPAIGN_BASE / str(campaign_id) / "variants"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _save_variants(data: list[dict], campaign_id: UUID, filename: str) -> None:
    path = _variants_dir(campaign_id) / filename
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("Saved %d variants to %s", len(data), path)


async def _load_campaign(db: AsyncSession, campaign_id: UUID) -> AffiliateCampaign:
    result = await db.execute(
        select(AffiliateCampaign).where(AffiliateCampaign.id == campaign_id)
    )
    campaign = result.scalar_one_or_none()
    if campaign is None:
        raise VariantServiceError(f"Campaign {campaign_id} not found")
    if not campaign.scene_plan.get("scenes"):
        raise VariantServiceError("Campaign has no scene plan — run plan-scenes first")
    return campaign


def _build_model() -> Any:
    genai.configure(api_key=settings.GEMINI_API_KEY)
    return genai.GenerativeModel("gemini-2.5-flash")


def _call_gemini_json(model: Any, prompt: str) -> list[dict]:
    """Call Gemini and parse JSON array response."""
    resp = model.generate_content(
        prompt,
        generation_config=GenerationConfig(response_mime_type="application/json"),
    )
    raw = resp.text.strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise VariantServiceError(f"Gemini returned non-JSON: {raw[:200]}") from exc
    if not isinstance(parsed, list):
        raise VariantServiceError(f"Expected JSON array, got: {type(parsed)}")
    return parsed


# ── Public API ────────────────────────────────────────────────────────────────

async def generate_script_variants(
    db: AsyncSession, campaign_id: UUID, count: int = 5
) -> list[dict]:
    """
    Generate `count` hook + CTA variants for a campaign.

    Each variant contains:
      - variant_id (int)
      - hook (str) — first 3 seconds script
      - cta (str) — call-to-action text
      - full_script (str) — complete voiceover script variation
      - style_note (str) — brief description of approach
    """
    campaign = await _load_campaign(db, campaign_id)
    model = _build_model()

    scene_plan = campaign.scene_plan
    full_script = scene_plan.get("full_voiceover_script", "")
    cta_original = scene_plan.get("cta_text", "")
    product_name = campaign.product_name
    platform = campaign.platform
    goal = campaign.campaign_goal

    prompt = f"""You are an expert affiliate video copywriter.

Given this original campaign script, generate {count} distinct creative VARIANTS.

ORIGINAL:
- Product: {product_name}
- Platform: {platform}
- Goal: {goal}
- CTA: {cta_original}
- Full script: {full_script}

RULES:
1. Each variant must have a DIFFERENT hook style (question, bold claim, story, shock stat, relatable pain).
2. CTA must stay commercially safe — no false urgency or fake scarcity.
3. Keep product facts unchanged. Do NOT invent specs.
4. Keep total word count within ±20% of the original.
5. Output language: same as the original script.
6. Respond ONLY with a valid JSON array. No markdown, no explanation.

REQUIRED JSON FORMAT (array of {count} objects):
[
  {{
    "variant_id": 1,
    "hook": "<first 3 seconds script>",
    "cta": "<call to action>",
    "full_script": "<complete voiceover>",
    "style_note": "<brief description of this variant's approach>"
  }}
]
"""

    variants = _call_gemini_json(model, prompt)
    # Ensure required fields
    validated: list[dict] = []
    for i, v in enumerate(variants[:count]):
        if not isinstance(v, dict):
            continue
        if not v.get("hook") or not v.get("full_script"):
            continue
        v.setdefault("variant_id", i + 1)
        v.setdefault("cta", cta_original)
        v.setdefault("style_note", "")
        validated.append(v)

    if not validated:
        raise VariantServiceError("Gemini returned no valid script variants")

    _save_variants(validated, campaign_id, "script_variants.json")

    # Persist to campaign asset_paths
    asset_paths = dict(campaign.asset_paths)
    asset_paths["script_variants"] = str(_variants_dir(campaign_id) / "script_variants.json")
    campaign.asset_paths = asset_paths
    flag_modified(campaign, "asset_paths")
    await db.flush()

    logger.info("Generated %d script variants for campaign %s", len(validated), campaign_id)
    return validated


async def generate_scene_variants(
    db: AsyncSession, campaign_id: UUID, scene_index: int, count: int = 3
) -> list[dict]:
    """
    Generate `count` visual-direction variants for a single scene.

    Each variant contains:
      - variant_id (int)
      - visual_description (str)
      - image_prompt (str) — prompt for Google Flow
      - video_prompt (str) — motion prompt for Grok
      - mood (str)
    """
    campaign = await _load_campaign(db, campaign_id)
    model = _build_model()

    scenes = campaign.scene_plan.get("scenes", [])
    scene = next((s for s in scenes if s.get("index") == scene_index), None)
    if scene is None:
        raise VariantServiceError(f"Scene index {scene_index} not found in campaign {campaign_id}")

    product_info = campaign.product_info

    prompt = f"""You are a visual director for short-form video ads.

Generate {count} distinct visual-direction variants for this scene:

Scene:
- Index: {scene.get('index')}
- Role: {scene.get('role')}
- Duration: {scene.get('duration_seconds')}s
- Voice text: "{scene.get('voice_text', '')}"
- Current visual description: "{scene.get('visual_description', '')}"
- Product: {product_info.get('title', campaign.product_name)}

RULES:
1. Each variant must have a DIFFERENT visual approach (lighting, angle, composition, setting).
2. Keep the KOC identity consistent — same face, same style.
3. Never mutate product shape or colour.
4. Describe camera motion clearly (slow zoom in, static close-up, Dutch angle, etc.).
5. Output language: Vietnamese.
6. Respond ONLY with a valid JSON array. No markdown.

REQUIRED JSON FORMAT (array of {count} objects):
[
  {{
    "variant_id": 1,
    "visual_description": "<scene visual direction>",
    "image_prompt": "<2-4 sentence still image prompt for AI image generator>",
    "video_prompt": "<1-2 sentence motion/camera prompt for video generator>",
    "mood": "<mood keyword: energetic|calm|dramatic|playful|trustworthy>"
  }}
]
"""

    variants = _call_gemini_json(model, prompt)
    validated: list[dict] = []
    for i, v in enumerate(variants[:count]):
        if not isinstance(v, dict):
            continue
        if not v.get("visual_description"):
            continue
        v.setdefault("variant_id", i + 1)
        v.setdefault("image_prompt", "")
        v.setdefault("video_prompt", "")
        v.setdefault("mood", "")
        validated.append(v)

    if not validated:
        raise VariantServiceError(f"No valid scene variants returned for scene {scene_index}")

    _save_variants(validated, campaign_id, f"scene_{scene_index}_variants.json")

    logger.info(
        "Generated %d visual variants for campaign %s scene %d",
        len(validated),
        campaign_id,
        scene_index,
    )
    return validated


def select_best_variant_by_score(variants: list[dict]) -> dict:
    """
    Select the best variant from a list using a simple heuristic scoring model.

    Scoring criteria (higher = better):
      - hook_length: 10–25 words scores highest
      - cta_present: has non-empty CTA (+2)
      - style_diversity: style_note length > 20 chars (+1)
      - no risk keywords in full_script (+2)
    """
    if not variants:
        raise VariantServiceError("Cannot select best variant from empty list")

    _RISK_KEYWORDS = frozenset({
        "guaranteed", "100%", "miracle", "instant cure", "no side effects",
        "chắc chắn", "không tác dụng phụ", "thần kỳ",
    })

    def _score(v: dict) -> float:
        score = 0.0
        hook = v.get("hook", "")
        word_count = len(hook.split())
        if 10 <= word_count <= 25:
            score += 3
        elif word_count < 5:
            score -= 2

        if v.get("cta"):
            score += 2

        style_note = v.get("style_note", "") or v.get("mood", "")
        if len(style_note) > 20:
            score += 1

        full_text = (v.get("full_script", "") + " " + hook).lower()
        risk_count = sum(1 for kw in _RISK_KEYWORDS if kw in full_text)
        score -= risk_count * 1.5

        return score

    best = max(variants, key=_score)
    logger.info("Selected variant_id=%s with score=%.1f", best.get("variant_id"), _score(best))
    return best
