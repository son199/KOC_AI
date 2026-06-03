import logging
from uuid import UUID
from pathlib import Path
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import settings
from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.models.schemas import VisualIdentityPack
from app.koc_studio.services.koc_service import KOCService
from app.koc_studio.services.visual_consistency_service import VisualConsistencyService, build_negative_prompt

logger = logging.getLogger("character_sheet_service")

class CharacterSheetService:
    async def build_visual_identity_pack(self, db: AsyncSession, koc_id: UUID) -> VisualIdentityPack:
        """
        Tổng hợp tất cả assets Phase 2A đến 2D.
        Validate từng file tồn tại.
        Chạy consistency check toàn bộ.
        Lưu visual_identity_pack.json vào character_sheet/.
        Update koc.asset_paths["visual_identity_pack"].
        Update phase_status["phase_2e"] = "passed" nếu consistency >= 0.80.
        Update phase_status["phase_2"] = "passed" nếu TẤT CẢ phase_2a tới phase_2e passed.
        Return VisualIdentityPack.
        """
        koc = await KOCService.get_koc_or_404(db, koc_id)

        # Validate sub-phases
        required_sub_phases = ["phase_2a", "phase_2b", "phase_2c", "phase_2d"]
        for sp in required_sub_phases:
            if (koc.phase_status or {}).get(sp) != "passed":
                raise ValueError(f"{sp} chưa passed. Không thể build Visual Identity Pack.")

        # Đọc character seed prompt
        asset_paths = koc.asset_paths or {}
        seed_path_str = asset_paths.get("character_seed_prompt", "")
        if not seed_path_str:
            raise FileNotFoundError("character_seed_prompt path not defined in KOCProfile.")
        seed_path = Path(seed_path_str)
        if not seed_path.exists():
            raise FileNotFoundError(f"character_seed_prompt.txt không tồn tại: {seed_path}")
        seed_prompt = seed_path.read_text(encoding="utf-8")

        # Build negative prompt
        neg_prompt = build_negative_prompt(koc)
        neg_path = seed_path.parent / "negative_prompt.txt"
        neg_path.write_text(neg_prompt, encoding="utf-8")

        # Collect tất cả asset paths
        body_refs = {
            "full_body": asset_paths.get("body_full_front", ""),
            "waist_up": asset_paths.get("body_waist_up", ""),
            "close_up": asset_paths.get("body_close_up", ""),
        }
        angle_pack = {
            "front": asset_paths.get("angle_front", ""),
            "3q_left": asset_paths.get("angle_3q_left", ""),
            "3q_right": asset_paths.get("angle_3q_right", ""),
            "side_left": asset_paths.get("angle_side_left", ""),
            "holding_product": asset_paths.get("pose_holding_product", ""),
            "presenting": asset_paths.get("pose_presenting", ""),
        }
        expression_sheet = {
            "neutral": asset_paths.get("expr_neutral", ""),
            "smile": asset_paths.get("expr_smile", ""),
            "speaking": asset_paths.get("expr_speaking", ""),
            "sincere": asset_paths.get("expr_sincere", ""),
        }

        # Validate files exist
        all_assets = (
            list(body_refs.values()) + list(angle_pack.values()) + list(expression_sheet.values())
        )
        for path_str in all_assets:
            if not path_str or not Path(path_str).exists():
                raise FileNotFoundError(f"Visual asset file is missing: {path_str}")

        # Consistency check toàn bộ ảnh trừ face_reference
        ref_path = Path(asset_paths.get("face_reference", ""))
        if not ref_path.exists():
            raise FileNotFoundError(f"face_reference.png does not exist at {ref_path}")

        all_asset_paths = [Path(p) for p in all_assets if p]
        consistency_service = VisualConsistencyService()
        consistency_results = await consistency_service.check_consistency_batch(ref_path, all_asset_paths)
        pack_status_data = consistency_service.get_overall_pack_status(consistency_results)

        pack = VisualIdentityPack(
            koc_id=koc_id,
            face_reference=str(ref_path),
            character_seed_prompt=seed_prompt,
            negative_prompt=neg_prompt,
            body_references=body_refs,
            angle_pack=angle_pack,
            expression_sheet=expression_sheet,
            consistency_report={"results": consistency_results, "summary": pack_status_data},
            overall_consistency_score=pack_status_data["avg_score"],
            pack_status="passed" if pack_status_data["passed"] else "failed",
            created_at=datetime.utcnow(),
        )

        # Lưu JSON
        pack_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "character_sheet"
        pack_dir.mkdir(parents=True, exist_ok=True)
        pack_file = pack_dir / "visual_identity_pack.json"
        pack_file.write_text(pack.model_dump_json(indent=2), encoding="utf-8")

        # Update DB
        asset_paths["visual_identity_pack"] = str(pack_file)
        asset_paths["negative_prompt"] = str(neg_path)
        koc.asset_paths = asset_paths
        
        phase_status = dict(koc.phase_status or {})
        phase_status["phase_2e"] = "passed" if pack_status_data["passed"] else "failed"
        
        # Check if all sub-phases passed
        sub_phases = ["phase_2a", "phase_2b", "phase_2c", "phase_2d", "phase_2e"]
        if all(phase_status.get(sp) == "passed" for sp in sub_phases):
            phase_status["phase_2"] = "passed"
            
        koc.phase_status = phase_status
        flag_modified(koc, "asset_paths")
        flag_modified(koc, "phase_status")
        
        await db.commit()
        await db.refresh(koc)

        return pack
