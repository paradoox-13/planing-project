"""گزارش‌ها، شاخص‌های OEE/OTIF و خروجی اکسل (فاز ۷)."""

from datetime import date
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.services.pdf_service import PdfService
from app.services.reports_service import ReportsService

router = APIRouter(prefix="/reports", tags=["reports"])

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PDF = "application/pdf"


def _attachment(content: bytes, filename: str, media_type: str = XLSX) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
        },
    )


@router.get("/kpis")
def get_kpis(
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    session: Session = Depends(get_session),
) -> dict:
    return ReportsService(session).kpis(start, end)


@router.get("/export/plan/{plan_id}")
def export_plan(plan_id: UUID, session: Session = Depends(get_session)) -> Response:
    content, filename = ReportsService(session).plan_workbook(plan_id)
    return _attachment(content, filename)


@router.get("/export/plan/{plan_id}/pdf")
def export_plan_pdf(plan_id: UUID, session: Session = Depends(get_session)) -> Response:
    content, filename = PdfService(session).plan_pdf(plan_id)
    return _attachment(content, filename, PDF)


@router.get("/export/actuals")
def export_actuals(
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    session: Session = Depends(get_session),
) -> Response:
    content, filename = ReportsService(session).actuals_workbook(start, end)
    return _attachment(content, filename)
