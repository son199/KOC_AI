import logging
from uuid import UUID
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
import google.generativeai as genai
from google.generativeai.types import GenerationConfig
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import settings
from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.services.koc_service import KOCService

logger = logging.getLogger("body_reference_service")

NICHE_OUTFIT_MAP = {
    "beauty": {
        "full_body": "clean minimal outfit — white or pastel blouse, neat trousers or skirt, simple jewelry",
        "waist_up": "fashionable casual top, light makeup visible, hair neat and styled",
        "close_up_review": "subtle everyday makeup, clean skin focus, minimal accessories",
    },
    "tech": {
        "full_body": "smart casual — neat button shirt or polo, dark trousers, modern sneakers",
        "waist_up": "clean tech-casual top, no busy patterns",
        "close_up_review": "natural face, clean professional look",
    },
    "fashion": {
        "full_body": "trendy contemporary outfit, on-point styling for current season",
        "waist_up": "stylish top, accessorized appropriately",
        "close_up_review": "fashion-forward look, strong but wearable makeup",
    },
    "health": {
        "full_body": "clean activewear or smart casual health-lifestyle outfit",
        "waist_up": "clean natural look, minimal makeup",
        "close_up_review": "fresh clean skin, healthy glow",
    },
    "food": {
        "full_body": "casual approachable outfit, comfortable and clean",
        "waist_up": "casual top, friendly approachable style",
        "close_up_review": "natural friendly expression, minimal makeup",
    },
}

SHOT_CONFIGS = [
    {
        "shot_type": "full_body",
        "pose_description": "standing upright, slight natural lean, both hands visible at sides or one hand slightly raised, friendly open body language",
        "background_style": "clean gradient background matching niche color palette, slight depth of field",
        "aspect_ratio": "9:16 vertical (1024x1792)",
        "filename": "body_full_front.png",
    },
    {
        "shot_type": "waist_up",
        "pose_description": "medium shot from waist up, 3/4 front angle, slight natural hand gesture, direct eye contact with camera",
        "background_style": "blurred lifestyle background matching niche (beauty→vanity/studio, tech→desk/modern space, fashion→urban)",
        "aspect_ratio": "4:5 (1024x1280)",
        "filename": "body_waist_up.png",
    },
    {
        "shot_type": "close_up_review",
        "pose_description": "close-up from collarbone to crown, facing camera directly, expression: engaged and confident, as if addressing audience",
        "background_style": "very soft blurred background, KOC is the clear subject",
        "aspect_ratio": "1:1 (1024x1024)",
        "filename": "body_close_up.png",
    },
]

class BodyReferenceService:
    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.jinja_env = Environment(loader=FileSystemLoader("app/koc_studio/prompts"))

    async def generate_body_prompts(self, koc: KOCProfile) -> list[dict]:
        """
        Render 3 prompts cho 3 shot types.
        Return list[dict] mỗi dict có: shot_type, prompt, filename.
        Character seed được đọc từ koc.asset_paths["character_seed_prompt"] file.
        Raise ValueError nếu phase_2a chưa passed.
        """
        phase_status = koc.phase_status or {}
        if phase_status.get("phase_2a") != "passed":
            raise ValueError("Phase 2A (Face Anchor) must be passed before generating body references.")

        asset_paths = koc.asset_paths or {}
        seed_path_str = asset_paths.get("character_seed_prompt")
        if not seed_path_str or not Path(seed_path_str).exists():
            raise ValueError("Character seed prompt file not found.")

        character_seed_prompt = Path(seed_path_str).read_text(encoding="utf-8")
        template = self.jinja_env.get_template("body_reference.j2")
        outfit_configs = NICHE_OUTFIT_MAP.get(koc.main_niche, NICHE_OUTFIT_MAP["beauty"])

        results = []
        model = genai.GenerativeModel("gemini-2.5-flash")
        for config in SHOT_CONFIGS:
            outfit_style = outfit_configs.get(config["shot_type"], "casual clothes")
            rendered = template.render(
                character_seed_prompt=character_seed_prompt,
                shot_type=config["shot_type"],
                pose_description=config["pose_description"],
                outfit_style=outfit_style,
                background_style=config["background_style"],
                aspect_ratio=config["aspect_ratio"],
                niche=koc.main_niche
            )
            # Query Gemini to refine prompt
            response = model.generate_content(
                contents=rendered,
                generation_config=GenerationConfig(temperature=0.8, max_output_tokens=400)
            )
            prompt_text = response.text.strip().replace("```", "")
            results.append({
                "shot_type": config["shot_type"],
                "prompt": prompt_text,
                "filename": config["filename"]
            })
        return results

    async def confirm_body_references(
        self,
        db: AsyncSession,
        koc_id: UUID,
        selected_files: dict,  # {"full_body": "body_full_front.png", "waist_up": "body_waist_up.png", "close_up": "body_close_up.png"}
    ) -> KOCProfile:
        """
        User xác nhận 3 ảnh body reference.
        Validate từng file tồn tại.
        Update koc.asset_paths:
            "body_full_front", "body_waist_up", "body_close_up"
        Update phase_status["phase_2b"] = "passed"
        """
        koc = await KOCService.get_koc_or_404(db, koc_id)
        body_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "body"
        
        asset_paths = dict(koc.asset_paths or {})
        for shot_type, filename in selected_files.items():
            file_path = body_dir / filename
            if not file_path.exists():
                raise FileNotFoundError(f"Body reference file not found: {file_path}")
            
            # Map selected key to DB asset path key
            db_key = f"body_{shot_type}" if shot_type in ["full_front", "waist_up", "close_up"] else f"body_{shot_type}"
            if shot_type == "full_body":
                db_key = "body_full_front"
            elif shot_type == "waist_up":
                db_key = "body_waist_up"
            elif shot_type == "close_up" or shot_type == "close_up_review":
                db_key = "body_close_up"
                
            asset_paths[db_key] = str(file_path)

        koc.asset_paths = asset_paths
        flag_modified(koc, "asset_paths")

        phase_status = dict(koc.phase_status or {})
        phase_status["phase_2b"] = "passed"
        koc.phase_status = phase_status
        flag_modified(koc, "phase_status")

        await db.commit()
        await db.refresh(koc)
        return koc
