"""
BatchJob SQLAlchemy model (Phase 10).

Tracks batch generation jobs: campaign_batch, script_variants, hook_test, render_batch.
"""

import uuid
from sqlalchemy import String, DateTime, func, text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

_JSONB_EMPTY_DICT = text("'{}'::jsonb")
_JSONB_EMPTY_LIST = text("'[]'::jsonb")

# Valid job types
_JOB_TYPES = frozenset({"campaign_batch", "script_variants", "hook_test", "render_batch"})
# Valid status values
_JOB_STATUSES = frozenset({"pending", "running", "completed", "failed", "cancelled"})


class BatchJob(Base):
    __tablename__ = "batch_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    koc_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    job_type: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="'campaign_batch'"
    )

    # Configuration supplied at creation time (targets, settings, etc.)
    input_config: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=_JSONB_EMPTY_DICT
    )

    # Lifecycle
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="pending", server_default="'pending'"
    )

    # Real-time progress: {"total": 10, "done": 4, "failed": 1, "current_task": "…"}
    progress: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=_JSONB_EMPTY_DICT
    )

    # Final result after completion: {"campaign_ids": [], "variant_keys": [], "errors": []}
    result: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=_JSONB_EMPTY_DICT
    )

    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return (
            f"<BatchJob(id={self.id}, name='{self.name}', "
            f"type='{self.job_type}', status='{self.status}')>"
        )
