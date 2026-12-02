"""نقطه ورود Celery. موتور برنامه‌ریزی (فاز ۴) به‌صورت Job در این صف اجرا می‌شود."""

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "pps",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.planning"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone=settings.timezone,
    enable_utc=True,
    task_track_started=True,
    result_expires=60 * 60 * 24,
    broker_connection_retry_on_startup=True,
)
