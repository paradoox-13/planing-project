"""Job برنامه‌ریزی تولید.

پیاده‌سازی واقعی موتور CP-SAT در فاز ۴ اضافه می‌شود. این ماژول فقط قرارداد Job را
مشخص می‌کند تا API و Frontend از ابتدا بر اساس وضعیت Job کار کنند.
"""

import logging
import time

from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="planning.run_planning_job", bind=True)
def run_planning_job(self, job_id: str, time_limit_seconds: int = 60) -> dict[str, str]:
    logger.info("درخواست برنامه‌ریزی Job=%s با محدودیت %s ثانیه", job_id, time_limit_seconds)
    started = time.monotonic()
    # TODO(فاز ۴): بارگذاری داده، ساخت مدل CP-SAT، حل و ذخیره نتیجه.
    return {
        "job_id": job_id,
        "status": "pending_engine",
        "message": "موتور برنامه‌ریزی هنوز پیاده‌سازی نشده است (فاز ۴).",
        "elapsed": f"{time.monotonic() - started:.3f}",
    }
