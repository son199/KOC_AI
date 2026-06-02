import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.models.schemas import (
    GenerateSalesBrainRequest,
    GenerateSalesBrainResponse,
    SalesBrain,
    SalesBrainValidationResponse,
)
from app.koc_studio.services.sales_brain_service import (
    SalesBrainService,
    SalesBrainError,
)

logger = logging.getLogger("sales_brain_router")

router = APIRouter(prefix="/sales-brain", tags=["Sales Brain"])

sales_brain_service = SalesBrainService()

DbDep = Annotated[AsyncSession, Depends(get_db)]

_RESPONSES_404 = {404: {"description": "KOC not found"}}
_RESPONSES_400_404_500 = {
    400: {"description": "Business logic error"},
    404: {"description": "KOC not found"},
    500: {"description": "Internal server error"},
}


async def _get_koc_or_404(db: AsyncSession, koc_id: UUID) -> KOCProfile:
    """Helper to load KOC profile or raise 404."""
    koc = await db.get(KOCProfile, koc_id)
    if not koc:
        raise HTTPException(status_code=404, detail=f"KOC not found: {koc_id}")
    return koc


@router.post("/{koc_id}/generate", response_model=GenerateSalesBrainResponse, responses=_RESPONSES_400_404_500)
async def generate_sales_brain(
    koc_id: UUID,
    body: GenerateSalesBrainRequest,
    db: DbDep,
):
    """
    Generate a complete Sales Brain for a KOC using Gemini AI.
    Requires Phase 1 (Core Identity) to be completed.
    """
    try:
        sales_brain = await sales_brain_service.generate_sales_brain(
            db=db,
            koc_id=koc_id,
            product_category_hint=body.product_category_hint,
            target_platform=body.target_platform,
            strict_compliance=body.strict_compliance,
        )
        return GenerateSalesBrainResponse(
            koc_id=koc_id,
            sales_brain=sales_brain,
            status="generated",
        )
    except SalesBrainError as e:
        logger.exception("Sales Brain generation error")
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Unexpected error generating Sales Brain")
        raise HTTPException(status_code=500, detail=f"An error occurred: {e}") from e


@router.get("/{koc_id}", response_model=GenerateSalesBrainResponse, responses={404: {"description": "Not found"}, 500: {"description": "Data corrupted"}})
async def get_sales_brain(
    koc_id: UUID,
    db: DbDep,
):
    """Get the current Sales Brain for a KOC."""
    koc = await _get_koc_or_404(db, koc_id)

    if not koc.sales_brain:
        raise HTTPException(
            status_code=404,
            detail="No Sales Brain found for this KOC. Generate one first.",
        )

    try:
        sales_brain = SalesBrain.model_validate(koc.sales_brain)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Stored Sales Brain data is corrupted. Please regenerate.",
        ) from e

    return GenerateSalesBrainResponse(
        koc_id=koc_id,
        sales_brain=sales_brain,
        status="existing",
    )


@router.patch("/{koc_id}", response_model=GenerateSalesBrainResponse, responses={400: {"description": "Validation error"}, 404: {"description": "Not found"}})
async def update_sales_brain(
    koc_id: UUID,
    body: dict,
    db: DbDep,
):
    """
    Partially update a KOC's Sales Brain with manual edits.
    The body should contain a partial SalesBrain JSON.
    The update is merged with the existing data and re-validated.
    """
    await _get_koc_or_404(db, koc_id)

    try:
        sales_brain = await sales_brain_service.update_sales_brain(
            db=db,
            koc_id=koc_id,
            partial_data=body,
        )
        return GenerateSalesBrainResponse(
            koc_id=koc_id,
            sales_brain=sales_brain,
            status="updated",
        )
    except SalesBrainError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/{koc_id}/validate", response_model=SalesBrainValidationResponse, responses={404: {"description": "No Sales Brain found"}})
async def validate_sales_brain(
    koc_id: UUID,
    db: DbDep,
):
    """
    Run validation checks on the existing Sales Brain.
    Returns a list of issues and an overall risk level.
    """
    koc = await _get_koc_or_404(db, koc_id)

    if not koc.sales_brain:
        raise HTTPException(
            status_code=404,
            detail="No Sales Brain to validate. Generate one first.",
        )

    try:
        sales_brain = SalesBrain.model_validate(koc.sales_brain)
    except Exception as e:
        return SalesBrainValidationResponse(
            valid=False,
            issues=[f"Sales Brain data is malformed: {e}"],
            risk_level="high",
        )

    issues = sales_brain_service.validate_sales_brain(
        sales_brain,
        niche=koc.main_niche,
        strict_compliance=True,
    )

    has_critical = any("CRITICAL" in issue for issue in issues)
    has_warnings = len(issues) > 0

    if has_critical:
        risk_level = "high"
    elif has_warnings:
        risk_level = "medium"
    else:
        risk_level = "low"

    return SalesBrainValidationResponse(
        valid=len(issues) == 0,
        issues=issues,
        risk_level=risk_level,
    )
