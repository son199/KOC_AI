import logging
import math
from pathlib import Path
from PIL import Image

from app.koc_studio.models.koc_profile import KOCProfile

logger = logging.getLogger("visual_consistency_service")

# ArcFace normalized cosine thresholds (range 0..1 after normalization)
FACE_PASS_THRESHOLD = 0.70      # cùng người — confirmed
FACE_WARNING_THRESHOLD = 0.60   # có thể cùng người — cần kiểm tra

BASE_NEGATIVE = (
    "deformed, disfigured, distorted face, extra limbs, cloned face, "
    "disfigured, gross proportions, malformed limbs, missing arms, missing legs, "
    "extra arms, extra legs, fused fingers, too many fingers, long neck, "
    "username, watermark, signature, blurry, bad anatomy, bad proportions, "
    "mutation, mutated, ugly, disgusting, low quality, jpeg artifacts, "
    "text, logo, brand name visible, worst quality, low res"
)

GENDER_SPECIFIC = {
    "female": "beard, masculine features, male anatomy",
    "male": "feminine features, female anatomy",
    "non_binary": "",
}

AGE_SPECIFIC = {
    "age_18_24": "old, aged, wrinkles, gray hair, mature",
    "age_25_34": "very young, teenage, old, heavily aged",
    "age_35_44": "very young, teenage, very old, extremely aged",
    "age_45_plus": "teenage, very young",
}

def build_negative_prompt(koc: KOCProfile) -> str:
    """
    Build gender- and age-specific negative prompts to maintain image quality.
    """
    gender = koc.gender if isinstance(koc.gender, str) else getattr(koc.gender, "value", "female")
    age_range = koc.age_range if isinstance(koc.age_range, str) else getattr(koc.age_range, "name", "age_25_34")

    gender_neg = GENDER_SPECIFIC.get(gender, "")
    age_neg = AGE_SPECIFIC.get(age_range, "")
    
    parts = [BASE_NEGATIVE]
    if gender_neg:
        parts.append(gender_neg)
    if age_neg:
        parts.append(age_neg)
        
    return ", ".join(parts)

class VisualConsistencyService:
    def __init__(self):
        # Load InsightFace ArcFace model — GPU CUDA preferred (RTX 3060)
        self._insight_app = None
        try:
            self._get_insight_app()
            self.use_arcface = True
            logger.info("InsightFace ArcFace loaded — face-specific similarity enabled.")
        except Exception as e:
            logger.warning(f"InsightFace not available: {e}. Using pixel hash fallback.")
            self.use_arcface = False

    def _get_insight_app(self):
        if self._insight_app is None:
            import insightface
            self._insight_app = insightface.app.FaceAnalysis(
                name="buffalo_l",
                providers=["CUDAExecutionProvider", "CPUExecutionProvider"],
            )
            self._insight_app.prepare(ctx_id=0, det_size=(640, 640))
        return self._insight_app

    def compute_image_embedding(self, image_path: Path) -> list[float]:
        """
        ArcFace face embedding (512-dim) nếu có InsightFace.
        Fallback: pixel hash nếu InsightFace không có hoặc không phát hiện khuôn mặt.
        """
        if not image_path.exists():
            raise FileNotFoundError(f"Image path does not exist: {image_path}")

        if self.use_arcface:
            try:
                import cv2
                import numpy as np
                app = self._get_insight_app()
                img = cv2.imread(str(image_path))
                if img is not None:
                    faces = app.get(img)
                    if faces:
                        best_face = max(faces, key=lambda f: f.det_score)
                        return best_face.normed_embedding.tolist()
                    logger.debug(f"No face detected in {image_path.name}, using pixel hash fallback.")
            except Exception as e:
                logger.warning(f"ArcFace embedding failed for {image_path.name}: {e}")

        # Fallback: pixel hash
        img = Image.open(image_path).convert("RGB")
        small = img.resize((64, 64))
        pixels = list(small.getdata())
        flat = [v for rgb in pixels for v in rgb]
        total = sum(flat)
        return [v / max(total, 1) for v in flat]

    def compute_similarity(self, embedding1: list[float], embedding2: list[float]) -> float:
        """
        Cosine similarity giữa 2 embeddings.
        Với ArcFace normalized embeddings: dot product trực tiếp → [-1, 1] → normalize [0, 1].
        Với pixel hash: cosine similarity bình thường.
        """
        import numpy as np
        e1 = np.array(embedding1)
        e2 = np.array(embedding2)

        # Nếu cả 2 là ArcFace (512-dim, normalized) → dot product
        if len(e1) == 512 and len(e2) == 512:
            raw = float(np.dot(e1, e2))
            return (raw + 1.0) / 2.0  # normalize [-1,1] → [0,1]

        # Pixel hash: cosine similarity
        mag1 = math.sqrt(float(np.dot(e1, e1)))
        mag2 = math.sqrt(float(np.dot(e2, e2)))
        if mag1 == 0 or mag2 == 0:
            return 0.0
        sim = float(np.dot(e1, e2)) / (mag1 * mag2)
        return max(0.0, min(1.0, sim))

    async def check_consistency_batch(
        self,
        reference_path: Path,
        candidate_paths: list[Path],
    ) -> list[dict]:
        """
        So sánh từng candidate với face reference bằng ArcFace (hoặc pixel hash fallback).
        Ngưỡng cập nhật theo ArcFace:
          >= 0.70 → pass (same person confirmed)
          >= 0.60 → warning
           < 0.60 → fail
        """
        if not reference_path.exists():
            raise FileNotFoundError(f"Reference face anchor does not exist: {reference_path}")

        ref_embedding = self.compute_image_embedding(reference_path)
        is_arcface = len(ref_embedding) == 512

        results = []
        for path in candidate_paths:
            if not path.exists():
                continue

            cand_embedding = self.compute_image_embedding(path)
            score = self.compute_similarity(ref_embedding, cand_embedding)

            # Ngưỡng ArcFace-specific
            if is_arcface:
                if score >= FACE_PASS_THRESHOLD:
                    status, message = "pass", "Khuôn mặt đồng nhất — ArcFace verified"
                elif score >= FACE_WARNING_THRESHOLD:
                    status, message = "warning", f"ArcFace score thấp ({score:.3f}) — có thể drift"
                else:
                    status, message = "fail", f"Khuôn mặt không khớp ({score:.3f}) — cần face-lock"
            else:
                # Legacy pixel hash thresholds
                if score >= 0.85:
                    status, message = "pass", "Consistent với face reference (pixel hash)"
                elif score >= 0.75:
                    status, message = "warning", f"Score thấp ({score:.2f}) — xem xét regenerate"
                else:
                    status, message = "fail", f"Không consistent ({score:.2f}) — cần regenerate"

            results.append({
                "filename": path.name,
                "score": round(score, 4),
                "status": status,
                "message": message,
                "method": "arcface" if is_arcface else "pixel_hash",
            })
        return results

    def get_overall_pack_status(self, consistency_results: list[dict]) -> dict:
        """
        Aggregates batch results.
        Pack passes nếu:
        - Không có file nào "fail"
        - Ít nhất 80% files "pass"
        """
        scores = [r["score"] for r in consistency_results]
        failed = [r["filename"] for r in consistency_results if r["status"] == "fail"]
        passed_count = sum(1 for r in consistency_results if r["status"] == "pass")
        total = len(consistency_results)
        
        pack_passed = len(failed) == 0 and (passed_count / total >= 0.8 if total > 0 else False)
        
        return {
            "passed": pack_passed,
            "min_score": round(min(scores), 4) if scores else 0.0,
            "avg_score": round(sum(scores) / len(scores), 4) if scores else 0.0,
            "failed_files": failed,
            "warning_files": [r["filename"] for r in consistency_results if r["status"] == "warning"],
        }
