"""
FastAPI router for Affiliate Campaign Video Pipeline (Phase 9).

Prefix: /campaigns
Tags:   Affiliate Campaigns
"""

import logging
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.koc_studio.models.schemas import CampaignResponse, CampaignScenePlan, CreateCampaignRequest
from app.koc_studio.models.campaign import AffiliateCampaign
from app.koc_studio.services import (
    campaign_planner_service,
    campaign_audio_service,
    campaign_renderer,
    product_ingestion_service,
    scene_prompt_service,
)
from app.koc_studio.workers import campaign_flow_worker, grok_worker
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

logger = logging.getLogger("campaign_router")

router = APIRouter(prefix="/campaigns", tags=["Affiliate Campaigns"])

DBSession = Annotated[AsyncSession, Depends(get_db)]


# ── POST / — create campaign ─────────────────────────────────────────────────

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"description": "Validation error"},
        404: {"description": "KOC not found"},
    },
)
async def create_campaign(
    body: CreateCampaignRequest,
    db: DBSession,
) -> CampaignResponse:
    """Create a new affiliate campaign linked to a KOC profile."""
    from sqlalchemy import select
    from app.koc_studio.models.koc_profile import KOCProfile

    koc = (
        await db.execute(select(KOCProfile).where(KOCProfile.id == body.koc_id))
    ).scalar_one_or_none()
    if koc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"KOC {body.koc_id} not found",
        )

    campaign = AffiliateCampaign(
        koc_id=body.koc_id,
        product_name=body.product_name,
        product_url=body.product_url,
        platform=body.platform,
        duration_seconds=body.duration_seconds,
        campaign_goal=body.campaign_goal,
        style_hint=body.style_hint,
    )
    db.add(campaign)
    await db.commit()
    await db.refresh(campaign)
    logger.info("Campaign created: %s for KOC %s", campaign.id, campaign.koc_id)
    return CampaignResponse.model_validate(campaign)


# ── POST /{campaign_id}/upload-product-image ─────────────────────────────────

@router.post(
    "/{campaign_id}/upload-product-image",
    responses={
        400: {"description": "Invalid image type"},
        404: {"description": "Campaign not found"},
    },
)
async def upload_product_image(
    campaign_id: UUID,
    db: DBSession,
    file: Annotated[UploadFile, File(description="Product image (JPEG/PNG/WebP)")],
) -> dict:
    """Upload a product image for the campaign."""
    campaign = await _get_campaign_or_404(db, campaign_id)

    try:
        saved_path = await product_ingestion_service.save_uploaded_product_image(
            file=file, campaign_id=campaign_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    campaign.product_image_path = str(saved_path)
    await db.commit()
    return {"product_image_path": str(saved_path)}


# ── POST /{campaign_id}/ingest-product ───────────────────────────────────────

@router.post(
    "/{campaign_id}/ingest-product",
    responses={
        404: {"description": "Campaign not found"},
        422: {"description": "No URL and no uploaded image"},
    },
)
async def ingest_product(
    campaign_id: UUID,
    db: DBSession,
) -> dict:
    """
    Extract product info from the campaign product_url (Playwright) and/or
    create product_master.png from the uploaded image.
    """
    campaign = await _get_campaign_or_404(db, campaign_id)

    product_info_dict = {}

    if campaign.product_url:
        info = await product_ingestion_service.ingest_product_url(
            url=campaign.product_url, campaign_id=campaign_id
        )
        product_info_dict = info.to_dict()

    if campaign.product_image_path:
        master_path = product_ingestion_service.create_product_master(
            image_path=Path(campaign.product_image_path),
            campaign_id=campaign_id,
        )
        campaign.product_master_path = str(master_path)
        product_info_dict["product_master_path"] = str(master_path)

    if not product_info_dict:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Campaign has no product_url and no uploaded image",
        )

    campaign.product_info = product_info_dict
    flag_modified(campaign, "product_info")
    await db.commit()
    return {"product_info": product_info_dict}


# ── POST /{campaign_id}/plan-scenes ──────────────────────────────────────────

@router.post(
    "/{campaign_id}/plan-scenes",
    responses={
        404: {"description": "Campaign not found"},
        502: {"description": "Scene planning failed"},
    },
)
async def plan_scenes(
    campaign_id: UUID,
    db: DBSession,
) -> CampaignScenePlan:
    """Generate a scene-by-scene plan using Gemini."""
    await _get_campaign_or_404(db, campaign_id)
    try:
        return await campaign_planner_service.create_scene_plan(db, campaign_id)
    except campaign_planner_service.CampaignPlannerError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


# ── POST /{campaign_id}/generate-images ──────────────────────────────────────

@router.post(
    "/{campaign_id}/generate-images",
    status_code=status.HTTP_202_ACCEPTED,
    responses={404: {"description": "Campaign not found"}},
)
async def generate_images(
    campaign_id: UUID,
    db: DBSession,
) -> dict:
    """Dispatch Google Flow worker to generate scene images."""
    await _get_campaign_or_404(db, campaign_id)
    task = campaign_flow_worker.generate_scene_images_task.delay(str(campaign_id))
    return {"task_id": task.id, "status": "queued"}


# ── POST /{campaign_id}/generate-clips ───────────────────────────────────────

@router.post(
    "/{campaign_id}/generate-clips",
    status_code=status.HTTP_202_ACCEPTED,
    responses={404: {"description": "Campaign not found"}},
)
async def generate_clips(
    campaign_id: UUID,
    db: DBSession,
) -> dict:
    """Dispatch Grok worker to generate video clips from scene images."""
    await _get_campaign_or_404(db, campaign_id)
    task = grok_worker.generate_scene_clips_task.delay(str(campaign_id))
    return {"task_id": task.id, "status": "queued"}


# ── POST /{campaign_id}/generate-audio ───────────────────────────────────────

@router.post(
    "/{campaign_id}/generate-audio",
    responses={
        404: {"description": "Campaign not found"},
        502: {"description": "Audio generation failed"},
    },
)
async def generate_audio(
    campaign_id: UUID,
    db: DBSession,
) -> dict:
    """Generate voiceover and subtitle files."""
    await _get_campaign_or_404(db, campaign_id)
    try:
        voiceover_path = await campaign_audio_service.generate_campaign_voiceover(
            db, campaign_id
        )
        subtitle_path = await campaign_audio_service.generate_campaign_subtitles(
            db, campaign_id
        )
    except campaign_audio_service.CampaignAudioError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return {
        "voiceover_path": str(voiceover_path),
        "subtitle_path": str(subtitle_path),
    }


# ── POST /{campaign_id}/render-final ─────────────────────────────────────────

@router.post(
    "/{campaign_id}/render-final",
    responses={
        404: {"description": "Campaign not found"},
        502: {"description": "Render failed"},
    },
)
async def render_final(
    campaign_id: UUID,
    db: DBSession,
) -> dict:
    """Render the final affiliate video."""
    await _get_campaign_or_404(db, campaign_id)
    try:
        output = await campaign_renderer.render_final_video(db, campaign_id)
    except campaign_renderer.CampaignRenderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return {"final_video_path": str(output)}


# ── GET /{campaign_id}/status ─────────────────────────────────────────────────

@router.get(
    "/{campaign_id}/status",
    responses={404: {"description": "Campaign not found"}},
)
async def get_campaign_status(
    campaign_id: UUID,
    db: DBSession,
) -> CampaignResponse:
    """Return campaign status, asset paths, and render report."""
    campaign = await _get_campaign_or_404(db, campaign_id)
    return CampaignResponse.model_validate(campaign)


# ── GET /{campaign_id}/download ───────────────────────────────────────────────

@router.get(
    "/{campaign_id}/download",
    responses={
        404: {"description": "Campaign or video not found"},
    },
)
async def download_final_video(
    campaign_id: UUID,
    db: DBSession,
) -> FileResponse:
    """Download the final rendered affiliate video."""
    campaign = await _get_campaign_or_404(db, campaign_id)
    video_path_str = campaign.asset_paths.get("final_video")
    if not video_path_str:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Final video not yet rendered",
        )
    video_path = Path(video_path_str)
    if not video_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Final video file not found on disk",
        )
    return FileResponse(
        path=str(video_path),
        media_type="video/mp4",
        filename=f"campaign_{campaign_id}_final.mp4",
    )


# ── Helper ────────────────────────────────────────────────────────────────────

async def _get_campaign_or_404(db: AsyncSession, campaign_id: UUID) -> AffiliateCampaign:
    result = await db.execute(
        select(AffiliateCampaign).where(AffiliateCampaign.id == campaign_id)
    )
    campaign = result.scalar_one_or_none()
    if campaign is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Campaign {campaign_id} not found",
        )
    return campaign
