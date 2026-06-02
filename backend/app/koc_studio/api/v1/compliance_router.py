import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.koc_studio.models.schemas import (
    ComplianceReport,
    ReviewScript,
    RunComplianceRequest,
    RewriteUnsafeScriptRequest,
)
from app.koc_studio.services.compliance_service import ComplianceError, ComplianceService

logger = logging.getLogger("compliance_router")

router = APIRouter(prefix="/compliance", tags=["Compliance Guard"])

compliance_service = ComplianceService()

DbDep = Annotated[AsyncSession, Depends(get_db)]

_RESP_400_500 = {400: {"description": "Business logic error"}, 500: {"description": "Internal error"}}
_RESP_404 = {404: {"description": "Not found"}}


@router.post(
    "/{koc_id}/check",
    response_model=ComplianceReport,
    responses={400: {"description": "Business logic error"}, 500: {"description": "Internal error"}},
    summary="Run AI compliance check on a script",
)
async def run_compliance_check(
    koc_id: UUID,
    body: RunComplianceRequest,
    db: DbDep,
):
    """
    Analyze a script for compliance risks using rule-based scan + Gemini AI.
    If all checks pass, marks Phase 6 as completed on the KOC profile.
    """
    try:
        return await compliance_service.run_compliance_check(
            db=db,
            koc_id=koc_id,
            request=body,
        )
    except ComplianceError as e:
        logger.exception("Compliance check error for KOC %s", koc_id)
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Unexpected error during compliance check for KOC %s", koc_id)
        raise HTTPException(status_code=500, detail=f"Unexpected error: {e}") from e


@router.post(
    "/{koc_id}/rewrite",
    response_model=ReviewScript,
    responses={400: {"description": "Business logic error"}, 500: {"description": "Internal error"}},
    summary="Rewrite unsafe script segments using AI",
)
async def rewrite_unsafe_script(
    koc_id: UUID,
    body: RewriteUnsafeScriptRequest,
    db: DbDep,
):
    """
    Rewrite segments flagged by a compliance report.
    Returns a new script with unsafe claims replaced by compliant alternatives.
    """
    try:
        return await compliance_service.rewrite_unsafe_script(
            db=db,
            koc_id=koc_id,
            request=body,
        )
    except ComplianceError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Unexpected error during script rewrite for KOC %s", koc_id)
        raise HTTPException(status_code=500, detail=f"Unexpected error: {e}") from e


@router.get(
    "/{koc_id}/latest-report",
    responses={404: {"description": "Not found"}, 500: {"description": "Internal error"}},
    summary="Load the latest compliance report for a KOC",
)
async def get_latest_report(koc_id: UUID):
    """Return the most recently saved compliance report for this KOC."""
    report = compliance_service.load_latest_report(koc_id)
    if report is None:
        raise HTTPException(
            status_code=404,
            detail="No compliance reports found for this KOC.",
        )
    return report
