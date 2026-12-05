"""گزارش‌های مدیریتی، شاخص‌ها و خروجی اکسل (فاز ۷)."""

from __future__ import annotations

import io
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.catalog import Machine, Product
from app.models.enums import OrderStatus, PlanStatus
from app.models.execution import ProductionActual
from app.models.maintenance import MaintenanceEvent
from app.models.orders import ProductionOrder
from app.models.planning import ProductionPlan, ScheduledOperation
from app.production.calendar import as_utc
from app.repositories.base import display_label
from app.services.capacity_service import CapacityService

UTC = timezone.utc
HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(color="FFFFFF", bold=True)


def _period(start: date | None, end: date | None) -> tuple[date, date]:
    if start is None and end is None:
        today = date.today()
        return today - timedelta(days=30), today
    if start is None or end is None:
        raise HTTPException(status_code=422, detail="برای گزارش، شروع و پایان بازه هر دو لازم است.")
    if end < start:
        raise HTTPException(status_code=422, detail="پایان بازه گزارش نمی‌تواند پیش از شروع باشد.")
    return start, end


def _at(day: date, end: bool = False) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=UTC) + (
        timedelta(days=1) if end else timedelta()
    )


def _sheet(wb: Workbook, title: str, headers: list[str], rows: list[list[Any]]) -> None:
    sheet = wb.create_sheet(title=title)
    sheet.sheet_view.rightToLeft = True
    sheet.append(headers)
    for cell in sheet[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for row in rows:
        sheet.append(row)
    for column in sheet.columns:
        width = max((len(str(cell.value)) if cell.value is not None else 0) for cell in column)
        sheet.column_dimensions[column[0].column_letter].width = min(max(width + 4, 12), 50)
    sheet.freeze_panes = "A2"


class ReportsService:
    def __init__(self, session: Session) -> None:
        self.session = session

    # ------------------------------------------------------------- شاخص‌ها
    def kpis(self, start: date | None = None, end: date | None = None) -> dict[str, Any]:
        start, end = _period(start, end)
        start_at, end_at = _at(start), _at(end, end=True)

        produced = self.session.scalar(
            select(func.coalesce(func.sum(ProductionActual.good_quantity), 0)).where(
                ProductionActual.started_at >= start_at,
                ProductionActual.started_at < end_at,
            )
        ) or Decimal("0")
        scrap = self.session.scalar(
            select(func.coalesce(func.sum(ProductionActual.scrap_quantity), 0)).where(
                ProductionActual.started_at >= start_at,
                ProductionActual.started_at < end_at,
            )
        ) or Decimal("0")
        planned = self.session.scalar(
            select(func.coalesce(func.sum(ScheduledOperation.quantity), 0)).where(
                ScheduledOperation.start_at >= start_at,
                ScheduledOperation.start_at < end_at,
                ScheduledOperation.plan_id.in_(
                    select(ProductionPlan.id).where(
                        ProductionPlan.status != PlanStatus.DRAFT
                    )
                ),
            )
        ) or Decimal("0")
        maintenance_minutes = 0.0
        events = self.session.scalars(
            select(MaintenanceEvent).where(
                MaintenanceEvent.starts_at < end_at,
                (MaintenanceEvent.ends_at.is_(None))
                | (MaintenanceEvent.ends_at > start_at),
            )
        )
        for event in events:
            event_start = max(as_utc(event.starts_at), start_at)
            event_end = min(as_utc(event.ends_at or event.estimated_end_at or end_at), end_at)
            if event_end > event_start:
                maintenance_minutes += (event_end - event_start).total_seconds() / 60

        try:
            capacity = CapacityService(self.session).overview(start=start, end=end)
            available_hours = capacity["summary"]["available_hours"]
            calendar_hours = (
                capacity["parameters"]["shift_minutes_total"]
                * max(capacity["summary"]["machines"], 1)
                / 60
            )
        except HTTPException:
            available_hours = 0.0
            calendar_hours = 0.0

        good = float(produced)
        scrap_value = float(scrap)
        planned_value = float(planned)
        quality_ratio = good / (good + scrap_value) if (good + scrap_value) > 0 else 0.0
        performance_ratio = min(good / planned_value, 1.0) if planned_value > 0 else 0.0
        availability_ratio = (
            max(0.0, 1 - (maintenance_minutes / 60) / calendar_hours) if calendar_hours > 0 else 0.0
        )
        oee = availability_ratio * performance_ratio * quality_ratio

        daily_rows = self.session.execute(
            select(
                func.date(ProductionActual.started_at),
                func.coalesce(func.sum(ProductionActual.good_quantity), 0),
                func.coalesce(func.sum(ProductionActual.scrap_quantity), 0),
            )
            .where(
                ProductionActual.started_at >= start_at,
                ProductionActual.started_at < end_at,
            )
            .group_by(func.date(ProductionActual.started_at))
            .order_by(func.date(ProductionActual.started_at))
        ).all()
        daily = [
            {"date": str(day), "good": float(good_value), "scrap": float(scrap_row)}
            for day, good_value, scrap_row in daily_rows
        ]

        orders = list(
            self.session.scalars(
                select(ProductionOrder).where(
                    ProductionOrder.status == OrderStatus.ACTIVE,
                    ProductionOrder.deleted_at.is_(None),
                    ProductionOrder.due_date.is_not(None),
                    ProductionOrder.due_date >= start,
                    ProductionOrder.due_date <= end,
                )
            )
        )
        produced_by_order = dict(
            self.session.execute(
                select(
                    ProductionActual.order_id,
                    func.coalesce(func.sum(ProductionActual.good_quantity), 0),
                )
                .where(ProductionActual.order_id.is_not(None))
                .group_by(ProductionActual.order_id)
            ).all()
        )
        on_time = 0
        late = 0
        for order in orders:
            done = float(produced_by_order.get(order.id, Decimal("0")))
            if done >= float(order.quantity):
                on_time += 1
            else:
                late += 1
        otif = on_time / len(orders) if orders else 0.0

        by_product = self.session.execute(
            select(
                ProductionActual.product_id,
                func.coalesce(func.sum(ProductionActual.good_quantity), 0),
                func.coalesce(func.sum(ProductionActual.scrap_quantity), 0),
            )
            .where(
                ProductionActual.started_at >= start_at,
                ProductionActual.started_at < end_at,
            )
            .group_by(ProductionActual.product_id)
        ).all()
        products = []
        for product_id, good_value, scrap_row in by_product:
            product = self.session.get(Product, product_id)
            products.append(
                {
                    "product_id": str(product_id),
                    "product_label": display_label(product),
                    "good": float(good_value),
                    "scrap": float(scrap_row),
                }
            )
        products.sort(key=lambda item: item["good"], reverse=True)

        return {
            "period": {"start": start.isoformat(), "end": end.isoformat()},
            "kpis": {
                "produced_quantity": good,
                "scrap_quantity": scrap_value,
                "planned_quantity": planned_value,
                "scrap_ratio": round(scrap_value / (good + scrap_value), 4)
                if (good + scrap_value) > 0
                else 0.0,
                "quality_ratio": round(quality_ratio, 4),
                "performance_ratio": round(performance_ratio, 4),
                "availability_ratio": round(availability_ratio, 4),
                "oee": round(oee, 4),
                "otif": round(otif, 4),
                "on_time_orders": on_time,
                "late_orders": late,
                "maintenance_hours": round(maintenance_minutes / 60, 2),
                "available_hours": available_hours,
            },
            "daily": daily,
            "products": products,
        }

    # ------------------------------------------------------------- خروجی اکسل
    def plan_workbook(self, plan_id: uuid.UUID) -> tuple[bytes, str]:
        plan = self.session.get(ProductionPlan, plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail="نسخه برنامه یافت نشد.")
        operations = list(
            self.session.scalars(
                select(ScheduledOperation)
                .where(ScheduledOperation.plan_id == plan.id)
                .order_by(ScheduledOperation.start_at)
            )
        )
        rows = [
            [
                operation.sequence,
                operation.order_id and self.session.get(ProductionOrder, operation.order_id).order_code,
                display_label(self.session.get(Product, operation.product_id)),
                display_label(
                    self.session.get(Machine, operation.machine_id)
                    if operation.machine_id
                    else None
                ),
                float(operation.quantity),
                float(operation.produced_quantity),
                operation.start_at.isoformat() if operation.start_at else None,
                operation.end_at.isoformat() if operation.end_at else None,
                operation.setup_minutes,
                operation.status.value,
                "بله" if operation.is_locked else "خیر",
            ]
            for operation in operations
        ]
        wb = Workbook()
        wb.remove(wb.active)
        _sheet(
            wb,
            "عملیات برنامه",
            [
                "ردیف",
                "کد سفارش",
                "محصول",
                "دستگاه",
                "مقدار",
                "تولیدشده",
                "شروع",
                "پایان",
                "تعویض (دقیقه)",
                "وضعیت",
                "قفل‌شده",
            ],
            rows,
        )
        _sheet(
            wb,
            "خلاصه برنامه",
            ["شاخص", "مقدار"],
            [
                ["نام برنامه", plan.name],
                ["نسخه", plan.version],
                ["وضعیت", plan.status.value],
                ["شروع بازه", plan.period_start.isoformat()],
                ["پایان بازه", plan.period_end.isoformat()],
                ["تعداد عملیات", plan.scheduled_count],
                ["سفارش‌های جای‌نگرفته", plan.unscheduled_count],
                ["جمع زمان تعویض (دقیقه)", plan.total_setup_minutes],
                ["موتور", plan.solver_status],
            ],
        )
        buffer = io.BytesIO()
        wb.save(buffer)
        return buffer.getvalue(), f"plan-{plan.name}-v{plan.version}.xlsx"

    def actuals_workbook(self, start: date | None, end: date | None) -> tuple[bytes, str]:
        start, end = _period(start, end)
        start_at, end_at = _at(start), _at(end, end=True)
        actuals = list(
            self.session.scalars(
                select(ProductionActual)
                .where(
                    ProductionActual.started_at >= start_at,
                    ProductionActual.started_at < end_at,
                )
                .order_by(ProductionActual.started_at)
            )
        )
        rows = [
            [
                actual.started_at.isoformat() if actual.started_at else None,
                actual.ended_at.isoformat() if actual.ended_at else None,
                actual.order_id
                and self.session.get(ProductionOrder, actual.order_id).order_code,
                display_label(self.session.get(Product, actual.product_id)),
                display_label(
                    self.session.get(Machine, actual.machine_id)
                    if actual.machine_id
                    else None
                ),
                float(actual.good_quantity),
                float(actual.scrap_quantity),
                float(actual.compound_used_quantity),
                actual.operator_name,
                actual.downtime_reason,
            ]
            for actual in actuals
        ]
        wb = Workbook()
        wb.remove(wb.active)
        _sheet(
            wb,
            "ثبت تولید",
            [
                "شروع",
                "پایان",
                "کد سفارش",
                "محصول",
                "دستگاه",
                "سالم",
                "ضایعات",
                "کامپاند مصرفی",
                "اپراتور",
                "علت توقف",
            ],
            rows,
        )
        buffer = io.BytesIO()
        wb.save(buffer)
        return buffer.getvalue(), f"actuals-{start.isoformat()}-{end.isoformat()}.xlsx"
