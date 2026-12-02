from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import __version__
from app.core.config import settings
from app.core.db import get_session
from app.schemas.dashboard import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        app_env=settings.app_env,
        demo_mode=settings.demo_mode,
        version=__version__,
    )


@router.get("/health/ready")
def readiness(session: Session = Depends(get_session)) -> dict[str, str]:
    """بررسی آمادگی: اتصال دیتابیس باید برقرار باشد."""
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:  # pragma: no cover - وابسته به محیط
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="اتصال به دیتابیس برقرار نیست",
        ) from exc
    return {"status": "ready", "database": "ok"}
