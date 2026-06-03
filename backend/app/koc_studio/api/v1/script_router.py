import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.koc_studio.models.schemas import (
    ConfirmScriptRequest,
    GenerateScriptRequest,
    GenerateScriptResponse,
    ProductInfo,
    RegenerateSegmentRequest,
    ReviewScript,
    ScriptScoreReport,
)
from app.koc_studio.services.script_service import ScriptError, ScriptService

logger = logging.getLogger("script_router")

router = APIRouter(prefix="/scripts", tags=["Script Engine"])

script_service = ScriptService()

DbDep = Annotated[AsyncSession, Depends(get_db)]

_RESP_400_500 = {400: {"description": "Business logic error"}, 500: {"description": "Internal error"}}
_RESP_404 = {404: {"description": "Not found"}}
_RESP_400_404 = {400: {"description": "Business logic error"}, 404: {"description": "Not found"}}


@router.post(
    "/{koc_id}/generate",
    response_model=GenerateScriptResponse,
    responses={400: {"description": "Business logic error"}, 500: {"description": "Internal error"}},
    summary="Generate a test-review script for a KOC",
)
async def generate_review_script(
    koc_id: UUID,
    body: GenerateScriptRequest,
    db: DbDep,
):
    """
    Generate a short-form affiliate video script using the KOC's Sales Brain.
    Requires Phase 4 (Sales Brain) to be completed.
    """
    try:
        script, filename = await script_service.generate_review_script(db=db, koc_id=koc_id, request=body)
        return GenerateScriptResponse(script=script, filename=filename)
    except ScriptError as e:
        logger.exception("Script generation error for KOC %s", koc_id)
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Unexpected error generating script for KOC %s", koc_id)
        raise HTTPException(status_code=500, detail=f"Unexpected error: {e}") from e


@router.post(
    "/{koc_id}/score",
    response_model=ScriptScoreReport,
    responses={400: {"description": "Business logic error"}, 404: {"description": "Not found"}, 500: {"description": "Internal error"}},
    summary="Score a script with rule-based checks",
)
async def score_script(
    koc_id: UUID,
    body: ReviewScript,
    db: DbDep,
):
    """
    Run quality and compliance scoring on a provided script.
    Returns per-dimension scores and actionable suggestions.
    """
    try:
        dummy_product = ProductInfo(product_name="", product_category="")
        return await script_service.score_script(db=db, koc_id=koc_id, script=body, product=dummy_product)
    except ScriptError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Unexpected error scoring script for KOC %s", koc_id)
        raise HTTPException(status_code=500, detail=f"Unexpected error: {e}") from e


@router.get(
    "/{koc_id}/list",
    response_model=list[dict],
    responses={404: {"description": "Not found"}},
    summary="List saved scripts for a KOC",
)
async def list_scripts(koc_id: UUID):
    """List all saved review script files for this KOC."""
    scripts = script_service.list_scripts(koc_id)
    return scripts


@router.get(
    "/{koc_id}/load/{filename}",
    response_model=ReviewScript,
    responses={404: {"description": "Not found"}, 400: {"description": "Invalid filename"}},
    summary="Load a saved script by filename",
)
async def load_script(koc_id: UUID, filename: str):
    """Load and return a specific saved script by filename."""
    try:
        raw = script_service.load_script(koc_id, filename)
        return ReviewScript.model_validate(raw)
    except ScriptError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

@router.patch(
    "/{koc_id}/segment/{segment_index}",
    response_model=ReviewScript,
    responses={400: {"description": "Business logic error"}, 501: {"description": "Not implemented"}, 500: {"description": "Internal error"}},
    summary="Regenerate a single segment within a script",
)
async def regenerate_segment(
    koc_id: UUID,
    segment_index: int,
    body: RegenerateSegmentRequest,
    db: DbDep,
):
    """
    Regenerate a single segment within the script (provided in the request body via `script`).
    Preserves role and approximate timing.
    """
    # Client must POST the current script in header payload wrapped in RegenerateSegmentRequest
    # For simplicity: client sends both the script and instruction in body
    raise HTTPException(
        status_code=501,
        detail="Use POST /{koc_id}/segment/{segment_index}/regen instead.",
    )


@router.post(
    "/{koc_id}/segment/{segment_index}/regen",
    response_model=ReviewScript,
    responses={400: {"description": "Business logic error"}, 500: {"description": "Internal error"}},
    summary="Regenerate a specific script segment",
)
async def regen_segment(
    koc_id: UUID,
    segment_index: int,
    body: dict,
    db: DbDep,
):
    """
    Regenerate a single segment.
    Body: `{"script": ReviewScript, "instruction": str}`
    """
    try:
        script = ReviewScript.model_validate(body.get("script", {}))
        instruction = str(body.get("instruction", ""))
        if not instruction.strip():
            raise ScriptError("instruction is required and cannot be empty.")
        return await script_service.regenerate_segment(
            db=db,
            koc_id=koc_id,
            script=script,
            segment_index=segment_index,
            instruction=instruction,
        )
    except ScriptError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Unexpected error regenerating segment for KOC %s", koc_id)
        raise HTTPException(status_code=500, detail=f"Unexpected error: {e}") from e


@router.post(
    "/{koc_id}/confirm",
    summary="Confirm and save the test-review script — completes Phase 5",
    responses={400: {"description": "Business logic error"}, 404: {"description": "Not found"}, 500: {"description": "Internal error"}},
)
async def confirm_script(
    koc_id: UUID,
    body: dict,
    db: DbDep,
):
    """
    Mark a script as confirmed.
    Body: `{"script_filename": str, "score_report": ScriptScoreReport, "script": ReviewScript | None}`
    Sets phase_5=passed if score thresholds are met.
    """
    try:
        score_report = ScriptScoreReport.model_validate(body.get("score_report", {}))
        script_filename = str(body.get("script_filename", ""))
        if not script_filename.strip():
            raise ScriptError("script_filename is required.")
        
        script_data = body.get("script")
        script = ReviewScript.model_validate(script_data) if script_data else None

        koc = await script_service.confirm_script(
            db=db,
            koc_id=koc_id,
            script_filename=script_filename,
            score_report=score_report,
            script=script,
        )
        return {
            "koc_id": str(koc.id),
            "phase_5": koc.phase_status.get("phase_5"),
            "test_review_script": (koc.asset_paths or {}).get("test_review_script"),
        }
    except ScriptError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Unexpected error confirming script for KOC %s", koc_id)
        raise HTTPException(status_code=500, detail=f"Unexpected error: {e}") from e
