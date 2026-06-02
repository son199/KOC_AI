from fastapi import APIRouter
from app.koc_studio.api.v1.koc_router import router as koc_router
from app.koc_studio.api.v1.visual_router import router as visual_router
from app.koc_studio.api.v1.voice_router import router as voice_router
from app.koc_studio.api.v1.sales_brain_router import router as sales_brain_router
from app.koc_studio.api.v1.script_router import router as script_router
from app.koc_studio.api.v1.compliance_router import router as compliance_router
from app.koc_studio.api.v1.video_router import router as video_router
from app.koc_studio.api.v1.package_router import router as package_router
from app.koc_studio.api.v1.campaign_router import router as campaign_router
from app.koc_studio.api.v1.batch_router import router as batch_router
from app.koc_studio.api.v1.qa_router import router as qa_router
from app.koc_studio.api.v1.analytics_router import router as analytics_router

api_router = APIRouter()
api_router.include_router(koc_router)
api_router.include_router(visual_router)
api_router.include_router(voice_router)
api_router.include_router(sales_brain_router)
api_router.include_router(script_router)
api_router.include_router(compliance_router)
api_router.include_router(video_router)
api_router.include_router(package_router)
api_router.include_router(campaign_router)
api_router.include_router(batch_router)
api_router.include_router(qa_router)
api_router.include_router(analytics_router)

