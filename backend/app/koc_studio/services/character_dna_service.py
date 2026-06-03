"""
Character DNA Service — Phase 2A Extension

Sau khi user confirm face reference, service này rút trích "DNA" của nhân vật:
  - Face embedding 512-dim (ArcFace via InsightFace)
  - Skin tone hex + classification
  - Hair fingerprint (color, length, style, texture) via Gemini Vision

DNA được lưu tại:
  {koc_id}/assets/character_sheet/character_dna.json
  {koc_id}/assets/character_sheet/face_embedding.npy
"""

import json
import logging
import urllib.request
from pathlib import Path
from typing import Optional

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    logger.warning("NumPy not available. Character DNA features will be disabled.")

try:
    from insightface.app import FaceAnalysis
    INSIGHTFACE_AVAILABLE = True
except ImportError:
    INSIGHTFACE_AVAILABLE = False
    logger.warning("InsightFace not available. Face embedding extraction will be disabled.")

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    logger.warning("OpenCV not available. Skin tone extraction will be disabled.")

import google.generativeai as genai
from google.generativeai.types import GenerationConfig

from app.core.config import settings

logger = logging.getLogger("character_dna_service")

DNA_VERSION = "2.0.0"


class CharacterDNAService:
    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self._insight_app = None

    # ──────────────────────────────────────────────
    # Internal: lazy-load InsightFace (GPU CUDA first)
    # ──────────────────────────────────────────────
    def _get_insight_app(self):
        if not INSIGHTFACE_AVAILABLE:
            raise RuntimeError("InsightFace not installed. Install with: pip install insightface")
        if not NUMPY_AVAILABLE:
            raise RuntimeError("NumPy not installed. Install with: pip install numpy")
            
        if self._insight_app is None:
            from insightface.app import FaceAnalysis
            self._insight_app = FaceAnalysis(
                name="buffalo_l",
                providers=["CUDAExecutionProvider", "CPUExecutionProvider"],
            )
            self._insight_app.prepare(ctx_id=0, det_size=(640, 640))
            logger.info("InsightFace (buffalo_l) loaded — GPU CUDA preferred.")
        return self._insight_app

    # ──────────────────────────────────────────────
    # Face Embedding (ArcFace 512-dim)
    # ──────────────────────────────────────────────
    def extract_face_embedding(self, image_path: Path) -> Optional["np.ndarray"]:
        """
        Trích xuất ArcFace 512-dim normalized embedding từ ảnh.
        Trả về ndarray hoặc None nếu không phát hiện khuôn mặt.
        """
        if not CV2_AVAILABLE:
            raise RuntimeError("OpenCV not installed. Install with: pip install opencv-python")
        
        import cv2

        app = self._get_insight_app()
        img = cv2.imread(str(image_path))
        if img is None:
            raise FileNotFoundError(f"Không đọc được ảnh: {image_path}")

        faces = app.get(img)
        if not faces:
            logger.warning(f"Không phát hiện khuôn mặt trong: {image_path.name}")
            return None

        best_face = max(faces, key=lambda f: f.det_score)
        logger.info(
            f"Face detected — det_score={best_face.det_score:.3f}, "
            f"embedding_dim={len(best_face.normed_embedding)}"
        )
        return best_face.normed_embedding  # shape (512,), normalized

    # ──────────────────────────────────────────────
    # Skin Tone Sampling
    # ──────────────────────────────────────────────
    def extract_skin_tone(self, image_path: Path) -> dict:
        """
        Lấy mẫu tone da từ vùng má (tránh trán/cằm bị makeup/bóng).
        Trả về dict: hex, r, g, b, description, method.
        """
        if not CV2_AVAILABLE:
            logger.warning("OpenCV not available. Returning default skin tone.")
            return {"hex": "#C8A882", "description": "warm beige", "method": "opencv_unavailable"}
        
        import cv2

        app = self._get_insight_app()
        img = cv2.imread(str(image_path))
        if img is None:
            return {"hex": "#C8A882", "description": "warm beige", "method": "default"}

        faces = app.get(img)
        if not faces:
            return {"hex": "#C8A882", "description": "warm beige", "method": "no_face_fallback"}

        best_face = max(faces, key=lambda f: f.det_score)
        x1, y1, x2, y2 = best_face.bbox.astype(int)
        face_h = y2 - y1
        face_w = x2 - x1

        # Vùng má trái (~5–25% width, 45–65% height của bbox)
        ck_x1 = max(0, x1 + int(face_w * 0.05))
        ck_y1 = max(0, y1 + int(face_h * 0.45))
        ck_x2 = min(img.shape[1], x1 + int(face_w * 0.28))
        ck_y2 = min(img.shape[0], y1 + int(face_h * 0.65))

        cheek_region = img[ck_y1:ck_y2, ck_x1:ck_x2]
        if cheek_region.size == 0:
            return {"hex": "#C8A882", "description": "warm beige", "method": "crop_fallback"}

        # BGR → RGB median
        median_bgr = np.median(cheek_region.reshape(-1, 3), axis=0).astype(int)
        r = int(median_bgr[2])
        g = int(median_bgr[1])
        b = int(median_bgr[0])
        hex_color = f"#{r:02X}{g:02X}{b:02X}"

        brightness = (r * 299 + g * 587 + b * 114) / 1000
        if brightness > 200:
            desc = "very light fair skin"
        elif brightness > 165:
            desc = "light warm skin"
        elif brightness > 135:
            desc = "medium warm skin"
        elif brightness > 100:
            desc = "medium tan skin"
        else:
            desc = "deep warm skin"

        return {"hex": hex_color, "r": r, "g": g, "b": b, "description": desc, "method": "sampled"}

    # ──────────────────────────────────────────────
    # Hair Fingerprint (Gemini Vision)
    # ──────────────────────────────────────────────
    async def extract_hair_fingerprint(self, image_path: Path) -> dict:
        """
        Dùng Gemini Vision để phân tích tóc chi tiết.
        Trả về dict với: color, length, style, texture, parting, highlights, prompt_descriptor.
        """
        import PIL.Image

        model = genai.GenerativeModel("gemini-2.0-flash")
        img = PIL.Image.open(image_path)

        prompt = (
            "Analyze ONLY the hair in this portrait image. "
            "Return a strict JSON object with these exact fields:\n"
            "{\n"
            '  "color": "exact hair color (e.g. jet black, dark brown, warm chestnut, golden blonde)",\n'
            '  "length": "one of: very short / short / ear-length / chin-length / shoulder-length / long / very long",\n'
            '  "style": "describe style: straight/wavy/curly and any details like layers, bangs, blunt cut",\n'
            '  "texture": "fine/medium/thick and glossy/matte/natural",\n'
            '  "parting": "center part / side part / pulled back / no visible parting",\n'
            '  "highlights": "none / subtle highlights / ombre / balayage / colored tips",\n'
            '  "prompt_descriptor": "a single concise phrase under 20 words to reproduce this exact hair in image prompts"\n'
            "}\n"
            "Return ONLY the JSON. No explanation. No markdown."
        )

        try:
            response = model.generate_content(
                contents=[prompt, img],
                generation_config=GenerationConfig(temperature=0.05, max_output_tokens=350),
            )
            text = response.text.strip()
            # Strip markdown code blocks if present
            if "```" in text:
                parts = text.split("```")
                text = parts[1] if len(parts) > 1 else parts[0]
                if text.startswith("json"):
                    text = text[4:]
            return json.loads(text.strip())
        except Exception as e:
            logger.warning(f"Hair fingerprint extraction failed: {e}")
            return {
                "color": "unknown",
                "length": "unknown",
                "style": "natural",
                "texture": "natural",
                "parting": "unknown",
                "highlights": "none",
                "prompt_descriptor": "natural hair exactly matching character reference",
            }

    # ──────────────────────────────────────────────
    # Full DNA Extraction (main entry point)
    # ──────────────────────────────────────────────
    async def extract_dna(self, face_reference_path: Path, koc_id: str) -> dict:
        """
        Rút trích toàn bộ DNA từ face_reference.png đã được confirm.
        Lưu:
          - character_sheet/character_dna.json
          - character_sheet/face_embedding.npy
        Trả về dict DNA đầy đủ.
        """
        char_sheet_dir = (
            Path(settings.STORAGE_BASE_PATH)
            / koc_id
            / "assets"
            / "character_sheet"
        )
        char_sheet_dir.mkdir(parents=True, exist_ok=True)

        dna: dict = {"koc_id": koc_id, "version": DNA_VERSION}

        # 1. Face embedding
        try:
            embedding = self.extract_face_embedding(face_reference_path)
            if embedding is not None:
                embedding_path = char_sheet_dir / "face_embedding.npy"
                np.save(str(embedding_path), embedding)
                dna["face_embedding_path"] = str(embedding_path)
                dna["face_embedding_dim"] = int(embedding.shape[0])
                dna["embedding_status"] = "extracted"
                logger.info(f"[DNA] Face embedding extracted — dim={embedding.shape[0]}")
            else:
                dna["embedding_status"] = "no_face_detected"
                logger.warning("[DNA] No face detected in face_reference, embedding skipped.")
        except Exception as e:
            dna["embedding_status"] = f"error: {e}"
            logger.error(f"[DNA] Embedding extraction error: {e}")

        # 2. Skin tone
        try:
            skin = self.extract_skin_tone(face_reference_path)
            dna["skin_tone"] = skin
            logger.info(f"[DNA] Skin tone: {skin['hex']} ({skin['description']})")
        except Exception as e:
            dna["skin_tone"] = {"hex": "#C8A882", "description": "warm beige", "method": "error_fallback"}
            logger.warning(f"[DNA] Skin tone extraction failed: {e}")

        # 3. Hair fingerprint
        try:
            hair = await self.extract_hair_fingerprint(face_reference_path)
            dna["hair"] = hair
            logger.info(f"[DNA] Hair: {hair.get('color')} {hair.get('length')} {hair.get('style')}")
        except Exception as e:
            dna["hair"] = {"prompt_descriptor": "natural hair matching reference exactly"}
            logger.warning(f"[DNA] Hair fingerprint failed: {e}")

        # 4. Reference path
        dna["face_reference_path"] = str(face_reference_path)

        # 5. Save JSON
        dna_path = char_sheet_dir / "character_dna.json"
        dna_path.write_text(json.dumps(dna, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info(f"[DNA] Saved → {dna_path}")

        return dna

    # ──────────────────────────────────────────────
    # Helpers
    # ──────────────────────────────────────────────
    @staticmethod
    def load_dna(koc_id: str) -> Optional[dict]:
        """Load DNA JSON cho koc_id. Trả về None nếu chưa có."""
        dna_path = (
            Path(settings.STORAGE_BASE_PATH)
            / koc_id
            / "assets"
            / "character_sheet"
            / "character_dna.json"
        )
        if not dna_path.exists():
            return None
        try:
            return json.loads(dna_path.read_text(encoding="utf-8"))
        except Exception:
            return None

    @staticmethod
    def load_face_embedding(koc_id: str) -> Optional["np.ndarray"]:
        """Load ArcFace embedding ndarray cho koc_id. Trả về None nếu chưa có."""
        if not NUMPY_AVAILABLE:
            logger.warning("NumPy not available. Cannot load face embedding.")
            return None
            
        dna = CharacterDNAService.load_dna(koc_id)
        if not dna:
            return None
        emb_path_str = dna.get("face_embedding_path", "")
        if not emb_path_str:
            return None
        emb_path = Path(emb_path_str)
        if not emb_path.exists():
            return None
        
        import numpy as np
        return np.load(str(emb_path))

    def build_hair_prompt_suffix(self, koc_id: str) -> str:
        """
        Trả về chuỗi inject vào prompt để lock tóc.
        Ví dụ: "Hair: jet black, shoulder-length, straight with subtle layers, glossy texture — DO NOT CHANGE."
        """
        dna = self.load_dna(koc_id)
        if not dna:
            return ""
        hair = dna.get("hair", {})
        desc = hair.get("prompt_descriptor", "")
        if not desc:
            parts = [
                hair.get("color", ""),
                hair.get("length", ""),
                hair.get("style", ""),
                hair.get("texture", ""),
            ]
            desc = ", ".join(p for p in parts if p)
        return f"Hair: {desc} — maintain exactly, DO NOT change." if desc else ""
