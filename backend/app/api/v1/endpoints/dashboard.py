from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.schemas.dashboard import DashboardOverview, FilterOptions
from app.services.dashboard_service import DashboardFilters, DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/filter-options", response_model=FilterOptions)
def get_filter_options(session: Session = Depends(get_session)) -> FilterOptions:
    """گزینه‌های فیلتر مستقل از فیلتر فعال؛ تا انتخاب کاربر گزینه‌های خودش را از دست ندهد."""
    return DashboardService(session).get_filter_options()


@router.get("/overview", response_model=DashboardOverview)
def get_overview(
    date_from: date | None = Query(default=None, description="شروع بازه (میلادی، ISO)"),
    date_to: date | None = Query(default=None, description="پایان بازه (میلادی، ISO)"),
    line_code: str | None = Query(default=None),
    machine_code: str | None = Query(default=None),
    shift: str | None = Query(default=None),
    session: Session = Depends(get_session),
) -> DashboardOverview:
    filters = DashboardFilters(
        date_from=date_from,
        date_to=date_to,
        line_code=line_code,
        machine_code=machine_code,
        shift=shift,
    )
    return DashboardService(session).get_overview(filters)
