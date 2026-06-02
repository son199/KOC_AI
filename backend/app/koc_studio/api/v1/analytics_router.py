"""
FastAPI router for Analytics (Phase 10).

Prefix: /analytics
Tags:   Analytics
"""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.koc_studio.services import analytics_service
from app.koc_studio.services.analytics_service import MetricPayload

logger = logging.getLogger("analytics_router")

router = APIRouter(prefix="/analytics", tags=["Analytics"])

DBSession = Annotated[AsyncSession, Depends(get_db)]


# ── POST /campaigns/{campaign_id}/metrics ─────────────────────────────────────

@router.post(
    "/campaigns/{campaign_id}/metrics",
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"description": "Validation error"},
    },
)
async def record_metrics(
    campaign_id: UUID,
    body: dict,
    db: DBSession,
) -> dict:
    """
    Record a performance metrics snapshot for a campaign.

    Request body (all fields optional except koc_id):
      - koc_id (UUID, optional)
      - views, likes, shares, comments, clicks, orders (int)
      - revenue (float)
      - avg_watch_time_s, completion_rate (float, 0–1)
      - source_platform (str): tiktok | shopee | reels | youtube_shorts | manual
      - notes (str)
      - raw_data (dict)
    """
    try:
        payload = MetricPayload(
            campaign_id=campaign_id,
            koc_id=body.get("koc_id"),
            views=body.get("views"),
            likes=body.get("likes"),
            shares=body.get("shares"),
            comments=body.get("comments"),
            clicks=body.get("clicks"),
            orders=body.get("orders"),
            revenue=body.get("revenue"),
            avg_watch_time_s=body.get("avg_watch_time_s"),
            completion_rate=body.get("completion_rate"),
            source_platform=body.get("source_platform"),
            notes=body.get("notes"),
            raw_data=body.get("raw_data") or {},
        )
        metric = await analytics_service.record_campaign_metrics(db=db, payload=payload)
        await db.commit()
    except Exception as exc:
        logger.exception("Failed to record metrics for campaign %s", campaign_id)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "metric_id": str(metric.id),
        "campaign_id": str(metric.campaign_id),
        "recorded_at": metric.recorded_at.isoformat() if metric.recorded_at else None,
    }


# ── GET /campaigns/{campaign_id}/analyze ─────────────────────────────────────

@router.get(
    "/campaigns/{campaign_id}/analyze",
    responses={},
)
async def analyze_campaign(
    campaign_id: UUID,
    db: DBSession,
) -> dict:
    """
    Analyse the latest metrics for a campaign and return actionable insights.

    Returns diagnosis status (`good` | `warning` | `critical` | `no_data`),
    key metric values, and concrete improvement suggestions.
    """
    return await analytics_service.analyze_performance(db, campaign_id)


# ── GET /koc/{koc_id}/suggestions ────────────────────────────────────────────

@router.get(
    "/koc/{koc_id}/suggestions",
    responses={},
)
async def get_next_test_suggestions(
    koc_id: UUID,
    db: DBSession,
) -> dict:
    """
    Generate next A/B test suggestions by aggregating all campaign metrics for a KOC.

    Returns average CTR, CVR, completion rate, and a list of recommended tests.
    """
    return await analytics_service.generate_next_test_suggestions(db, koc_id)
