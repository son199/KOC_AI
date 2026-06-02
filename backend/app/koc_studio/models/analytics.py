"""
CampaignMetric SQLAlchemy model (Phase 10).

Tracks performance metrics per campaign (imported from TikTok/Shopee dashboards
or entered manually by the creator).
"""

import uuid
from sqlalchemy import String, Float, DateTime, func, text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

_JSONB_EMPTY_DICT = text("'{}'::jsonb")


class CampaignMetric(Base):
    __tablename__ = "campaign_metrics"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )
    koc_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
    )

    # Core metrics
    views: Mapped[int | None] = mapped_column(nullable=True)
    likes: Mapped[int | None] = mapped_column(nullable=True)
    shares: Mapped[int | None] = mapped_column(nullable=True)
    comments: Mapped[int | None] = mapped_column(nullable=True)
    clicks: Mapped[int | None] = mapped_column(nullable=True)
    orders: Mapped[int | None] = mapped_column(nullable=True)

    # Derived rates (stored for quick querying)
    ctr: Mapped[float | None] = mapped_column(Float, nullable=True)    # click / view
    cvr: Mapped[float | None] = mapped_column(Float, nullable=True)    # orders / clicks
    revenue: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Watch time (seconds average)
    avg_watch_time_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    completion_rate: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Source platform: tiktok | shopee | reels | youtube_shorts | manual
    source_platform: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Free-form notes
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    # Raw payload from platform API (optional)
    raw_data: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=_JSONB_EMPTY_DICT
    )

    recorded_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())

    def __repr__(self) -> str:
        return (
            f"<CampaignMetric(id={self.id}, "
            f"campaign_id={self.campaign_id}, "
            f"views={self.views}, ctr={self.ctr})>"
        )
