"""
Scene Prompt Service (Phase 9).

Generates image and video prompts for each scene in a campaign,
using Gemini + Jinja2 templates. Results are stored in campaign.asset_paths.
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

logger = logging.getLogger("scene_prompt_service")

_PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
_CAMPAIGN_BASE = Path(settings.STORAGE_BASE_PATH).parent / "campaigns"


def _campaign_dir(campaign_id: UUID) -> Path:
    return _CAMPAIGN_BASE / str(campaign_id)


def _build_character_dna_context(koc: KOCProfile) -> str:
    """
    Đọc character_dna.json + character_seed_prompt.txt của KOC và trả về
    một đoạn text inject vào scene prompt để đảm bảo nhân vật đồng nhất.
    Trả về chuỗi rỗng nếu DNA chưa sẵn sàng.
    """
    asset_paths = koc.asset_paths or {}
    lines = []

    # Character seed prompt (mô tả khuôn mặt đã confirm)
    seed_path_str = asset_paths.get("character_seed_prompt", "")
    if seed_path_str and Path(seed_path_str).exists():
        seed_text = Path(seed_path_str).read_text(encoding="utf-8").strip()
        lines.append(f"CHARACTER SEED (must match exactly): {seed_text}")

    # Hair fingerprint từ DNA
    dna_path_str = asset_paths.get("character_dna", "")
    if dna_path_str and Path(dna_path_str).exists():
        try:
            dna = json.loads(Path(dna_path_str).read_text(encoding="utf-8"))
            hair = dna.get("hair", {})
            hair_desc = hair.get("prompt_descriptor", "")
            if not hair_desc:
                parts = [hair.get("color", ""), hair.get("length", ""), hair.get("style", "")]
                hair_desc = ", ".join(p for p in parts if p)
            if hair_desc:
                lines.append(f"HAIR (DO NOT CHANGE): {hair_desc}")
            skin = dna.get("skin_tone", {})
            if skin.get("description"):
                lines.append(f"SKIN TONE: {skin['description']} ({skin.get('hex', '')})")
        except Exception:
            pass

    return "\n".join(lines)
    return _CAMPAIGN_BASE / str(campaign_id)


class ScenePromptError(Exception):
    """Raised when scene prompt generation fails."""


# ── Image prompts ─────────────────────────────────────────────────────────────

async def generate_image_prompts(db: AsyncSession, campaign_id: UUID) -> list[dict]:
    """
    Generate a Google Flow image prompt for every scene in campaign.scene_plan.
    Returns list of dicts: {index, role, image_prompt}.
    Saves image_prompts.json to campaign directory.
    """
    campaign, koc = await _load_campaign_and_koc(db, campaign_id)

    scenes = campaign.scene_plan.get("scenes", [])
    if not scenes:
        raise ScenePromptError("Campaign has no scenes — run plan-scenes first")

    env = Environment(loader=FileSystemLoader(str(_PROMPTS_DIR)), autoescape=False)
    template = env.get_template("scene_image_prompt.j2")

    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel("gemini-2.5-flash")

    prompts: list[dict] = []
    for scene in scenes:
        rendered = template.render(
            koc_visual_json=json.dumps(koc.asset_paths, ensure_ascii=False),
            product_info_json=json.dumps(campaign.product_info, ensure_ascii=False),
            scene=_SceneView(scene),
        )

        # ── Character DNA injection ────────────────────────────────────────────
        # Lấy character_seed_prompt và hair fingerprint để lock nhân vật
        _dna_context = _build_character_dna_context(koc)
        if _dna_context:
            rendered = rendered + f"\n\nCHARACTER CONSISTENCY LOCK:\n{_dna_context}"
        # ─────────────────────────────────────────────────────────────────────

        response = model.generate_content(
            rendered,
            generation_config=GenerationConfig(temperature=0.8),
        )
        image_prompt = (response.text or "").strip()
        prompts.append(
            {
                "index": scene["index"],
                "role": scene["role"],
                "image_prompt": image_prompt,
            }
        )
        logger.debug("Image prompt generated for scene %d", scene["index"])

    _save_json(prompts, campaign_id, "image_prompts.json")

    # Persist prompts back into scene_plan scenes
    prompt_by_index = {p["index"]: p["image_prompt"] for p in prompts}
    scenes_updated = campaign.scene_plan.get("scenes", [])
    for scene in scenes_updated:
        scene["image_prompt"] = prompt_by_index.get(scene["index"], "")
    campaign.scene_plan["scenes"] = scenes_updated
    campaign.asset_paths["image_prompts"] = str(
        _campaign_dir(campaign_id) / "image_prompts.json"
    )
    flag_modified(campaign, "scene_plan")
    flag_modified(campaign, "asset_paths")
    await db.commit()

    logger.info("Image prompts saved for campaign %s (%d scenes)", campaign_id, len(prompts))
    return prompts


# ── Video prompts ─────────────────────────────────────────────────────────────

async def generate_video_prompts(db: AsyncSession, campaign_id: UUID) -> list[dict]:
    """
    Generate a Grok image-to-video prompt for every scene.
    Returns list of dicts: {index, role, video_prompt}.
    Saves video_prompts.json to campaign directory.
    """
    campaign, _ = await _load_campaign_and_koc(db, campaign_id)

    scenes = campaign.scene_plan.get("scenes", [])
    if not scenes:
        raise ScenePromptError("Campaign has no scenes — run plan-scenes first")

    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel("gemini-2.5-flash")

    prompts: list[dict] = []
    for scene in scenes:
        meta_prompt = _build_video_meta_prompt(scene, campaign.product_info)
        response = model.generate_content(
            meta_prompt,
            generation_config=GenerationConfig(temperature=0.75),
        )
        video_prompt = (response.text or "").strip()
        prompts.append(
            {
                "index": scene["index"],
                "role": scene["role"],
                "video_prompt": video_prompt,
            }
        )
        logger.debug("Video prompt generated for scene %d", scene["index"])

    _save_json(prompts, campaign_id, "video_prompts.json")

    # Persist prompts
    prompt_by_index = {p["index"]: p["video_prompt"] for p in prompts}
    scenes_updated = campaign.scene_plan.get("scenes", [])
    for scene in scenes_updated:
        scene["video_prompt"] = prompt_by_index.get(scene["index"], "")
    campaign.scene_plan["scenes"] = scenes_updated
    campaign.asset_paths["video_prompts"] = str(
        _campaign_dir(campaign_id) / "video_prompts.json"
    )
    flag_modified(campaign, "scene_plan")
    flag_modified(campaign, "asset_paths")
    await db.commit()

    logger.info("Video prompts saved for campaign %s (%d scenes)", campaign_id, len(prompts))
    return prompts


# ── Helpers ───────────────────────────────────────────────────────────────────

class _SceneView:
    """Lightweight wrapper so Jinja2 can access scene dict fields as attributes."""

    def __init__(self, data: dict) -> None:
        self.__dict__.update(data)


async def _load_campaign_and_koc(
    db: AsyncSession, campaign_id: UUID
) -> tuple[AffiliateCampaign, KOCProfile]:
    result = await db.execute(
        select(AffiliateCampaign).where(AffiliateCampaign.id == campaign_id)
    )
    campaign = result.scalar_one_or_none()
    if campaign is None:
        raise ScenePromptError(f"Campaign {campaign_id} not found")

    koc_result = await db.execute(
        select(KOCProfile).where(KOCProfile.id == campaign.koc_id)
    )
    koc = koc_result.scalar_one_or_none()
    if koc is None:
        raise ScenePromptError(f"KOC {campaign.koc_id} not found")
    return campaign, koc


def _build_video_meta_prompt(
    scene: dict, product_info: dict
) -> str:
    return (
        "You are writing a short image-to-video prompt for Grok (X) video generator.\n\n"
        f"Scene role: {scene['role']}\n"
        f"Duration: {scene['duration_seconds']} seconds\n"
        f"Voice text (for context only): \"{scene.get('voice_text', '')}\"\n"
        f"Image description: {scene.get('visual_description', '')}\n"
        f"Product: {product_info.get('title', 'product')}\n\n"
        "Write a camera motion and action prompt for this scene.\n"
        "Rules:\n"
        "- Describe camera movement (slow zoom, dolly, static, etc.).\n"
        "- Describe subject action (KOC gesture, product interaction).\n"
        "- Do not change the product shape or colour.\n"
        "- Do not mutate the KOC face.\n"
        "- Keep motion natural and subtle — avoid rapid cuts.\n"
        "- 1-3 sentences only, plain text, no labels.\n"
    )


def _save_json(data: list[dict], campaign_id: UUID, filename: str) -> None:
    directory = _campaign_dir(campaign_id)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / filename).write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )
