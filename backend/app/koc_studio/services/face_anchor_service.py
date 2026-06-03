import os
import shutil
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

logger = logging.getLogger("face_anchor_service")

MARKET_ETHNICITY_MAP = {
    "VN": "Vietnamese — Southeast Asian, monolid or double eyelid, warm beige to light tan skin, soft rounded face",
    "ID": "Indonesian — Southeast Asian, slightly darker warm skin tone, full lips, rounded to oval face",
    "TH": "Thai — Southeast Asian, light golden skin, defined cheekbones, almond eyes",
    "MY": "Malaysian — Southeast Asian mixed heritage, medium warm skin, varied features",
    "SG": "Singaporean — East/Southeast Asian mixed, light to medium skin, refined features",
    "PH": "Filipino — Southeast Asian, tan warm skin, round face, expressive eyes"
}

HAIR_HINTS_BY_NICHE = {
    "beauty": "glossy healthy hair, can be styled — straight or wavy",
    "tech": "neat professional hair, simple styling",
    "fashion": "fashion-forward hairstyle, trendy cut or style",
    "health": "clean natural hair, tied back or simple",
    "food": "practical neat hair, away from face",
    "finance": "professional polished hair",
    "fitness": "sporty neat hair, can be ponytail hint",
}

VARIATION_HINTS = [
    "slightly rounder face shape",
    "slightly more defined cheekbones",
    "softer more youthful appearance",
    "more mature confident look",
    "wider more expressive eyes",
    "smaller more delicate features",
    "slightly taller nose bridge",
    "fuller lips variation",
]

class FaceAnchorService:
    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.jinja_env = Environment(loader=FileSystemLoader("app/koc_studio/prompts"))

    async def generate_face_prompts(self, koc: KOCProfile, count: int = 8) -> list[str]:
        """
        Sinh count prompts khác nhau cho face generation.
        Mỗi prompt dùng 1 variation_hint khác nhau.
        Return list[str] prompts.
        """
        template = self.jinja_env.get_template("face_anchor.j2")
        prompts = []
        model = genai.GenerativeModel("gemini-2.5-flash")
        for i in range(count):
            rendered = template.render(
                koc=koc,
                market_ethnicity_map=MARKET_ETHNICITY_MAP,
                hair_hint=HAIR_HINTS_BY_NICHE.get(koc.main_niche, "natural neat hair"),
                variation_hint=VARIATION_HINTS[i % len(VARIATION_HINTS)]
            )
            # Gọi Gemini để tinh chỉnh prompt
            response = model.generate_content(
                contents=rendered,
                generation_config=GenerationConfig(temperature=0.85, max_output_tokens=400)
            )
            prompt_text = response.text.strip().replace("```", "")
            if len(prompt_text) < 50:
                raise ValueError(f"Gemini prompt quá ngắn: {prompt_text}")
            prompts.append(prompt_text)
        return prompts

    def build_character_seed_prompt(self, koc: KOCProfile, confirmed_face_description: str) -> str:
        """
        Sau khi user confirm face, tạo character seed prompt.
        Đây là prompt BASE dùng cho mọi lần generate ảnh sau.
        Format: "A {age}-year-old {ethnicity} {gender} KOC, {face_description}, ..."
        """
        age_map = {"age_18_24": "22", "age_25_34": "28", "age_35_44": "38", "age_45_plus": "47"}
        age = age_map.get(koc.age_range, "25")
        ethnicity = MARKET_ETHNICITY_MAP.get(koc.market, "Southeast Asian").split(" —")[0]
        gender_word = "woman" if koc.gender == "female" else "man" if koc.gender == "male" else "person"
        seed = (
            f"A {age}-year-old {ethnicity} {gender_word}, {confirmed_face_description}, "
            f"photorealistic, 4K detail, natural skin texture, consistent lighting"
        )
        return seed

    async def confirm_face_anchor(
        self,
        db: AsyncSession,
        koc_id: UUID,
        selected_filename: str,
        face_description: str,
    ) -> KOCProfile:
        """
        User chọn 1 face candidate.
        1. Validate file tồn tại tại data/kocs/{koc_id}/assets/faces/{selected_filename}
        2. Copy làm face_reference.png
        3. Build character_seed_prompt và lưu vào character_seed_prompt.txt
        4. Update koc.asset_paths["face_reference"]
        5. Update koc.asset_paths["character_seed_prompt"]
        6. Update koc.phase_status["phase_2a"] = "passed"
        7. Return updated KOC
        """
        face_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "faces"
        source = face_dir / selected_filename
        if not source.exists():
            raise FileNotFoundError(f"File không tồn tại: {source}")

        # Copy làm reference
        face_dir.mkdir(parents=True, exist_ok=True)
        ref_path = face_dir / "face_reference.png"
        shutil.copy2(source, ref_path)

        # Build seed prompt
        koc = await KOCService.get_koc_or_404(db, koc_id)
        seed_prompt = self.build_character_seed_prompt(koc, face_description)

        # Lưu file
        char_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "character_sheet"
        char_dir.mkdir(parents=True, exist_ok=True)
        seed_file = char_dir / "character_seed_prompt.txt"
        seed_file.write_text(seed_prompt, encoding="utf-8")

        # Update DB
        asset_paths = dict(koc.asset_paths or {})
        asset_paths["face_reference"] = str(ref_path)
        asset_paths["character_seed_prompt"] = str(seed_file)

        # ── Phase A: Extract Character DNA ──────────────────────────────────
        try:
            from app.koc_studio.services.character_dna_service import CharacterDNAService
            dna_service = CharacterDNAService()
            dna = await dna_service.extract_dna(ref_path, str(koc_id))
            dna_json_path = Path(dna.get("face_embedding_path", "")).parent / "character_dna.json"
            if dna_json_path.exists():
                asset_paths["character_dna"] = str(dna_json_path)
            if dna.get("face_embedding_path"):
                asset_paths["face_embedding"] = dna["face_embedding_path"]
            logger.info(f"[Phase 2A] Character DNA extracted for KOC {koc_id}")
        except Exception as dna_err:
            # DNA extraction failure không block việc confirm face
            logger.warning(f"[Phase 2A] DNA extraction failed (non-blocking): {dna_err}")
        # ─────────────────────────────────────────────────────────────────────

        koc.asset_paths = asset_paths
        flag_modified(koc, "asset_paths")

        phase_status = dict(koc.phase_status or {})
        phase_status["phase_2a"] = "passed"
        koc.phase_status = phase_status
        flag_modified(koc, "phase_status")

        await db.commit()
        await db.refresh(koc)
        return koc
