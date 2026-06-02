import uuid
from sqlalchemy import String, Integer, DateTime, func, text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

_JSONB_EMPTY_DICT = text("'{}'::jsonb")
_JSONB_EMPTY_LIST = text("'[]'::jsonb")


class AffiliateCampaign(Base):
    __tablename__ = "affiliate_campaigns"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    koc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("koc_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )

    product_name: Mapped[str] = mapped_column(String(200), nullable=False)
    product_url: Mapped[str | None] = mapped_column(String, nullable=True)
    product_image_path: Mapped[str | None] = mapped_column(String, nullable=True)
    product_master_path: Mapped[str | None] = mapped_column(String, nullable=True)

    platform: Mapped[str] = mapped_column(String(50), default="tiktok", server_default="'tiktok'")
    duration_seconds: Mapped[int] = mapped_column(Integer, default=45, server_default="45")
    campaign_goal: Mapped[str] = mapped_column(String(50), default="click", server_default="'click'")
    style_hint: Mapped[str | None] = mapped_column(String, nullable=True)

    status: Mapped[str] = mapped_column(String(50), default="draft", server_default="'draft'")

    product_info: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=_JSONB_EMPTY_DICT)
    scene_plan: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=_JSONB_EMPTY_DICT)
    asset_paths: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=_JSONB_EMPTY_DICT)
    render_report: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=_JSONB_EMPTY_DICT)

    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return (
            f"<AffiliateCampaign(id={self.id}, product='{self.product_name}', "
            f"koc_id={self.koc_id}, status='{self.status}')>"
        )
