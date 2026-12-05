"""ظرفیت واقعی تولید (فاز ۴)."""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.services.capacity_service import CapacityService

router = APIRouter(prefix="/capacity", tags=["capacity"])


@router.get("/actual")
def get_actual_capacity(
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    line_id: UUID | None = Query(default=None),
    session: Session = Depends(get_session),
) -> dict:
    """ظرفیت واقعی هر دستگاه و هر محصول در بازه، با کسر تعمیرات و کمبود نیرو."""
    return CapacityService(session).overview(start=start, end=end, line_id=line_id)
