from uuid import UUID
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.koc_studio.services.koc_service import KOCService
from app.koc_studio.models.schemas import (
    KOCProfileCreate,
    KOCProfileUpdate,
    KOCProfileResponse,
    ReadinessCheckResponse
)

router = APIRouter(prefix="/kocs", tags=["KOC Studio"])

@router.post(
    "/",
    response_model=KOCProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new KOC profile"
)
async def create_koc(data: KOCProfileCreate, db: AsyncSession = Depends(get_db)):
    try:
        koc = await KOCService.create_koc(db, data)
        # Convert ORM to response schema
        response_content = KOCProfileResponse.model_validate(koc)
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content=response_content.model_dump(mode="json"),
            headers={"Location": f"/api/v1/kocs/{koc.id}"}
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while creating KOC profile: {str(e)}"
        )

@router.get(
    "/",
    response_model=List[KOCProfileResponse],
    summary="List KOC profiles"
)
async def list_kocs(
    skip: int = 0,
    limit: int = 20,
    db: AsyncSession = Depends(get_db)
):
    try:
        kocs = await KOCService.list_kocs(db, skip=skip, limit=limit)
        return kocs
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while listing KOC profiles: {str(e)}"
        )

@router.get(
    "/{koc_id}",
    response_model=KOCProfileResponse,
    summary="Get a KOC profile by ID"
)
async def get_koc(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        koc = await KOCService.get_koc_or_404(db, koc_id)
        return koc
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while fetching KOC profile: {str(e)}"
        )

@router.patch(
    "/{koc_id}",
    response_model=KOCProfileResponse,
    summary="Update a KOC profile"
)
async def update_koc(
    koc_id: UUID,
    data: KOCProfileUpdate,
    db: AsyncSession = Depends(get_db)
):
    try:
        koc = await KOCService.update_koc(db, koc_id, data)
        return koc
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while updating KOC profile: {str(e)}"
        )

@router.delete(
    "/{koc_id}",
    summary="Delete a KOC profile"
)
async def delete_koc(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        deleted = await KOCService.delete_koc(db, koc_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"KOC profile with ID {koc_id} not found"
            )
        return {"message": "KOC deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while deleting KOC profile: {str(e)}"
        )

@router.get(
    "/{koc_id}/readiness-check",
    response_model=ReadinessCheckResponse,
    summary="Run readiness checks on KOC profile and assets"
)
async def readiness_check(koc_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        result = await KOCService.check_readiness(db, koc_id)
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred during readiness check: {str(e)}"
        )
