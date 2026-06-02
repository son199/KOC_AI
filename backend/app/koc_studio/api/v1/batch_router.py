"""
FastAPI router for Batch Generation (Phase 10).

Prefix: /batch
Tags:   Batch Generation
"""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.database import get_db
from app.koc_studio.models.batch import BatchJob

logger = logging.getLogger("batch_router")

router = APIRouter(prefix="/batch", tags=["Batch Generation"])

DBSession = Annotated[AsyncSession, Depends(get_db)]


# ── GET / — list all batch jobs ───────────────────────────────────────────────

@router.get(
    "/",
    responses={},
)
async def list_batch_jobs(
    db: DBSession,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    """List all batch jobs ordered by creation date (newest first)."""
    result = await db.execute(
        select(BatchJob)
        .order_by(BatchJob.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    jobs = result.scalars().all()
    return [_serialize(j) for j in jobs]


# ── POST / — create batch job ─────────────────────────────────────────────────

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"description": "Validation error"},
    },
)
async def create_batch_job(
    body: dict,
    db: DBSession,
) -> dict:
    """
    Create a new batch job.

    Request body:
      - name (str, required)
      - job_type (str): campaign_batch | script_variants | hook_test | render_batch
      - koc_id (UUID, optional)
      - input_config (dict, optional)
    """
    name = body.get("name", "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="name is required")

    job_type = body.get("job_type", "campaign_batch")
    _VALID_TYPES = {"campaign_batch", "script_variants", "hook_test", "render_batch"}
    if job_type not in _VALID_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid job_type. Must be one of: {sorted(_VALID_TYPES)}",
        )

    job = BatchJob(
        name=name,
        job_type=job_type,
        koc_id=body.get("koc_id"),
        input_config=body.get("input_config") or {},
        status="pending",
        progress={},
        result={},
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    logger.info("BatchJob created: %s (%s)", job.id, job.job_type)
    return _serialize(job)


# ── GET /{job_id} — get single job ────────────────────────────────────────────

@router.get(
    "/{job_id}",
    responses={
        404: {"description": "Job not found"},
    },
)
async def get_batch_job(
    job_id: UUID,
    db: DBSession,
) -> dict:
    """Retrieve a single batch job by ID."""
    job = await _get_or_404(db, job_id)
    return _serialize(job)


# ── GET /{job_id}/progress — progress polling ─────────────────────────────────

@router.get(
    "/{job_id}/progress",
    responses={
        404: {"description": "Job not found"},
    },
)
async def get_batch_progress(
    job_id: UUID,
    db: DBSession,
) -> dict:
    """Return only the progress snapshot for fast polling."""
    job = await _get_or_404(db, job_id)
    return {
        "job_id": str(job.id),
        "status": job.status,
        "progress": job.progress,
    }


# ── POST /{job_id}/cancel — cancel job ───────────────────────────────────────

@router.post(
    "/{job_id}/cancel",
    responses={
        404: {"description": "Job not found"},
        409: {"description": "Job cannot be cancelled"},
    },
)
async def cancel_batch_job(
    job_id: UUID,
    db: DBSession,
) -> dict:
    """Cancel a pending or running batch job."""
    job = await _get_or_404(db, job_id)
    if job.status not in {"pending", "running"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel job with status '{job.status}'",
        )
    job.status = "cancelled"
    await db.commit()
    await db.refresh(job)
    logger.info("BatchJob cancelled: %s", job.id)
    return _serialize(job)


# ── DELETE /{job_id} — delete job ─────────────────────────────────────────────

@router.delete(
    "/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"description": "Job not found"},
        409: {"description": "Cannot delete a running job"},
    },
)
async def delete_batch_job(
    job_id: UUID,
    db: DBSession,
) -> None:
    """Delete a batch job (only when not running)."""
    job = await _get_or_404(db, job_id)
    if job.status == "running":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a running job — cancel it first",
        )
    await db.delete(job)
    await db.commit()
    logger.info("BatchJob deleted: %s", job_id)


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_or_404(db: AsyncSession, job_id: UUID) -> BatchJob:
    result = await db.execute(select(BatchJob).where(BatchJob.id == job_id))
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch job {job_id} not found",
        )
    return job


def _serialize(job: BatchJob) -> dict:
    return {
        "id": str(job.id),
        "koc_id": str(job.koc_id) if job.koc_id else None,
        "name": job.name,
        "job_type": job.job_type,
        "status": job.status,
        "input_config": job.input_config,
        "progress": job.progress,
        "result": job.result,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
    }
