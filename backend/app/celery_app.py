from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "koc_studio",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Ho_Chi_Minh",
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,  # Critical: Playwright tasks are slow/long-running
    task_routes={
        "app.koc_studio.workers.google_labs_worker.*": {"queue": "playwright"},
        "app.koc_studio.workers.grok_worker.*": {"queue": "playwright"},
        "app.koc_studio.workers.*": {"queue": "default"},
    },
)

celery_app.autodiscover_tasks(["app.koc_studio.workers"])
