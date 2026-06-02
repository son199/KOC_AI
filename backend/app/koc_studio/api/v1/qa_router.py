"""
FastAPI router for QA Gate (Phase 10).

Prefix: /qa
Tags:   QA Gate
"""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.koc_studio.services import qa_gate_service

logger = logging.getLogger("qa_router")

router = APIRouter(prefix="/qa", tags=["QA Gate"])

DBSession = Annotated[AsyncSession, Depends(get_db)]


# ── POST /{campaign_id}/run-qa ────────────────────────────────────────────────

@router.post(
    "/{campaign_id}/run-qa",
    responses={
        404: {"description": "Campaign not found"},
    },
)
async def run_campaign_qa(
    campaign_id: UUID,
    db: DBSession,
) -> dict:
    """
    Run all QA gates for a campaign and return a structured report.

    Gates:
      - script: hook presence, CTA clarity, safe claims
      - visual: scene images exist + minimum size
      - audio: voiceover file exists, size validation
      - video: final video resolution, duration, file size

    Returns a report with `passed`, `score` (0–100), `issues`, `warnings`,
    and per-gate details.
    """
    report = await qa_gate_service.run_campaign_qa(db, campaign_id)
    if report.get("issues") and "not found" in str(report["issues"]):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Campaign {campaign_id} not found",
        )
    logger.info(
        "QA completed for campaign %s — passed=%s score=%.1f",
        campaign_id,
        report.get("passed"),
        report.get("score", 0),
    )
    return report
