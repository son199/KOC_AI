"""
Face Consistency Processor — Phase B (Face-Lock Pipeline)

Pipeline xử lý SAU khi ImageFX sinh ảnh xong:
  1. validate_face(): ArcFace cosine similarity vs DNA embedding
  2. Nếu similarity < threshold → apply_face_lock() (InsightFace inswapper_128)
  3. restore_face(): GFPGAN blend cho tự nhiên sau swap
  4. Tính lại similarity sau lock

Ngưỡng similarity (ArcFace normalized cosine, range 0..1):
  >= 0.70 → PASS  (same person, confirmed)
   < 0.70 → apply face lock

Lưu ý: ArcFace cosine raw range là [-1, 1]. Ta normalize: (raw + 1) / 2.
  - Same person thường raw > 0.28  →  normalized > 0.64
  - Strict same person raw > 0.40  →  normalized > 0.70  ← dùng làm threshold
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

try:
    from insightface.app import FaceAnalysis
    INSIGHTFACE_AVAILABLE = True
except ImportError:
    INSIGHTFACE_AVAILABLE = False

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

try:
    from gfpgan import GFPGANer
    GFPGAN_AVAILABLE = True
except ImportError:
    GFPGAN_AVAILABLE = False

try:
    import onnxruntime
    ONNX_AVAILABLE = True
except ImportError:
    ONNX_AVAILABLE = False

logger = logging.getLogger("face_consistency_processor")

# Ngưỡng để coi là "cùng người" (ArcFace normalized cosine)
FACE_SIMILARITY_THRESHOLD = 0.70

# Model GFPGAN v1.4 — download URL
GFPGAN_MODEL_URL = (
    "https://github.com/TencentARC/GFPGAN/releases/download/v1.3.4/GFPGANv1.4.pth"
)


class FaceConsistencyProcessor:
    """
    Singleton-style processor — lazy-load tất cả heavy models.
    Dùng chung 1 instance toàn Celery worker để tránh re-load model.
    """

    def __init__(self):
        self._insight_app = None
        self._swapper = None
        self._restorer = None  # None = chưa load, "unavailable" = load thất bại

    # ──────────────────────────────────────────────
    # Model Loaders (lazy, GPU preferred)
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
            logger.info("[FaceLock] InsightFace buffalo_l loaded.")
        return self._insight_app

    def _get_swapper(self):
        """
        Load inswapper_128.onnx.
        InsightFace tự download về ~/.insightface/models/ khi chạy lần đầu.
        """
        if not INSIGHTFACE_AVAILABLE:
            logger.warning("InsightFace not available. Face swapper unavailable.")
            return "unavailable"
        if not ONNX_AVAILABLE:
            logger.warning("ONNXRuntime not available. Face swapper unavailable.")
            return "unavailable"
            
        if self._swapper is None:
            try:
                import insightface

                self._swapper = insightface.model_zoo.get_model(
                    "inswapper_128.onnx",
                    download=True,
                    download_zip=True,
                )
                logger.info("[FaceLock] inswapper_128 loaded.")
            except Exception as e:
                logger.error(f"[FaceLock] inswapper_128 load failed: {e}")
                self._swapper = "unavailable"
        return self._swapper

    def _get_restorer(self):
        """
        Load GFPGAN v1.4 face restorer.
        Tự download weights nếu chưa có tại backend/weights/GFPGANv1.4.pth.
        """
        if not GFPGAN_AVAILABLE:
            logger.warning("GFPGAN not available. Face restoration unavailable.")
            return "unavailable"
            
        if self._restorer is None:
            try:
                from gfpgan import GFPGANer
                import torch

                # Tìm thư mục weights relative đến repo backend/
                backend_root = Path(__file__).parent.parent.parent.parent
                weights_dir = backend_root / "weights"
                weights_dir.mkdir(parents=True, exist_ok=True)
                weights_path = weights_dir / "GFPGANv1.4.pth"

                if not weights_path.exists():
                    logger.info(f"[FaceLock] Downloading GFPGAN weights → {weights_path}")
                    urllib.request.urlretrieve(GFPGAN_MODEL_URL, str(weights_path))
                    logger.info("[FaceLock] GFPGAN weights downloaded.")

                device = "cuda" if torch.cuda.is_available() else "cpu"
                self._restorer = GFPGANer(
                    model_path=str(weights_path),
                    upscale=1,
                    arch="clean",
                    channel_multiplier=2,
                    device=device,
                )
                logger.info(f"[FaceLock] GFPGAN loaded on {device}.")
            except Exception as e:
                logger.warning(f"[FaceLock] GFPGAN unavailable: {e}. Restoration step will be skipped.")
                self._restorer = "unavailable"
        return self._restorer

    # ──────────────────────────────────────────────
    # Core Methods
    # ──────────────────────────────────────────────
    def load_reference_embedding(self, koc_id: str) -> Optional[np.ndarray]:
        """
        Load ArcFace embedding từ character_dna.json.
        Trả về ndarray(512,) hoặc None.
        """
        from app.core.config import settings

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
            dna = json.loads(dna_path.read_text(encoding="utf-8"))
            emb_path_str = dna.get("face_embedding_path", "")
            if not emb_path_str:
                return None
            emb_path = Path(emb_path_str)
            if not emb_path.exists():
                return None
            return np.load(str(emb_path))
        except Exception as e:
            logger.error(f"[FaceLock] Load embedding failed: {e}")
            return None

    def compute_face_similarity(
        self, image_path: Path, reference_embedding: "np.ndarray"
    ) -> float:
        """
        So sánh khuôn mặt trong ảnh vs embedding tham chiếu.
        Trả về normalized cosine similarity [0..1].
        Trả về -1.0 nếu không phát hiện khuôn mặt.
        """
        if not CV2_AVAILABLE:
            logger.warning("OpenCV not available. Cannot compute face similarity.")
            return -1.0
        if not NUMPY_AVAILABLE:
            logger.warning("NumPy not available. Cannot compute face similarity.")
            return -1.0
        
        import cv2
        import numpy as np

        app = self._get_insight_app()
        img = cv2.imread(str(image_path))
        if img is None:
            return -1.0

        faces = app.get(img)
        if not faces:
            return -1.0

        best_face = max(faces, key=lambda f: f.det_score)
        # ArcFace normalized embedding → cosine similarity = dot product
        raw_sim = float(np.dot(best_face.normed_embedding, reference_embedding))
        # Normalize [-1, 1] → [0, 1]
        return (raw_sim + 1.0) / 2.0

    def apply_face_lock(
        self,
        target_image_path: Path,
        face_reference_path: Path,
        output_path: Optional[Path] = None,
    ) -> Path:
        """
        Swap khuôn mặt từ face_reference_path vào target_image_path.
        Body / background của target được giữ nguyên.
        Ghi đè target_image_path (hoặc output_path nếu chỉ định).
        """
        if not CV2_AVAILABLE:
            logger.warning("OpenCV not available. Cannot apply face lock.")
            return target_image_path
            
        import cv2

        swapper = self._get_swapper()
        if swapper == "unavailable":
            logger.warning("[FaceLock] inswapper unavailable, skipping swap.")
            return target_image_path

        app = self._get_insight_app()

        # Load reference face
        ref_img = cv2.imread(str(face_reference_path))
        if ref_img is None:
            raise FileNotFoundError(f"Cannot read face reference: {face_reference_path}")
        ref_faces = app.get(ref_img)
        if not ref_faces:
            raise ValueError(f"No face in reference image: {face_reference_path.name}")
        ref_face = max(ref_faces, key=lambda f: f.det_score)

        # Load target image
        target_img = cv2.imread(str(target_image_path))
        if target_img is None:
            raise FileNotFoundError(f"Cannot read target image: {target_image_path}")
        target_faces = app.get(target_img)
        if not target_faces:
            logger.warning(f"[FaceLock] No face in target {target_image_path.name}, skip swap.")
            return target_image_path
        target_face = max(target_faces, key=lambda f: f.det_score)

        # Perform swap
        result_img = swapper.get(target_img, target_face, ref_face, paste_back=True)

        out_path = output_path or target_image_path
        cv2.imwrite(str(out_path), result_img)
        logger.info(f"[FaceLock] Swap applied → {out_path.name}")
        return out_path

    def restore_face(self, image_path: Path, blend_weight: float = 0.5) -> Path:
        """
        Dùng GFPGAN để restore/blend khuôn mặt sau face-swap.
        blend_weight: 0.0 = fully restored (GFPGAN), 1.0 = fully original.
        Ghi đè image_path.
        """
        if not CV2_AVAILABLE:
            logger.warning("OpenCV not available. Cannot restore face.")
            return image_path
            
        restorer = self._get_restorer()
        if restorer == "unavailable":
            return image_path

        import cv2

        img = cv2.imread(str(image_path))
        if img is None:
            return image_path

        try:
            _, _, restored = restorer.enhance(
                img,
                has_aligned=False,
                only_center_face=True,
                paste_back=True,
                weight=blend_weight,
            )
            if restored is not None:
                cv2.imwrite(str(image_path), restored)
                logger.info(f"[FaceLock] GFPGAN restored: {image_path.name}")
        except Exception as e:
            logger.warning(f"[FaceLock] GFPGAN restore failed for {image_path.name}: {e}")

        return image_path

    # ──────────────────────────────────────────────
    # Main Pipeline
    # ──────────────────────────────────────────────
    def process(
        self,
        image_path: Path,
        koc_id: str,
        face_reference_path: Path,
        threshold: float = FACE_SIMILARITY_THRESHOLD,
    ) -> dict:
        """
        Full face-lock pipeline cho 1 ảnh.

        Flow:
          1. Load DNA embedding
          2. Tính similarity_before
          3. Nếu >= threshold → PASS (không làm gì)
          4. Nếu < threshold → apply_face_lock + restore_face → tính similarity_after
          5. Trả về result dict

        Result dict keys:
          image, koc_id, similarity_before, similarity_after,
          face_lock_applied, status, reason(optional)
        """
        reference_embedding = self.load_reference_embedding(koc_id)

        if reference_embedding is None:
            logger.warning(f"[FaceLock] No DNA embedding for KOC {koc_id}, skip.")
            return {
                "image": str(image_path),
                "koc_id": koc_id,
                "similarity_before": -1.0,
                "similarity_after": -1.0,
                "face_lock_applied": False,
                "status": "skipped",
                "reason": "no_dna_embedding",
            }

        sim_before = self.compute_face_similarity(image_path, reference_embedding)

        result = {
            "image": str(image_path),
            "koc_id": koc_id,
            "similarity_before": round(sim_before, 4),
            "similarity_after": round(sim_before, 4),
            "face_lock_applied": False,
            "status": "pass",
        }

        if sim_before < 0:
            result["status"] = "no_face"
            result["reason"] = "no face detected in generated image"
            return result

        if sim_before >= threshold:
            logger.info(
                f"[FaceLock] {image_path.name}: similarity={sim_before:.3f} ≥ {threshold} → PASS"
            )
            return result

        # Similarity thấp → lock face
        logger.info(
            f"[FaceLock] {image_path.name}: similarity={sim_before:.3f} < {threshold} → APPLYING FACE LOCK"
        )
        try:
            self.apply_face_lock(image_path, face_reference_path)
            self.restore_face(image_path, blend_weight=0.5)
            sim_after = self.compute_face_similarity(image_path, reference_embedding)
            result["face_lock_applied"] = True
            result["similarity_after"] = round(sim_after, 4)
            result["status"] = "locked" if sim_after >= threshold else "lock_partial"
            logger.info(
                f"[FaceLock] {image_path.name}: sim {sim_before:.3f} → {sim_after:.3f} [{result['status']}]"
            )
        except Exception as e:
            logger.error(f"[FaceLock] Face lock failed for {image_path.name}: {e}")
            result["status"] = "lock_failed"
            result["reason"] = str(e)

        return result

    def process_batch(
        self,
        image_paths: list[Path],
        koc_id: str,
        face_reference_path: Path,
        threshold: float = FACE_SIMILARITY_THRESHOLD,
    ) -> list[dict]:
        """Process nhiều ảnh trong 1 lần — dùng cho batch sau khi worker hoàn thành."""
        results = []
        for img_path in image_paths:
            if not img_path.exists():
                results.append({
                    "image": str(img_path),
                    "koc_id": koc_id,
                    "status": "error",
                    "reason": "file_not_found",
                    "similarity_before": -1.0,
                    "similarity_after": -1.0,
                    "face_lock_applied": False,
                })
                continue
            try:
                r = self.process(img_path, koc_id, face_reference_path, threshold)
                results.append(r)
            except Exception as e:
                logger.error(f"[FaceLock] Batch error {img_path.name}: {e}")
                results.append({
                    "image": str(img_path),
                    "koc_id": koc_id,
                    "status": "error",
                    "reason": str(e),
                    "similarity_before": -1.0,
                    "similarity_after": -1.0,
                    "face_lock_applied": False,
                })
        return results


# ── Module-level singleton (dùng chung trong Celery worker process) ──────────
_processor_instance: Optional[FaceConsistencyProcessor] = None


def get_face_lock_processor() -> FaceConsistencyProcessor:
    """
    Trả về singleton FaceConsistencyProcessor.
    Lazy-initialize khi gọi lần đầu — an toàn với Celery fork.
    """
    global _processor_instance
    if _processor_instance is None:
        _processor_instance = FaceConsistencyProcessor()
    return _processor_instance
