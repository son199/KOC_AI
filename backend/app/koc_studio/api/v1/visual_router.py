import os
import shutil
import logging
from uuid import UUID
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Literal
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified
import google.generativeai as genai
from google.generativeai.types import GenerationConfig

from app.database import get_db
from app.celery_app import celery_app
from app.core.config import settings
from app.koc_studio.services.koc_service import KOCService
from app.koc_studio.services.face_anchor_service import FaceAnchorService
from app.koc_studio.services.body_reference_service import BodyReferenceService
from app.koc_studio.services.visual_consistency_service import VisualConsistencyService
from app.koc_studio.services.character_sheet_service import CharacterSheetService
from app.koc_studio.services.character_dna_service import CharacterDNAService
from app.koc_studio.workers.google_labs_worker import (
    generate_face_candidates,
    generate_body_references,
    generate_angle_pack,
    generate_expression_sheet,
)
from app.koc_studio.models.schemas import (
    FaceConsistencyResult,
    VisualIdentityPack,
    GenerateFaceAnchorRequest,
    ConfirmFaceAnchorRequest,
    GenerateBodyReferenceRequest,
    GenerateAnglePackRequest,
    GenerateExpressionSheetRequest,
    ConsistencyCheckRequest,
    BuildVisualPackRequest,
    Phase2StatusResponse,
    GenerateVisualResponse,
    TaskStatusResponse,
    KOCProfileResponse,
    CharacterDNASummary,
)

logger = logging.getLogger("visual_router")
router = APIRouter(prefix="/visual", tags=["Visual Identity"])
genai.configure(api_key=settings.GEMINI_API_KEY)

face_anchor_service = FaceAnchorService()
body_reference_service = BodyReferenceService()
consistency_service = VisualConsistencyService()
character_sheet_service = CharacterSheetService()

# --- SUB-PHASE 2A — Face Anchor ---

@router.post(
    "/{koc_id}/face/generate",
    response_model=GenerateVisualResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate candidate face reference images"
)
async def generate_face_candidates_endpoint(
    koc_id: UUID,
    body: GenerateFaceAnchorRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)
        if (koc.phase_status or {}).get("phase_1") != "passed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phase 1 (KOC Core Identity) must be passed before starting Phase 2."
            )

        session_file = Path(settings.GOOGLE_SESSION_FILE)
        if not settings.GOOGLE_FLOW_CDP_URL and not session_file.exists():
            raise HTTPException(
                status_code=status.HTTP_412_PRECONDITION_FAILED,
                detail="Google Labs session is missing. Re-authenticate via scripts/auth_generator_google.py"
            )

        prompts = await face_anchor_service.generate_face_prompts(koc, count=body.count)
        task = generate_face_candidates.delay(str(koc.id), prompts)

        koc.phase_status = dict(koc.phase_status or {})
        koc.phase_status["phase_2a"] = "in_progress"
        flag_modified(koc, "phase_status")
        await db.commit()

        return GenerateVisualResponse(
            task_id=task.id,
            koc_id=koc.id,
            message="Face candidates generation task queued successfully.",
            estimated_time_seconds=body.count * 60
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error in face generate")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while launching generation task: {str(e)}"
        )

@router.get(
    "/{koc_id}/face/candidates",
    summary="List all generated face candidates"
)
async def list_face_candidates(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        await KOCService.get_koc_or_404(db, koc_id)
        faces_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "faces"
        if not faces_dir.exists():
            return []

        files = []
        for file in faces_dir.glob("*.png"):
            if file.name == "face_reference.png":
                continue
            stat = file.stat()
            files.append({
                "filename": file.name,
                "url": f"/api/v1/visual/{koc_id}/assets/faces/{file.name}",
                "size_bytes": stat.st_size,
                "created_at": stat.st_mtime
            })
        files.sort(key=lambda x: x["created_at"], reverse=True)
        return files
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error listing candidates")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to index face candidates: {str(e)}"
        )

@router.post(
    "/{koc_id}/face/confirm",
    response_model=KOCProfileResponse,
    summary="Confirm face reference selection"
)
async def confirm_face_candidate(
    koc_id: UUID,
    body: ConfirmFaceAnchorRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await face_anchor_service.confirm_face_anchor(
            db, koc_id, body.selected_filename, body.face_description
        )
        return koc
    except FileNotFoundError as fnf:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(fnf))
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error confirming face anchor")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to confirm face anchor: {str(e)}"
        )


# --- CHARACTER DNA ---

@router.get(
    "/{koc_id}/character-dna",
    response_model=CharacterDNASummary,
    summary="Get Character DNA summary for a KOC",
)
async def get_character_dna(
    koc_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    koc = await KOCService.get_koc_or_404(db, koc_id)
    asset_paths = koc.asset_paths or {}

    dna_path_str = asset_paths.get("character_dna", "")
    embedding_path_str = asset_paths.get("face_embedding", "")

    dna: dict = {}
    if dna_path_str and Path(dna_path_str).exists():
        import json
        try:
            dna = json.loads(Path(dna_path_str).read_text(encoding="utf-8"))
        except Exception:
            pass

    embedding_status = "not_extracted"
    embedding_dim: int | None = None
    if embedding_path_str and Path(embedding_path_str).exists():
        try:
            import numpy as np
            arr = np.load(embedding_path_str)
            embedding_status = "ready"
            embedding_dim = int(arr.shape[0])
        except Exception:
            embedding_status = "corrupted"

    face_ref_path_str = asset_paths.get("face_reference", "")
    dna_ready = embedding_status == "ready" and bool(dna)

    return CharacterDNASummary(
        koc_id=str(koc_id),
        version=dna.get("version", ""),
        embedding_status=embedding_status,
        face_embedding_dim=embedding_dim,
        skin_tone=dna.get("skin_tone"),
        hair=dna.get("hair"),
        face_reference_path=face_ref_path_str,
        dna_ready=dna_ready,
    )


# --- SUB-PHASE 2B — Body Reference ---

@router.post(
    "/{koc_id}/body/generate",
    response_model=GenerateVisualResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate body reference images"
)
async def generate_body_references_endpoint(
    koc_id: UUID,
    body: GenerateBodyReferenceRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)
        if (koc.phase_status or {}).get("phase_2a") != "passed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phase 2A (Face Anchor) must be passed before starting Phase 2B."
            )

        prompts_all = await body_reference_service.generate_body_prompts(koc)
        
        # Filter prompts if only regenerating some
        if body.regenerate_shots:
            prompts = [p for p in prompts_all if p["shot_type"] in body.regenerate_shots]
        else:
            prompts = prompts_all

        task = generate_body_references.delay(str(koc.id), prompts)

        koc.phase_status = dict(koc.phase_status or {})
        koc.phase_status["phase_2b"] = "in_progress"
        flag_modified(koc, "phase_status")
        await db.commit()

        return GenerateVisualResponse(
            task_id=task.id,
            koc_id=koc.id,
            message="Body references generation task queued successfully.",
            estimated_time_seconds=len(prompts) * 60
        )
    except HTTPException:
        raise
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))
    except Exception as e:
        logger.exception("Error generating body references")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while launching generation task: {str(e)}"
        )

@router.get(
    "/{koc_id}/body/assets",
    summary="List body references assets"
)
async def list_body_assets(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        await KOCService.get_koc_or_404(db, koc_id)
        body_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "body"
        if not body_dir.exists():
            return []

        files = []
        for file in body_dir.glob("*.png"):
            stat = file.stat()
            files.append({
                "filename": file.name,
                "url": f"/api/v1/visual/{koc_id}/assets/body/{file.name}",
                "size_bytes": stat.st_size,
                "created_at": stat.st_mtime
            })
        files.sort(key=lambda x: x["created_at"], reverse=True)
        return files
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error listing body assets")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to index body assets: {str(e)}"
        )

@router.post(
    "/{koc_id}/body/confirm",
    response_model=KOCProfileResponse,
    summary="Confirm body references selection"
)
async def confirm_body_references_endpoint(
    koc_id: UUID,
    body: Dict[str, str], # {"full_body": "filename", "waist_up": "filename", "close_up": "filename"}
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await body_reference_service.confirm_body_references(db, koc_id, body)
        return koc
    except FileNotFoundError as fnf:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(fnf))
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error confirming body references")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to confirm body references: {str(e)}"
        )

# --- SUB-PHASE 2C — Multi-angle Pack ---

ANGLE_CONFIGS = [
    {
        "angle_name": "front_direct",
        "camera_position": "eye level, directly in front",
        "head_turn": "facing directly forward",
        "eye_direction": "direct eye contact with camera",
        "lighting": "soft front-facing studio light",
        "angle_specific_note": "Most natural, neutral expression, both eyes fully visible and symmetric",
        "filename": "angle_front.png",
    },
    {
        "angle_name": "three_quarter_left",
        "camera_position": "eye level, 45 degrees to the left of subject",
        "head_turn": "subject's face turned 45 degrees, showing more of right cheek",
        "eye_direction": "looking slightly toward camera, not full eye contact",
        "lighting": "Rembrandt-style side lighting, soft",
        "angle_specific_note": "Classic flattering 3/4 angle, shows facial dimension, strong nose bridge visible",
        "filename": "angle_3q_left.png",
    },
    {
        "angle_name": "three_quarter_right",
        "camera_position": "eye level, 45 degrees to the right of subject",
        "head_turn": "subject's face turned 45 degrees, showing more of left cheek",
        "eye_direction": "looking slightly toward camera",
        "lighting": "Rembrandt-style side lighting opposite side, soft",
        "angle_specific_note": "Mirror of 3/4 left, ensures asymmetry in face renders correctly",
        "filename": "angle_3q_right.png",
    },
    {
        "angle_name": "profile_left",
        "camera_position": "directly to the left of subject",
        "head_turn": "full profile, subject looking straight ahead",
        "eye_direction": "looking forward into distance",
        "lighting": "soft rim light from behind, fill light from front",
        "angle_specific_note": "Full silhouette profile — nose, lips, chin line must be clear",
        "filename": "angle_side_left.png",
    },
    {
        "angle_name": "holding_product",
        "camera_position": "eye level, slight downward angle (product visible in frame)",
        "head_turn": "looking at product in hands, slight smile",
        "eye_direction": "down toward product, then naturally up to camera",
        "lighting": "natural lifestyle lighting",
        "angle_specific_note": "Hands and product area in lower third of frame. Keep hands natural, not stiff. Product placeholder is a small rectangular box.",
        "filename": "pose_holding_product.png",
    },
    {
        "angle_name": "presenting_explaining",
        "camera_position": "eye level, medium shot",
        "head_turn": "facing camera, one hand raised in explanatory gesture",
        "eye_direction": "direct eye contact, engaged expression",
        "lighting": "clean bright studio light",
        "angle_specific_note": "Mouth slightly open as if speaking, eyebrows slightly raised — 'review mode' expression",
        "filename": "pose_presenting.png",
    },
]

@router.post(
    "/{koc_id}/angles/generate",
    response_model=GenerateVisualResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate multi-angle portrait reference images"
)
async def generate_angle_pack_endpoint(
    koc_id: UUID,
    body: GenerateAnglePackRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)
        if (koc.phase_status or {}).get("phase_2a") != "passed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phase 2A (Face Anchor) must be passed before starting Phase 2C."
            )

        asset_paths = koc.asset_paths or {}
        seed_path_str = asset_paths.get("character_seed_prompt")
        if not seed_path_str or not Path(seed_path_str).exists():
            raise ValueError("Character seed prompt file not found.")

        character_seed_prompt = Path(seed_path_str).read_text(encoding="utf-8")
        template = FaceAnchorService().jinja_env.get_template("multi_angle.j2")
        
        prompts = []
        for config in ANGLE_CONFIGS:
            if body.angles and config["angle_name"] not in body.angles:
                continue

            rendered = template.render(
                character_seed_prompt=character_seed_prompt,
                angle_name=config["angle_name"],
                camera_position=config["camera_position"],
                head_turn=config["head_turn"],
                eye_direction=config["eye_direction"],
                lighting=config["lighting"],
                background_style="soft blurred studio background",
                angle_specific_note=config["angle_specific_note"]
            )
            # Query Gemini
            model = genai.GenerativeModel("gemini-2.5-flash")
            response = model.generate_content(
                contents=rendered,
                generation_config=GenerationConfig(temperature=0.8, max_output_tokens=400)
            )
            prompts.append({
                "angle_name": config["angle_name"],
                "prompt": response.text.strip().replace("```", ""),
                "filename": config["filename"]
            })

        task = generate_angle_pack.delay(str(koc.id), prompts)

        koc.phase_status = dict(koc.phase_status or {})
        koc.phase_status["phase_2c"] = "in_progress"
        flag_modified(koc, "phase_status")
        await db.commit()

        return GenerateVisualResponse(
            task_id=task.id,
            koc_id=koc.id,
            message="Multi-angle pack generation task queued successfully.",
            estimated_time_seconds=len(prompts) * 60
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error generating angles")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while launching generation task: {str(e)}"
        )

@router.get(
    "/{koc_id}/angles/assets",
    summary="List angle assets"
)
async def list_angle_assets(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        await KOCService.get_koc_or_404(db, koc_id)
        angles_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "angles"
        if not angles_dir.exists():
            return []

        files = []
        for file in angles_dir.glob("*.png"):
            stat = file.stat()
            files.append({
                "filename": file.name,
                "url": f"/api/v1/visual/{koc_id}/assets/angles/{file.name}",
                "size_bytes": stat.st_size,
                "created_at": stat.st_mtime
            })
        files.sort(key=lambda x: x["created_at"], reverse=True)
        return files
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error listing angle assets")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to index angle assets: {str(e)}"
        )

@router.post(
    "/{koc_id}/angles/confirm",
    response_model=KOCProfileResponse,
    summary="Confirm angle pack selections"
)
async def confirm_angle_pack(
    koc_id: UUID,
    body: Dict[str, str], # {"front": "filename", "3q_left": "filename", ...}
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)
        angles_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "angles"
        
        asset_paths = dict(koc.asset_paths or {})
        for angle_name, filename in body.items():
            file_path = angles_dir / filename
            if not file_path.exists():
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Angle file not found: {filename}")
            
            db_key = f"angle_{angle_name}"
            # normalize keys
            if angle_name == "front":
                db_key = "angle_front"
            elif angle_name in ["3q_left", "3q_right", "side_left"]:
                db_key = f"angle_{angle_name}"
            elif angle_name == "holding_product":
                db_key = "pose_holding_product"
            elif angle_name == "presenting":
                db_key = "pose_presenting"
                
            asset_paths[db_key] = str(file_path)

        koc.asset_paths = asset_paths
        flag_modified(koc, "asset_paths")

        koc.phase_status = dict(koc.phase_status or {})
        koc.phase_status["phase_2c"] = "passed"
        flag_modified(koc, "phase_status")

        await db.commit()
        await db.refresh(koc)
        return koc
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error confirming angle pack")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to confirm angle pack: {str(e)}"
        )

# --- SUB-PHASE 2D — Expression Sheet ---

EXPRESSION_CONFIGS = [
    {
        "expression_name": "neutral",
        "expression_description": "resting neutral face, calm and composed",
        "mouth_position": "closed, corners slightly neutral to very slightly upward",
        "eye_description": "relaxed, open, natural gaze",
        "eyebrow_description": "natural position, relaxed",
        "overall_feeling": "calm, trustworthy, at rest",
        "filename": "expr_neutral.png",
    },
    {
        "expression_name": "smile_approachable",
        "expression_description": "genuine warm smile, friendly and inviting",
        "mouth_position": "open smile showing teeth slightly, natural smile lines",
        "eye_description": "slightly squinting at corners (Duchenne smile), warm and genuine",
        "eyebrow_description": "slightly raised, open expression",
        "overall_feeling": "friendly, approachable, warm, inviting to trust",
        "filename": "expr_smile.png",
    },
    {
        "expression_name": "speaking_engaging",
        "expression_description": "mid-speech engaged expression, actively explaining",
        "mouth_position": "slightly open as if mid-sentence, natural speaking position",
        "eye_description": "engaged, focused, connected with audience",
        "eyebrow_description": "slightly raised, animated",
        "overall_feeling": "informative, engaged, confident, in-the-moment review mode",
        "filename": "expr_speaking.png",
    },
    {
        "expression_name": "sincere_honest",
        "expression_description": "sincere, honest, slightly vulnerable expression",
        "mouth_position": "closed or very slightly open, thoughtful",
        "eye_description": "direct and earnest, slight intensity",
        "eyebrow_description": "slightly furrowed in the middle, honest concern",
        "overall_feeling": "I genuinely believe what I'm telling you — honest reviewer mode",
        "filename": "expr_sincere.png",
    },
]

@router.post(
    "/{koc_id}/expressions/generate",
    response_model=GenerateVisualResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate expressions portrait reference images"
)
async def generate_expression_sheet_endpoint(
    koc_id: UUID,
    body: GenerateExpressionSheetRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)
        if (koc.phase_status or {}).get("phase_2a") != "passed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phase 2A (Face Anchor) must be passed before starting Phase 2D."
            )

        asset_paths = koc.asset_paths or {}
        seed_path_str = asset_paths.get("character_seed_prompt")
        if not seed_path_str or not Path(seed_path_str).exists():
            raise ValueError("Character seed prompt file not found.")

        character_seed_prompt = Path(seed_path_str).read_text(encoding="utf-8")
        template = FaceAnchorService().jinja_env.get_template("expression_sheet.j2")
        
        prompts = []
        for config in EXPRESSION_CONFIGS:
            if body.expressions and config["expression_name"] not in body.expressions:
                continue

            rendered = template.render(
                character_seed_prompt=character_seed_prompt,
                expression_name=config["expression_name"],
                expression_description=config["expression_description"],
                mouth_position=config["mouth_position"],
                eye_description=config["eye_description"],
                eyebrow_description=config["eyebrow_description"],
                overall_feeling=config["overall_feeling"]
            )
            # Query Gemini
            model = genai.GenerativeModel("gemini-2.5-flash")
            response = model.generate_content(
                contents=rendered,
                generation_config=GenerationConfig(temperature=0.8, max_output_tokens=400)
            )
            prompts.append({
                "expression_name": config["expression_name"],
                "prompt": response.text.strip().replace("```", ""),
                "filename": config["filename"]
            })

        task = generate_expression_sheet.delay(str(koc.id), prompts)

        koc.phase_status = dict(koc.phase_status or {})
        koc.phase_status["phase_2d"] = "in_progress"
        flag_modified(koc, "phase_status")
        await db.commit()

        return GenerateVisualResponse(
            task_id=task.id,
            koc_id=koc.id,
            message="Expression sheet pack generation task queued successfully.",
            estimated_time_seconds=len(prompts) * 60
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error generating expressions")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while launching generation task: {str(e)}"
        )

@router.get(
    "/{koc_id}/expressions/assets",
    summary="List expressions assets"
)
async def list_expression_assets(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        await KOCService.get_koc_or_404(db, koc_id)
        expr_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "expressions"
        if not expr_dir.exists():
            return []

        files = []
        for file in expr_dir.glob("*.png"):
            stat = file.stat()
            files.append({
                "filename": file.name,
                "url": f"/api/v1/visual/{koc_id}/assets/expressions/{file.name}",
                "size_bytes": stat.st_size,
                "created_at": stat.st_mtime
            })
        files.sort(key=lambda x: x["created_at"], reverse=True)
        return files
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error listing expression assets")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to index expression assets: {str(e)}"
        )

@router.post(
    "/{koc_id}/expressions/confirm",
    response_model=KOCProfileResponse,
    summary="Confirm expression sheet selections"
)
async def confirm_expression_sheet(
    koc_id: UUID,
    body: Dict[str, str], # {"neutral": "filename", "smile": "filename", ...}
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)
        expr_dir = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / "expressions"
        
        asset_paths = dict(koc.asset_paths or {})
        for expression_name, filename in body.items():
            file_path = expr_dir / filename
            if not file_path.exists():
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Expression file not found: {filename}")
            
            db_key = f"expr_{expression_name}"
            # normalize keys
            if expression_name == "smile":
                db_key = "expr_smile"
            elif expression_name == "speaking":
                db_key = "expr_speaking"
            elif expression_name == "sincere":
                db_key = "expr_sincere"
                
            asset_paths[db_key] = str(file_path)

        koc.asset_paths = asset_paths
        flag_modified(koc, "asset_paths")

        koc.phase_status = dict(koc.phase_status or {})
        koc.phase_status["phase_2d"] = "passed"
        flag_modified(koc, "phase_status")

        await db.commit()
        await db.refresh(koc)
        return koc
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error confirming expression sheet")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to confirm expression sheet: {str(e)}"
        )

# --- SUB-PHASE 2E — Character Sheet / Consistency Check ---

@router.post(
    "/{koc_id}/consistency-check",
    summary="Run visual consistency verification on generated assets synchronously"
)
async def run_consistency_check(
    koc_id: UUID,
    body: ConsistencyCheckRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)
        asset_paths = koc.asset_paths or {}
        ref_path_str = asset_paths.get("face_reference")
        if not ref_path_str or not Path(ref_path_str).exists():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Face reference does not exist. Confirm face candidate first."
            )

        ref_path = Path(ref_path_str)
        
        # Collect all candidates for validation
        body_refs = [
            asset_paths.get("body_full_front"),
            asset_paths.get("body_waist_up"),
            asset_paths.get("body_close_up")
        ]
        angles = [
            asset_paths.get("angle_front"),
            asset_paths.get("angle_3q_left"),
            asset_paths.get("angle_3q_right"),
            asset_paths.get("angle_side_left"),
            asset_paths.get("pose_holding_product"),
            asset_paths.get("pose_presenting")
        ]
        expressions = [
            asset_paths.get("expr_neutral"),
            asset_paths.get("expr_smile"),
            asset_paths.get("expr_speaking"),
            asset_paths.get("expr_sincere")
        ]
        
        all_paths = [Path(p) for p in (body_refs + angles + expressions) if p and Path(p).exists()]
        if not all_paths:
            return {"results": [], "summary": {"passed": False, "min_score": 0, "avg_score": 0, "failed_files": [], "warning_files": []}}

        results = await consistency_service.check_consistency_batch(ref_path, all_paths)
        summary = consistency_service.get_overall_pack_status(results)
        
        return {
            "results": results,
            "summary": summary
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error checking consistency")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Consistency check failed: {str(e)}"
        )

@router.post(
    "/{koc_id}/build-pack",
    response_model=VisualIdentityPack,
    summary="Assemble all Phase 2 outputs into final Character Consistency System pack"
)
async def build_visual_pack(
    koc_id: UUID,
    body: BuildVisualPackRequest,
    db: AsyncSession = Depends(get_db)
):
    try:
        pack = await character_sheet_service.build_visual_identity_pack(db, koc_id)
        return pack
    except (ValueError, FileNotFoundError) as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(err))
    except Exception as e:
        logger.exception("Error building visual pack")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compile visual pack: {str(e)}"
        )

@router.get(
    "/{koc_id}/pack",
    response_model=VisualIdentityPack,
    summary="Retrieve finalized visual identity pack manifest"
)
async def get_visual_pack(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)
        pack_path_str = (koc.asset_paths or {}).get("visual_identity_pack")
        if not pack_path_str or not Path(pack_path_str).exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Visual Identity Pack not built or compiled yet."
            )
        pack_json = Path(pack_path_str).read_text(encoding="utf-8")
        return VisualIdentityPack.model_validate_json(pack_json)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error getting pack")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch pack manifest: {str(e)}"
        )

# --- STATUS & ASSETS ---

@router.get(
    "/{koc_id}/status",
    response_model=Phase2StatusResponse,
    summary="Get status check of all Phase 2 sub-phases"
)
async def get_phase2_status(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)
        phase_status = koc.phase_status or {}
        asset_paths = koc.asset_paths or {}
        
        # Build check status response
        p2a = phase_status.get("phase_2a", "not_started")
        p2b = phase_status.get("phase_2b", "not_started")
        p2c = phase_status.get("phase_2c", "not_started")
        p2d = phase_status.get("phase_2d", "not_started")
        p2e = phase_status.get("phase_2e", "not_started")
        overall = phase_status.get("phase_2", "not_started")
        
        missing = []
        if p2a != "passed":
            missing.append("face_reference")
        if p2b != "passed":
            missing.append("body_references")
        if p2c != "passed":
            missing.append("multi_angle_pack")
        if p2d != "passed":
            missing.append("expression_sheet")
        if p2e != "passed":
            missing.append("visual_identity_pack")
            
        # Overall score helper
        score = 0.0
        pack_path_str = asset_paths.get("visual_identity_pack")
        if pack_path_str and Path(pack_path_str).exists():
            try:
                pack = VisualIdentityPack.model_validate_json(Path(pack_path_str).read_text(encoding="utf-8"))
                score = pack.overall_consistency_score
            except Exception:
                pass

        return Phase2StatusResponse(
            koc_id=koc_id,
            phase_2a=p2a,
            phase_2b=p2b,
            phase_2c=p2c,
            phase_2d=p2d,
            phase_2e=p2e,
            overall=overall,
            missing_items=missing,
            consistency_score=score
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error checking phase 2 status")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Status evaluation failed: {str(e)}"
        )

@router.get(
    "/{koc_id}/task-status/{task_id}",
    response_model=TaskStatusResponse,
    summary="Poll Celery task status for visual updates"
)
async def get_visual_task_status(koc_id: UUID, task_id: str):
    try:
        res = celery_app.AsyncResult(task_id)
        status_val = res.state
        result_data = None
        error_val = None

        if status_val == "SUCCESS":
            result_data = res.result
        elif status_val == "FAILURE":
            error_val = str(res.result)

        return TaskStatusResponse(
            task_id=task_id,
            status=status_val,
            result=result_data,
            error=error_val
        )
    except Exception as e:
        logger.exception("Error polling task status")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Task polling failed: {str(e)}"
        )

@router.get(
    "/{koc_id}/assets/{subfolder}/{filename}",
    summary="Get visual asset image from specific subfolders safely"
)
async def serve_subfolder_asset(koc_id: UUID, subfolder: str, filename: str):
    if subfolder not in ["faces", "body", "angles", "expressions", "character_sheet"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid assets subfolder selector."
        )

    if ".." in filename or filename.startswith("/") or "\\" in filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid asset filename."
        )

    file_path = Path(settings.STORAGE_BASE_PATH) / str(koc_id) / "assets" / subfolder / filename
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visual asset file not found."
        )

    return FileResponse(str(file_path), media_type="image/png" if filename.endswith(".png") else "application/json")
