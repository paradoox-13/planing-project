"""ظرفیت واقعی تولید، شبیه‌سازی سناریو و توزیع بین خطوط (فاز ۴)."""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.schemas.capacity import BalanceRequest, ScenarioRequest
from app.services.balancing_service import BalancingService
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


@router.post("/scenario")
def simulate_scenario(
    payload: ScenarioRequest,
    session: Session = Depends(get_session),
) -> dict:
    """اثر تغییر شیفت اضافه، نیرو، توقف و راندمان بر ظرفیت، بدون تغییر داده."""
    return CapacityService(session).scenario(payload.model_dump())


@router.post("/balance")
def balance_lines(
    payload: BalanceRequest,
    session: Session = Depends(get_session),
) -> dict:
    """توزیع سفارش‌های باز بین خطوط با حل‌گر CP-SAT."""
    return BalancingService(session).balance(
        start=payload.start,
        end=payload.end,
        line_id=payload.line_id,
        time_limit_seconds=payload.time_limit_seconds,
    )
