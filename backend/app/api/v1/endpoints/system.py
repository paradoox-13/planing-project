"""وضعیت داده و مدیریت داده نمونه.

دو حالت کاری پشتیبانی می‌شود:
* **داده نمونه**: بارگذاری مجموعه کامل داده نمونه روی پایگاه داده خالی.
* **داده واقعی**: پاک‌سازی داده نمونه و شروع از پایگاه داده خالی و ورود دستی/اکسل.

داده نمونه و داده واقعی با هم مخلوط نمی‌شوند؛ اگر رکورد واقعی وجود داشته باشد،
بارگذاری نمونه انجام نمی‌شود تا داده کاربر از دست نرود.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_session
from app.demo.seed import count_real_rows, count_sample_rows, purge, seed
from app.services.base_data_service import BaseDataService

router = APIRouter(prefix="/system", tags=["system"])


def _guard_sample_data() -> None:
    if settings.is_production:
        raise HTTPException(
            status_code=403,
            detail="در محیط production بارگذاری یا پاک‌سازی داده نمونه مجاز نیست.",
        )
    if not settings.sample_data:
        raise HTTPException(
            status_code=403,
            detail="SAMPLE_DATA غیرفعال است. برای فعال‌سازی مقدار SAMPLE_DATA=true را بگذارید.",
        )


@router.get("/mode")
def get_mode(session: Session = Depends(get_session)) -> dict:
    real = count_real_rows()
    sample = count_sample_rows()

    if real and sample:
        data_source = "mixed"
    elif real:
        data_source = "live"
    elif sample:
        data_source = "sample"
    else:
        data_source = "empty"

    return {
        "app_env": settings.app_env,
        "demo_mode": settings.demo_mode,
        "sample_data_allowed": settings.sample_data and not settings.is_production,
        "data_source": data_source,
        "real_rows": real,
        "sample_rows": sample,
        "resources": BaseDataService(session).summary(),
    }


@router.post("/sample-data/load")
def load_sample_data() -> dict:
    _guard_sample_data()
    try:
        counts = seed()
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    return {
        "loaded": True,
        "counts": counts,
        "total_rows": sum(counts.values()),
    }


@router.post("/sample-data/purge")
def purge_sample_data() -> dict:
    _guard_sample_data()
    try:
        removed = purge()
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    return {"purged": True, "removed_rows": removed}
