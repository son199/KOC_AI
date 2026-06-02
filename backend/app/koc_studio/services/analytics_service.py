"""
Analytics Service (Phase 10).

Provides:
- record_campaign_metrics()    — persist raw metric data
- analyze_performance()        — diagnose issues and suggest next steps
- generate_next_test_suggestions() — suggest A/B test ideas per KOC
"""

import logging
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.koc_studio.models.analytics import CampaignMetric
from app.koc_studio.models.campaign import AffiliateCampaign

logger = logging.getLogger("analytics_service")

# ── Thresholds for diagnosis ──────────────────────────────────────────────────

_LOW_CTR_THRESHOLD = 0.02        # < 2% = poor CTR
_LOW_CVR_THRESHOLD = 0.01        # < 1% = poor CVR
_LOW_COMPLETION_THRESHOLD = 0.30  # < 30% watch completion = poor retention
_LOW_VIEWS_THRESHOLD = 500       # < 500 views in first 48h = poor reach


# ── Metric payload dataclass ─────────────────────────────────────────────────

@dataclass
class MetricPayload:
    """Input data for recording a campaign metrics snapshot."""
    campaign_id: UUID
    koc_id: UUID | None = None
    views: int | None = None
    likes: int | None = None
    shares: int | None = None
    comments: int | None = None
    clicks: int | None = None
    orders: int | None = None
    revenue: float | None = None
    avg_watch_time_s: float | None = None
    completion_rate: float | None = None
    source_platform: str | None = None
    notes: str | None = None
    raw_data: dict = field(default_factory=dict)


# ── Record ────────────────────────────────────────────────────────────────────

async def record_campaign_metrics(
    db: AsyncSession,
    payload: MetricPayload,
) -> CampaignMetric:
    """Persist a new metrics snapshot for a campaign."""
    ctr: float | None = None
    cvr: float | None = None

    if payload.clicks is not None and payload.views and payload.views > 0:
        ctr = payload.clicks / payload.views
    if payload.orders is not None and payload.clicks and payload.clicks > 0:
        cvr = payload.orders / payload.clicks

    metric = CampaignMetric(
        campaign_id=payload.campaign_id,
        koc_id=payload.koc_id,
        views=payload.views,
        likes=payload.likes,
        shares=payload.shares,
        comments=payload.comments,
        clicks=payload.clicks,
        orders=payload.orders,
        ctr=ctr,
        cvr=cvr,
        revenue=payload.revenue,
        avg_watch_time_s=payload.avg_watch_time_s,
        completion_rate=payload.completion_rate,
        source_platform=payload.source_platform,
        notes=payload.notes,
        raw_data=payload.raw_data,
    )
    db.add(metric)
    await db.flush()
    logger.info("Recorded metrics for campaign %s (ctr=%.3f)", payload.campaign_id, ctr or 0)
    return metric


# ── Analyse ───────────────────────────────────────────────────────────────────

def _diagnose_ctr(m: CampaignMetric, insights: list[str], suggestions: list[str]) -> None:
    if m.ctr is not None and m.ctr < _LOW_CTR_THRESHOLD:
        insights.append(
            f"CTR {m.ctr * 100:.2f}% is below {_LOW_CTR_THRESHOLD * 100:.0f}% — "
            "hook or thumbnail may not be compelling enough"
        )
        suggestions.append("A/B test: try 3 different hook scripts (question / shock stat / bold claim)")
        suggestions.append("A/B test: change thumbnail — add text overlay with pain point")


def _diagnose_cvr(m: CampaignMetric, insights: list[str], suggestions: list[str]) -> None:
    if m.cvr is not None and m.cvr < _LOW_CVR_THRESHOLD:
        if m.views and m.views > _LOW_VIEWS_THRESHOLD:
            insights.append(
                f"Good reach ({m.views} views) but low CVR {m.cvr * 100:.2f}% — "
                "trust or CTA scenes may not be converting"
            )
            suggestions.append("Strengthen trust scene — add social proof or before/after")
            suggestions.append("Rewrite CTA scene — be more direct about product benefit + link placement")
        else:
            insights.append(
                f"Low CVR {m.cvr * 100:.2f}% — possibly low reach + weak trust signals"
            )
            suggestions.append("Boost reach first — check hashtags and post timing")


def _diagnose_completion(m: CampaignMetric, insights: list[str], suggestions: list[str]) -> None:
    if m.completion_rate is not None and m.completion_rate < _LOW_COMPLETION_THRESHOLD:
        insights.append(
            f"Completion rate {m.completion_rate * 100:.1f}% is below "
            f"{_LOW_COMPLETION_THRESHOLD * 100:.0f}% — viewers dropping off early"
        )
        suggestions.append("Shorten intro — hook should establish pain within first 2 seconds")
        suggestions.append("Cut dead-air or slow segments from the video timeline")


def _diagnose_views(m: CampaignMetric, insights: list[str], suggestions: list[str]) -> None:
    if m.views is not None and m.views < _LOW_VIEWS_THRESHOLD:
        insights.append(f"Low views ({m.views}) — organic reach needs improvement")
        suggestions.append("Post at peak hours for target platform; use trending sounds")
        suggestions.append("Add campaign to a paid boost for first 24h test window")


async def analyze_performance(
    db: AsyncSession, campaign_id: UUID
) -> dict[str, Any]:
    """
    Diagnose the latest metric snapshot for a campaign and return actionable insights.

    Returns:
        {
          "campaign_id": str,
          "latest_metrics": {...},
          "diagnosis": {
              "status": "good" | "warning" | "critical",
              "insights": [...],
              "suggestions": [...],
          }
        }
    """
    result = await db.execute(
        select(CampaignMetric)
        .where(CampaignMetric.campaign_id == campaign_id)
        .order_by(CampaignMetric.recorded_at.desc())
        .limit(1)
    )
    metric = result.scalar_one_or_none()
    if metric is None:
        return {
            "campaign_id": str(campaign_id),
            "latest_metrics": None,
            "diagnosis": {
                "status": "no_data",
                "insights": ["No metrics recorded yet for this campaign"],
                "suggestions": ["Record initial performance data after the video goes live"],
            },
        }

    insights: list[str] = []
    suggestions: list[str] = []

    _diagnose_ctr(metric, insights, suggestions)
    _diagnose_cvr(metric, insights, suggestions)
    _diagnose_completion(metric, insights, suggestions)
    _diagnose_views(metric, insights, suggestions)

    if not insights:
        status = "good"
        insights.append("All metrics within acceptable thresholds — keep monitoring")
    elif len(insights) >= 3:
        status = "critical"
    else:
        status = "warning"

    return {
        "campaign_id": str(campaign_id),
        "latest_metrics": {
            "views": metric.views,
            "clicks": metric.clicks,
            "orders": metric.orders,
            "ctr": round(metric.ctr * 100, 2) if metric.ctr is not None else None,
            "cvr": round(metric.cvr * 100, 2) if metric.cvr is not None else None,
            "revenue": metric.revenue,
            "avg_watch_time_s": metric.avg_watch_time_s,
            "completion_rate": round(metric.completion_rate * 100, 1) if metric.completion_rate else None,
            "recorded_at": metric.recorded_at.isoformat() if metric.recorded_at else None,
        },
        "diagnosis": {
            "status": status,
            "insights": insights,
            "suggestions": suggestions,
        },
    }


async def generate_next_test_suggestions(
    db: AsyncSession, koc_id: UUID
) -> dict[str, Any]:
    """
    Aggregate metrics across all campaigns for a KOC and produce next-step A/B ideas.

    Returns:
        {
          "koc_id": str,
          "campaigns_analysed": int,
          "avg_ctr": float | None,
          "avg_cvr": float | None,
          "avg_completion_rate": float | None,
          "next_tests": [...]
        }
    """
    result = await db.execute(
        select(
            func.avg(CampaignMetric.ctr).label("avg_ctr"),
            func.avg(CampaignMetric.cvr).label("avg_cvr"),
            func.avg(CampaignMetric.completion_rate).label("avg_completion"),
            func.count(CampaignMetric.id.distinct()).label("rows"),
        ).where(CampaignMetric.koc_id == koc_id)
    )
    row = result.one()
    avg_ctr = float(row.avg_ctr) if row.avg_ctr is not None else None
    avg_cvr = float(row.avg_cvr) if row.avg_cvr is not None else None
    avg_completion = float(row.avg_completion) if row.avg_completion is not None else None

    next_tests: list[str] = []

    if avg_ctr is not None and avg_ctr < _LOW_CTR_THRESHOLD:
        next_tests.append("Test hook variants: Question vs Bold Claim vs Story opener")
        next_tests.append("Test thumbnail: product close-up vs creator face vs text-heavy overlay")

    if avg_cvr is not None and avg_cvr < _LOW_CVR_THRESHOLD:
        next_tests.append("Test trust scene: testimonial quote card vs before/after comparison")
        next_tests.append("Test CTA phrasing: 'Mua ngay' vs 'Xem thêm' vs 'Link bio'")

    if avg_completion is not None and avg_completion < _LOW_COMPLETION_THRESHOLD:
        next_tests.append("Test shorter video: trim to 30s vs current 45-60s")
        next_tests.append("Test pacing: faster cuts + background music energy level")

    if not next_tests:
        next_tests.append("Metrics healthy — try testing new product category or platform")

    return {
        "koc_id": str(koc_id),
        "campaigns_analysed": int(row.rows),
        "avg_ctr": round(avg_ctr * 100, 2) if avg_ctr is not None else None,
        "avg_cvr": round(avg_cvr * 100, 2) if avg_cvr is not None else None,
        "avg_completion_rate": round(avg_completion * 100, 1) if avg_completion is not None else None,
        "next_tests": next_tests,
    }
