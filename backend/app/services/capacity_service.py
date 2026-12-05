"""محاسبه ظرفیت واقعی تولید (فاز ۴).

ظرفیت واقعی = زمان کاری تقویم × محدودیت نیروی انسانی − توقفات تعمیرات، و سپس
تبدیل آن به تعداد قطعه با پارامترهای واقعی قابلیت تولید (حفره، زمان سیکل،
ضریب عملکرد، راندمان و نرخ ضایعات). هیچ عددی در کد ثابت نیست.

هر شیفت می‌تواند مخصوص یک خط باشد؛ شیفت بدون خط، مشترک همه خطوط است. بنابراین
ظرفیت هر دستگاه از تقویم شیفت‌های خط خودش محاسبه می‌شود و شیفت‌های هم‌پوشانِ خطوط
مختلف دیگر زمان کاری یک دستگاه را چند بار حساب نمی‌کنند.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_FLOOR, Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Machine, Mold, ProductionCapability, ProductionLine
from app.models.enums import MachineStatus, MaintenanceStatus
from app.models.inventory import WorkCalendar
from app.models.maintenance import MaintenanceEvent
from app.models.workforce import OperatorAvailability, ShiftDefinition
from app.production.calendar import (
    ShiftPattern,
    WorkingBlock,
    WorkingCalendar,
    as_utc,
    build_blocks,
    merge_blocks,
    overlap_minutes,
)

UTC = timezone.utc

USABLE_STATUSES = {
    MachineStatus.READY,
    MachineStatus.RUNNING,
    MachineStatus.RESERVED,
    MachineStatus.SCHEDULED_SERVICE,
}

CLOSED_MAINTENANCE = {MaintenanceStatus.DONE, MaintenanceStatus.CANCELLED}


@dataclass(frozen=True)
class Period:
    start: date
    end: date

    @property
    def start_at(self) -> datetime:
        return datetime(self.start.year, self.start.month, self.start.day, tzinfo=UTC)

    @property
    def end_at(self) -> datetime:
        # پایان روز آخر (بازه بسته)
        return datetime(self.end.year, self.end.month, self.end.day, tzinfo=UTC) + timedelta(days=1)

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1


@dataclass
class LineCalendar:
    """تقویم کاری یک خط (یا شیفت‌های مشترک کارخانه با line_id خالی)."""

    line_id: uuid.UUID | None
    shifts: list[ShiftDefinition]
    blocks: list[WorkingBlock]
    minutes: float
    average_minutes: float
    operator_minutes: float
    shift_count: int


def _parse_period(start: date | None, end: date | None) -> Period:
    if start is None and end is None:
        today = date.today()
        return Period(start=today, end=today + timedelta(days=6))
    if start is None or end is None:
        raise HTTPException(status_code=422, detail="برای بازه ظرفیت، شروع و پایان هر دو لازم است.")
    if end < start:
        raise HTTPException(status_code=422, detail="پایان بازه نمی‌تواند پیش از شروع آن باشد.")
    if (end - start).days > 366:
        raise HTTPException(status_code=422, detail="بازه ظرفیت حداکثر یک سال است.")
    return Period(start=start, end=end)


class CapacityService:
    def __init__(self, session: Session) -> None:
        self.session = session

    # ------------------------------------------------------------- ورودی‌ها
    def _shifts(self) -> list[ShiftDefinition]:
        return list(
            self.session.scalars(
                select(ShiftDefinition)
                .where(
                    ShiftDefinition.is_active.is_(True),
                    ShiftDefinition.deleted_at.is_(None),
                )
                .order_by(ShiftDefinition.start_time)
            )
        )

    def _working_days(self, period: Period) -> dict[date, bool]:
        rows = self.session.scalars(
            select(WorkCalendar).where(
                WorkCalendar.work_date >= period.start,
                WorkCalendar.work_date <= period.end,
            )
        )
        return {row.work_date: row.is_working_day for row in rows}

    @staticmethod
    def _pattern(shift: ShiftDefinition) -> ShiftPattern:
        return ShiftPattern(
            start_time=shift.start_time,
            end_time=shift.end_time,
            break_minutes=shift.break_minutes,
            working_days=shift.working_days,
        )

    def _maintenance_windows(
        self, period: Period, *, machine_ids: list[uuid.UUID], mold_ids: list[uuid.UUID]
    ) -> tuple[dict[uuid.UUID, list[tuple[datetime, datetime]]], dict[uuid.UUID, list[tuple[datetime, datetime]]]]:
        by_machine: dict[uuid.UUID, list[tuple[datetime, datetime]]] = defaultdict(list)
        by_mold: dict[uuid.UUID, list[tuple[datetime, datetime]]] = defaultdict(list)
        if not machine_ids and not mold_ids:
            return by_machine, by_mold

        rows = self.session.scalars(
            select(MaintenanceEvent).where(
                MaintenanceEvent.status.not_in(list(CLOSED_MAINTENANCE))
            )
        )
        for row in rows:
            start = as_utc(row.starts_at)
            end = as_utc(row.ends_at or row.estimated_end_at or period.end_at)
            if end <= start:
                continue
            if end <= period.start_at or start >= period.end_at:
                continue
            window = (max(start, period.start_at), min(end, period.end_at))
            if row.machine_id in machine_ids:
                by_machine[row.machine_id].append(window)
            if row.mold_id in mold_ids:
                by_mold[row.mold_id].append(window)
        return by_machine, by_mold

    def _availability(self, period: Period) -> dict[tuple[date, uuid.UUID], int]:
        rows = self.session.scalars(
            select(OperatorAvailability).where(
                OperatorAvailability.work_date >= period.start,
                OperatorAvailability.work_date <= period.end,
            )
        )
        return {(row.work_date, row.shift_id): row.available_count for row in rows}

    def _line_calendars(
        self,
        shifts: list[ShiftDefinition],
        working_days: dict[date, bool],
        period: Period,
        machines: list[Machine],
        availability: dict[tuple[date, uuid.UUID], int],
    ) -> dict[uuid.UUID | None, LineCalendar]:
        """تقویم کاری هر خط: شیفت‌های مشترک + شیفت‌های مخصوص همان خط."""
        global_shifts = [shift for shift in shifts if shift.line_id is None]
        keys: set[uuid.UUID | None] = {None}
        keys.update(machine.line_id for machine in machines if machine.line_id is not None)

        calendars: dict[uuid.UUID | None, LineCalendar] = {}
        for key in keys:
            applicable = list(global_shifts)
            if key is not None:
                applicable.extend(shift for shift in shifts if shift.line_id == key)
            if not applicable:
                continue

            blocks: list[WorkingBlock] = []
            for shift in applicable:
                pattern = self._pattern(shift)
                for block in build_blocks([pattern], working_days, period.start, period.end):
                    clipped_end = min(block.end, period.end_at)
                    if clipped_end > block.start:
                        blocks.append(WorkingBlock(start=block.start, end=clipped_end))
            if not blocks:
                continue
            # شیفت‌های هم‌پوشان یک بازه کاری مشترک‌اند؛ ظرفیت اجتماع آن‌هاست نه جمعشان.
            blocks = merge_blocks(blocks)
            minutes = sum(block.minutes for block in blocks)
            if minutes <= 0:
                continue

            operator_minutes = 0.0
            shift_count = 0
            for shift in applicable:
                for block in build_blocks([self._pattern(shift)], working_days, period.start, period.end):
                    clipped_end = min(block.end, period.end_at)
                    if clipped_end <= block.start:
                        continue
                    shift_count += 1
                    headcount = availability.get(
                        (block.start.date(), shift.id), shift.operators_count
                    )
                    operator_minutes += block.minutes * max(headcount, 0)

            calendars[key] = LineCalendar(
                line_id=key,
                shifts=applicable,
                blocks=blocks,
                minutes=minutes,
                average_minutes=minutes / shift_count if shift_count else 0.0,
                operator_minutes=operator_minutes,
                shift_count=shift_count,
            )
        return calendars

    # ------------------------------------------------------------- محاسبه
    def overview(
        self,
        *,
        start: date | None = None,
        end: date | None = None,
        line_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        period = _parse_period(start, end)
        shifts = self._shifts()
        if not shifts:
            raise HTTPException(
                status_code=422,
                detail="هیچ شیفت فعالی تعریف نشده است؛ ابتدا در «شیفت‌ها» شیفت کاری بسازید.",
            )

        machines_query = select(Machine).where(
            Machine.deleted_at.is_(None),
            Machine.is_active.is_(True),
        )
        if line_id is not None:
            machines_query = machines_query.where(Machine.line_id == line_id)
        machines = list(self.session.scalars(machines_query.order_by(Machine.code)))

        working_days = self._working_days(period)
        availability = self._availability(period)
        calendars = self._line_calendars(shifts, working_days, period, machines, availability)
        if not calendars:
            return self._empty_response(period, line_id)

        main = max(calendars.values(), key=lambda item: item.minutes)
        line_ids = {machine.line_id for machine in machines if machine.line_id is not None}
        lines = {
            line.id: line
            for line in self.session.scalars(
                select(ProductionLine).where(ProductionLine.id.in_(line_ids))
            )
        } if line_ids else {}

        machine_ids = [machine.id for machine in machines]
        capabilities = list(
            self.session.scalars(
                select(ProductionCapability).where(
                    ProductionCapability.machine_id.in_(machine_ids),
                    ProductionCapability.is_active.is_(True),
                )
            )
        ) if machine_ids else []
        mold_ids = sorted({row.mold_id for row in capabilities})
        molds = {
            mold.id: mold
            for mold in self.session.scalars(select(Mold).where(Mold.id.in_(mold_ids)))
        } if mold_ids else {}

        by_machine_maintenance, by_mold_maintenance = self._maintenance_windows(
            period, machine_ids=machine_ids, mold_ids=mold_ids
        )

        capabilities_by_machine: dict[uuid.UUID, list[ProductionCapability]] = defaultdict(list)
        for capability in capabilities:
            capabilities_by_machine[capability.machine_id].append(capability)

        machines_by_key: dict[uuid.UUID | None, list[Machine]] = defaultdict(list)
        for machine in machines:
            machines_by_key[machine.line_id].append(machine)

        # نسبت نیروی انسانی هر خط: نیروی حاضر شیفت‌ها ÷ نیروی لازم دستگاه‌های همان خط
        labour: dict[uuid.UUID | None, dict[str, Any]] = {}
        for key, info in calendars.items():
            line_machines = machines_by_key.get(key, [])
            required = sum(max(machine.operators_required, 0) for machine in line_machines)
            required_minutes = required * info.minutes
            ratio = (
                min(1.0, info.operator_minutes / required_minutes)
                if required_minutes > 0
                else 1.0
            )
            line = lines.get(key) if key is not None else None
            labour[key] = {
                "line_id": str(key) if key else None,
                "code": line.code if line else None,
                "name": line.name if line else None,
                "calendar_minutes": round(info.minutes, 1),
                "shift_count": info.shift_count,
                "operators_required": required,
                "operator_minutes_available": round(info.operator_minutes, 1),
                "operator_minutes_required": round(required_minutes, 1),
                "labour_ratio": round(ratio, 4),
                "machines": len(line_machines),
            }

        items: list[dict[str, Any]] = []
        product_totals: dict[uuid.UUID, Decimal] = defaultdict(lambda: Decimal("0"))
        product_labels: dict[uuid.UUID, str] = {}
        unusable: list[str] = []
        notes: list[str] = []

        for machine in machines:
            usable = machine.status in USABLE_STATUSES
            if not usable:
                unusable.append(f"{machine.code} ({machine.status.value})")
            info = calendars.get(machine.line_id) or calendars.get(None)
            line_data = labour.get(machine.line_id, {}) if machine.line_id else labour.get(None, {})
            labour_ratio = line_data.get("labour_ratio", 1.0)
            shift_minutes_total = info.minutes if info else 0.0
            machine_windows = by_machine_maintenance.get(machine.id, [])
            maintenance_minutes = sum(
                overlap_minutes(period.start_at, period.end_at, window[0], window[1])
                for window in machine_windows
            )
            maintenance_minutes = min(maintenance_minutes, shift_minutes_total)
            net_minutes = max(shift_minutes_total - maintenance_minutes, 0.0)
            effective_minutes = net_minutes * (labour_ratio if usable else 0.0)

            machine_capabilities = capabilities_by_machine.get(machine.id, [])
            products: list[dict[str, Any]] = []
            for capability in machine_capabilities:
                mold_windows = by_mold_maintenance.get(capability.mold_id, [])
                mold_down = sum(
                    overlap_minutes(period.start_at, period.end_at, window[0], window[1])
                    for window in mold_windows
                )
                mold_down = min(mold_down, effective_minutes)
                capability_minutes = max(effective_minutes - mold_down, 0.0)

                cycle_time = Decimal(capability.cycle_time_seconds)
                parts_per_hour_gross = (
                    Decimal(capability.cavities) * Decimal(3600) / cycle_time
                    if cycle_time > 0
                    else Decimal("0")
                )
                parts_per_hour = parts_per_hour_gross * Decimal(machine.performance_factor)
                parts_per_hour *= Decimal(capability.yield_rate)

                capacity_quantity = (
                    parts_per_hour * Decimal(str(capability_minutes)) / Decimal(60)
                ).to_integral_value(rounding=ROUND_FLOOR)
                capacity_per_shift = (
                    parts_per_hour
                    * Decimal(str(info.average_minutes if info else 0.0))
                    / Decimal(60)
                ).to_integral_value(rounding=ROUND_FLOOR)

                label = (
                    f"{capability.product.code} — {capability.product.name}"
                    if capability.product
                    else str(capability.product_id)
                )
                product_labels[capability.product_id] = label
                product_totals[capability.product_id] += capacity_quantity

                products.append(
                    {
                        "capability_id": str(capability.id),
                        "product_id": str(capability.product_id),
                        "product_label": label,
                        "mold_code": molds[capability.mold_id].code
                        if capability.mold_id in molds
                        else None,
                        "cavities": capability.cavities,
                        "cycle_time_seconds": float(cycle_time),
                        "data_status": capability.data_status,
                        "parts_per_hour": round(float(parts_per_hour), 2),
                        "mold_downtime_minutes": round(mold_down, 1),
                        "effective_minutes": round(capability_minutes, 1),
                        "capacity_quantity": int(capacity_quantity),
                        "capacity_per_shift": int(capacity_per_shift),
                    }
                )

            products.sort(key=lambda item: item["capacity_quantity"], reverse=True)
            items.append(
                {
                    "machine_id": str(machine.id),
                    "code": machine.code,
                    "name": machine.name,
                    "machine_type": machine.machine_type.value,
                    "status": machine.status.value,
                    "is_usable": usable,
                    "line_id": str(machine.line_id) if machine.line_id else None,
                    "line_code": lines[machine.line_id].code if machine.line_id in lines else None,
                    "operators_required": machine.operators_required,
                    "shift_count": info.shift_count if info else 0,
                    "calendar_minutes": round(shift_minutes_total, 1),
                    "maintenance_minutes": round(maintenance_minutes, 1),
                    "net_available_minutes": round(net_minutes, 1),
                    "labour_ratio": round(labour_ratio, 4),
                    "effective_minutes": round(effective_minutes, 1),
                    "effective_hours": round(effective_minutes / 60, 2),
                    "products": products,
                }
            )

        product_capacity = sorted(
            (
                {
                    "product_id": str(product_id),
                    "product_label": product_labels.get(product_id, str(product_id)),
                    "capacity_quantity": int(total),
                }
                for product_id, total in product_totals.items()
            ),
            key=lambda item: item["capacity_quantity"],
            reverse=True,
        )

        if unusable:
            notes.append("دستگاه‌های غیرقابل استفاده در این بازه: " + "، ".join(unusable))
        if any(item["maintenance_minutes"] > 0 for item in items):
            notes.append("زمان توقفات تعمیرات از ظرفیت کسر شده است.")
        if any(
            entry["labour_ratio"] < 1 and entry["line_id"] is not None
            for entry in labour.values()
        ):
            notes.append("کمبود نیروی انسانی در برخی خطوط اعمال شده است.")
        lines_without_shifts = [
            (lines[key].code if key in lines else "بدون خط")
            for key in line_ids
            if key not in calendars
        ]
        if lines_without_shifts:
            notes.append(
                "برای این خطوط شیفت فعالی تعریف نشده و ظرفیت صفر است: "
                + "، ".join(sorted(lines_without_shifts))
            )

        return {
            "period": {
                "start": period.start.isoformat(),
                "end": period.end.isoformat(),
                "days": period.days,
                "working_days": len({block.start.date() for block in main.blocks}),
                "shift_count": main.shift_count,
            },
            "parameters": {
                "line_id": str(line_id) if line_id else None,
                "shift_minutes_total": round(main.minutes, 1),
                "average_shift_minutes": round(main.average_minutes, 1),
                "shifts": [
                    {
                        "id": str(shift.id),
                        "code": shift.code,
                        "name": shift.name,
                        "line_id": str(shift.line_id) if shift.line_id else None,
                        "start": shift.start_time.strftime("%H:%M"),
                        "end": shift.end_time.strftime("%H:%M"),
                        "break_minutes": shift.break_minutes,
                        "operators_count": shift.operators_count,
                    }
                    for shift in main.shifts
                ],
                "line_calendars": [
                    {
                        "line_id": str(info.line_id) if info.line_id else None,
                        "line_code": lines[info.line_id].code if info.line_id in lines else None,
                        "minutes": round(info.minutes, 1),
                        "shift_count": info.shift_count,
                        "shifts": [shift.code for shift in info.shifts],
                    }
                    for info in sorted(
                        calendars.values(),
                        key=lambda entry: (entry.line_id is None, str(entry.line_id)),
                    )
                ],
            },
            "lines": sorted(
                (entry for entry in labour.values() if entry["line_id"] is not None),
                key=lambda item: item["code"] or "",
            ),
            "machines": items,
            "product_capacity": product_capacity,
            "summary": {
                "machines": len(items),
                "usable_machines": sum(1 for item in items if item["is_usable"]),
                "available_hours": round(sum(item["effective_hours"] for item in items), 2),
                "maintenance_hours": round(
                    sum(item["maintenance_minutes"] for item in items) / 60, 2
                ),
                "operator_minutes_available": round(
                    sum(entry["operator_minutes_available"] for entry in labour.values()), 1
                ),
                "products": len(product_capacity),
                "notes": notes,
            },
        }

    # ------------------------------------------------------------- شبیه‌سازی سناریو
    def scenario(self, payload: dict[str, Any]) -> dict[str, Any]:
        """اثر تغییر شیفت/نیرو/توقف/راندمان بر ظرفیت، بدون تغییر داده اصلی."""
        base = self.overview(
            start=payload.get("start"),
            end=payload.get("end"),
            line_id=payload.get("line_id"),
        )
        extra_hours = float(payload.get("extra_shift_hours_per_day") or 0)
        headcount_factor = float(payload.get("headcount_factor") or 1)
        downtime_factor = float(payload.get("downtime_factor") or 1)
        efficiency_factor = float(payload.get("efficiency_factor") or 1)
        if not (0 < headcount_factor <= 5):
            raise HTTPException(status_code=422, detail="ضریب نیروی انسانی باید بین ۰ و ۵ باشد.")
        if not (0 <= downtime_factor <= 1):
            raise HTTPException(status_code=422, detail="ضریب توقف باید بین ۰ و ۱ باشد.")
        if not (0.1 <= efficiency_factor <= 3):
            raise HTTPException(status_code=422, detail="ضریب راندمان باید بین ۰٫۱ و ۳ باشد.")
        if not (0 <= extra_hours <= 24):
            raise HTTPException(status_code=422, detail="ساعت شیفت اضافه باید بین ۰ و ۲۴ باشد.")

        working_days = max(int(base["period"]["working_days"]), 1)
        extra_minutes = extra_hours * 60 * working_days
        notes: list[str] = []
        neutral = (
            extra_minutes == 0 and headcount_factor == 1 and downtime_factor == 1 and efficiency_factor == 1
        )

        scenario_machines: list[dict[str, Any]] = []
        scenario_products: dict[str, dict[str, Any]] = {}
        total_base = 0
        total_scenario = 0

        for machine in base["machines"]:
            calendar_minutes = float(machine["calendar_minutes"]) + extra_minutes
            maintenance = float(machine["maintenance_minutes"]) * downtime_factor
            net = max(calendar_minutes - maintenance, 0.0)
            ratio = min(1.0, float(machine["labour_ratio"]) * headcount_factor)
            effective = net * (ratio if machine["is_usable"] else 0.0)

            products: list[dict[str, Any]] = []
            for product in machine["products"]:
                base_minutes = float(product["effective_minutes"])
                base_capacity = int(product["capacity_quantity"])
                parts_per_hour = float(product["parts_per_hour"]) * efficiency_factor
                mold_down = float(product["mold_downtime_minutes"]) * downtime_factor
                available = max(effective - mold_down, 0.0)
                # با ورودی‌های خنثی، عدد سناریو دقیقاً همان ظرفیت فعلی است (بدون اختلاف رُندکردن).
                capacity = base_capacity if neutral else int(parts_per_hour * available / 60)
                total_base += base_capacity
                total_scenario += capacity
                entry = scenario_products.setdefault(
                    product["product_id"],
                    {
                        "product_id": product["product_id"],
                        "product_label": product["product_label"],
                        "base_quantity": 0,
                        "scenario_quantity": 0,
                    },
                )
                entry["base_quantity"] += base_capacity
                entry["scenario_quantity"] += capacity
                products.append(
                    {
                        "product_id": product["product_id"],
                        "product_label": product["product_label"],
                        "base_quantity": base_capacity,
                        "scenario_quantity": capacity,
                        "delta": capacity - base_capacity,
                        "base_minutes": round(base_minutes, 1),
                        "scenario_minutes": round(available, 1),
                    }
                )
            products.sort(key=lambda item: item["delta"], reverse=True)
            scenario_machines.append(
                {
                    "machine_id": machine["machine_id"],
                    "code": machine["code"],
                    "line_code": machine["line_code"],
                    "base_minutes": machine["effective_minutes"],
                    "scenario_minutes": round(effective, 1),
                    "delta_minutes": round(effective - float(machine["effective_minutes"]), 1),
                    "products": products,
                }
            )

        if extra_hours > 0:
            notes.append(
                f"{extra_hours:g} ساعت شیفت اضافه در هر روز کاری ({extra_minutes:g} دقیقه در بازه) اعمال شد."
            )
        if headcount_factor != 1:
            notes.append(f"نیروی انسانی ×{headcount_factor:g} در نظر گرفته شد.")
        if downtime_factor != 1:
            notes.append(f"توقف‌ها ×{downtime_factor:g} (منهای تعمیرات) در نظر گرفته شد.")
        if efficiency_factor != 1:
            notes.append(f"راندمان تولید ×{efficiency_factor:g} در نظر گرفته شد.")
        notes.extend(base["summary"]["notes"])

        products = sorted(
            scenario_products.values(),
            key=lambda item: item["scenario_quantity"] - item["base_quantity"],
            reverse=True,
        )
        return {
            "period": base["period"],
            "inputs": {
                "extra_shift_hours_per_day": extra_hours,
                "headcount_factor": headcount_factor,
                "downtime_factor": downtime_factor,
                "efficiency_factor": efficiency_factor,
            },
            "base": {
                "available_hours": base["summary"]["available_hours"],
                "total_quantity": total_base,
            },
            "scenario": {
                "available_hours": round(
                    sum(item["scenario_minutes"] for item in scenario_machines) / 60, 2
                ),
                "total_quantity": total_scenario,
            },
            "delta": {
                "available_hours": round(
                    sum(item["scenario_minutes"] - item["base_minutes"] for item in scenario_machines)
                    / 60,
                    2,
                ),
                "total_quantity": total_scenario - total_base,
                "percent": round((total_scenario - total_base) / total_base * 100, 2)
                if total_base > 0
                else 0.0,
            },
            "products": products,
            "machines": scenario_machines,
            "notes": notes,
        }

    def _empty_response(self, period: Period, line_id: uuid.UUID | None) -> dict[str, Any]:
        return {
            "period": {
                "start": period.start.isoformat(),
                "end": period.end.isoformat(),
                "days": period.days,
                "working_days": 0,
                "shift_count": 0,
            },
            "parameters": {
                "line_id": str(line_id) if line_id else None,
                "shift_minutes_total": 0,
                "average_shift_minutes": 0,
                "shifts": [],
                "line_calendars": [],
            },
            "lines": [],
            "machines": [],
            "product_capacity": [],
            "summary": {
                "machines": 0,
                "usable_machines": 0,
                "available_hours": 0,
                "maintenance_hours": 0,
                "operator_minutes_available": 0,
                "products": 0,
                "notes": ["در این بازه هیچ روز کاری با شیفت فعال وجود ندارد."],
            },
        }
