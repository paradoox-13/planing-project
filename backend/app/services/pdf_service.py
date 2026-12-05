"""خروجی PDF برنامه تولید (فاز ۷) با فونت فارسی و چیدمان راست‌به‌چپ.

فایل فونت در ``app/assets/fonts`` نگهداری می‌شود تا خروجی روی هر سروری یکسان باشد.
زمان‌ها همان مقدار ذخیره‌شده در دیتابیس (UTC) هستند؛ تبدیل به منطقه زمانی محلی در
مرورگر انجام می‌شود.
"""

from __future__ import annotations

import io
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import arabic_reshaper
from bidi.algorithm import get_display
from fastapi import HTTPException
from jdatetime import date as jdate
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Machine, Product
from app.models.enums import OperationStatus, PlanStatus
from app.models.orders import ProductionOrder
from app.models.planning import ProductionPlan, ScheduledOperation
from app.production.calendar import as_utc
from app.repositories.base import display_label

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
FONT_NAME = "Vazirmatn"
FONT_BOLD = "Vazirmatn-Bold"

PDF_STATUS = {
    PlanStatus.DRAFT: "پیش‌نویس",
    PlanStatus.PLANNED: "برنامه‌ریزی‌شده",
    PlanStatus.APPROVED: "تأییدشده",
    PlanStatus.RELEASED: "ابلاغ‌شده",
    PlanStatus.IN_PROGRESS: "در حال اجرا",
    PlanStatus.PARTIALLY_COMPLETED: "تکمیل جزئی",
    PlanStatus.COMPLETED: "تکمیل‌شده",
    PlanStatus.CANCELLED: "لغو‌شده",
    PlanStatus.BLOCKED: "متوقف",
}

PDF_OPERATION_STATUS = {
    OperationStatus.PLANNED: "برنامه‌ریزی‌شده",
    OperationStatus.RELEASED: "ابلاغ‌شده",
    OperationStatus.IN_PROGRESS: "در حال اجرا",
    OperationStatus.PAUSED: "توقف موقت",
    OperationStatus.COMPLETED: "تکمیل‌شده",
    OperationStatus.BLOCKED: "متوقف",
    OperationStatus.CANCELLED: "لغو‌شده",
}

PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_fonts_ready = False


def _ensure_fonts() -> None:
    global _fonts_ready
    if _fonts_ready:
        return
    regular = FONT_DIR / "Vazirmatn-Regular.ttf"
    bold = FONT_DIR / "Vazirmatn-Bold.ttf"
    if not regular.exists():
        raise HTTPException(
            status_code=503,
            detail="فونت فارسی برای خروجی PDF یافت نشد؛ فایل فونت را در app/assets/fonts قرار دهید.",
        )
    pdfmetrics.registerFont(TTFont(FONT_NAME, str(regular)))
    if bold.exists():
        pdfmetrics.registerFont(TTFont(FONT_BOLD, str(bold)))
    _fonts_ready = True


def _fa(value: Any) -> str:
    """شکل‌دهی فارسی (اتصال حروف) و راست‌به‌چپ‌سازی برای ReportLab."""
    text = "" if value is None else str(value)
    return get_display(arabic_reshaper.reshape(text))


def _num(value: float | int | None, digits: int = 0) -> str:
    if value is None:
        return "—"
    formatted = f"{float(value):,.{digits}f}".replace(",", "٬").replace(".", "٫")
    return formatted.translate(PERSIAN_DIGITS)


def _jalali(value: datetime | None, with_time: bool = True) -> str:
    if value is None:
        return "—"
    moment = as_utc(value)
    day = jdate.fromgregorian(date=moment.date())
    text = f"{day.year:04d}/{day.month:02d}/{day.day:02d}".translate(PERSIAN_DIGITS)
    if with_time:
        text += f" {moment.hour:02d}:{moment.minute:02d}".translate(PERSIAN_DIGITS)
    return text


class PdfService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def plan_pdf(self, plan_id: uuid.UUID) -> tuple[bytes, str]:
        _ensure_fonts()
        plan = self.session.get(ProductionPlan, plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail="نسخه برنامه یافت نشد.")
        operations = list(
            self.session.scalars(
                select(ScheduledOperation)
                .where(ScheduledOperation.plan_id == plan.id)
                .order_by(ScheduledOperation.start_at, ScheduledOperation.sequence)
            )
        )

        body_style = ParagraphStyle(
            "body",
            fontName=FONT_NAME,
            fontSize=8,
            leading=11,
            alignment=2,
            wordWrap="RTL",
        )
        head_style = ParagraphStyle(
            "head",
            fontName=FONT_BOLD if _fonts_ready else FONT_NAME,
            fontSize=8,
            leading=11,
            alignment=2,
            textColor=colors.white,
            wordWrap="RTL",
        )
        title_style = ParagraphStyle(
            "title",
            fontName=FONT_BOLD if _fonts_ready else FONT_NAME,
            fontSize=15,
            leading=22,
            alignment=2,
            spaceAfter=2,
        )
        subtitle_style = ParagraphStyle(
            "subtitle",
            fontName=FONT_NAME,
            fontSize=9,
            leading=14,
            alignment=2,
            textColor=colors.HexColor("#4b5563"),
        )

        def cell(text: Any, style: ParagraphStyle = body_style) -> Paragraph:
            return Paragraph(_fa(text), style)

        buffer = io.BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=landscape(A4),
            rightMargin=12 * mm,
            leftMargin=12 * mm,
            topMargin=12 * mm,
            bottomMargin=14 * mm,
            title=f"برنامه تولید {plan.name}",
        )

        story: list[Any] = [
            Paragraph(_fa(f"برنامه تولید {plan.name} — نسخه {plan.version}"), title_style),
            Paragraph(
                _fa(
                    f"بازه {_jalali(plan.period_start, False)} تا {_jalali(plan.period_end, False)}"
                    f" | وضعیت: {PDF_STATUS.get(plan.status, plan.status.value)}"
                    f" | موتور زمان‌بندی: {plan.solver_status or '—'}"
                ),
                subtitle_style,
            ),
            Spacer(1, 4 * mm),
        ]

        summary_rows = [
            [cell("تعداد عملیات"), cell(str(plan.scheduled_count))],
            [cell("سفارش‌های جای‌نگرفته"), cell(str(plan.unscheduled_count))],
            [cell("جمع زمان تعویض (دقیقه)"), cell(_num(plan.total_setup_minutes))],
            [cell("تعداد تعویض"), cell(str(plan.setup_count))],
        ]
        summary = Table(summary_rows, colWidths=[45 * mm, 45 * mm], hAlign="RIGHT")
        summary.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), FONT_NAME),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d1d5db")),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f4f6")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.extend([summary, Spacer(1, 5 * mm)])

        headers = [
            "ردیف",
            "کد سفارش",
            "محصول",
            "دستگاه",
            "مقدار",
            "تولیدشده",
            "شروع",
            "پایان",
            "تعویض",
            "وضعیت",
            "قطعی",
        ]
        rows: list[list[Any]] = [[cell(header, head_style) for header in headers]]
        for index, operation in enumerate(operations, start=1):
            order = (
                self.session.get(ProductionOrder, operation.order_id)
                if operation.order_id
                else None
            )
            machine = (
                self.session.get(Machine, operation.machine_id) if operation.machine_id else None
            )
            rows.append(
                [
                    cell(_num(index)),
                    cell(order.order_code if order else "—"),
                    cell(display_label(self.session.get(Product, operation.product_id))),
                    cell(display_label(machine) if machine else "—"),
                    cell(_num(operation.quantity, 0)),
                    cell(_num(operation.produced_quantity, 0)),
                    cell(_jalali(operation.start_at)),
                    cell(_jalali(operation.end_at)),
                    cell(_num(operation.setup_minutes)),
                    cell(PDF_OPERATION_STATUS.get(operation.status, operation.status.value)),
                    cell("بله" if operation.is_locked else "خیر"),
                ]
            )

        table = Table(
            rows,
            repeatRows=1,
            hAlign="CENTER",
            colWidths=[
                12 * mm,
                24 * mm,
                42 * mm,
                30 * mm,
                20 * mm,
                20 * mm,
                27 * mm,
                27 * mm,
                16 * mm,
                22 * mm,
                14 * mm,
            ],
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4e78")),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ]
            )
        )
        story.append(table)

        if plan.notes:
            story.extend(
                [
                    Spacer(1, 4 * mm),
                    Paragraph(_fa("یادداشت برنامه:"), subtitle_style),
                    Paragraph(_fa(plan.notes.replace("\n", " — ")), body_style),
                ]
            )

        def _page(canvas, doc) -> None:  # type: ignore[no-untyped-def]
            canvas.saveState()
            canvas.setFont(FONT_NAME, 7)
            canvas.setFillColor(colors.HexColor("#6b7280"))
            canvas.drawCentredString(
                landscape(A4)[0] / 2, 8 * mm, _fa(f"صفحه {doc.page}")
            )
            canvas.restoreState()

        document.build(story, onFirstPage=_page, onLaterPages=_page)
        filename = f"plan-{plan.name}-v{plan.version}.pdf"
        return buffer.getvalue(), filename
