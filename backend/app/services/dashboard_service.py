"""سرویس داشبورد.

دو مسیر دارد:
* ``DEMO_MODE=true`` → داده آزمایشی در حافظه (بدون نیاز به دیتابیس).
* در غیر این صورت → تجمیع واقعی از دیتابیس؛ با داده نمونه (seed) یا داده واقعی.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.demo.demo_data import DEMO_LINES, DEMO_PRESSES, DEMO_SHIFTS, build_demo_overview
from app.models.catalog import Compound, Machine, Mold, Product, ProductionLine
from app.models.enums import (
    ItemType,
    MachineStatus,
    MaintenanceStatus,
    MoldStatus,
    OperationStatus,
    OrderStatus,
)
from app.models.execution import ProductionActual
from app.models.inventory import InventoryBalance, InventoryLocation, WorkCalendar
from app.models.maintenance import MaintenanceEvent
from app.models.orders import ProductionOrder
from app.models.planning import ScheduledOperation, SetupEvent
from app.models.routing import ProcessStage
from app.models.workforce import ShiftDefinition
from app.schemas.dashboard import (
    AlertItem,
    CapacitySummary,
    DashboardOverview,
    FilterOption,
    FilterOptions,
    InventoryRow,
    Kpi,
    LineProduction,
    MachineSummary,
    MachineUtilization,
    MaterialRow,
    OeeBreakdown,
    OrderRow,
    Period,
    ProductMix,
    Series,
    TimeSeries,
    UtilizationHeatmap,
)

logger = logging.getLogger(__name__)


def _aware(value: datetime | None) -> datetime | None:
    """SQLite تاریخ را بدون timezone برمی‌گرداند؛ همه لحظه‌ها UTC ذخیره می‌شوند."""
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _clip_minutes(
    start: datetime | None,
    end: datetime | None,
    window_start: datetime,
    window_end: datetime,
) -> float:
    start = _aware(start)
    end = _aware(end)
    if start is None:
        return 0.0
    if end is None:
        end = window_end
    left = max(start, window_start)
    right = min(end, window_end)
    return max((right - left).total_seconds() / 60, 0.0)


def _shift_coverage_hours(shifts: list[ShiftDefinition]) -> float:
    """پوشش ساعتی شیفت‌های فعال در شبانه‌روز؛ از داده شیفت‌ها محاسبه می‌شود."""
    covered: set[int] = set()
    for shift in shifts:
        start = shift.start_time.hour * 60 + shift.start_time.minute
        end = shift.end_time.hour * 60 + shift.end_time.minute
        if end <= start:
            end += 24 * 60
        for minute in range(start, end, 15):
            covered.add((minute // 60) % 24)
    return float(len(covered)) or 24.0


def _in_shift(start_at: datetime, shift: ShiftDefinition, tz: ZoneInfo) -> bool:
    local = _aware(start_at).astimezone(tz)  # type: ignore[union-attr]
    start_minutes = local.hour * 60 + local.minute
    shift_start = shift.start_time.hour * 60 + shift.start_time.minute
    shift_end = shift.end_time.hour * 60 + shift.end_time.minute
    if shift_end <= shift_start:
        return start_minutes >= shift_start or start_minutes < shift_end
    return shift_start <= start_minutes < shift_end


class DashboardFilters:
    def __init__(
        self,
        date_from: date | None = None,
        date_to: date | None = None,
        line_code: str | None = None,
        machine_code: str | None = None,
        shift: str | None = None,
    ) -> None:
        today = datetime.now(timezone.utc).date()
        self.date_from = date_from or (today - timedelta(days=6))
        self.date_to = date_to or today
        if self.date_to < self.date_from:
            self.date_from, self.date_to = self.date_to, self.date_from
        self.line_code = line_code
        self.machine_code = machine_code
        self.shift = shift


class DashboardService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_filter_options(self) -> FilterOptions:
        if settings.demo_mode:
            return FilterOptions(
                lines=[FilterOption(value=code, label=name) for code, name, _ in DEMO_LINES],
                machines=[FilterOption(value=code, label=name) for code, name, _ in DEMO_PRESSES],
                shifts=[FilterOption(value=value, label=label) for value, label in DEMO_SHIFTS],
            )

        lines = self.session.scalars(
            select(ProductionLine)
            .where(ProductionLine.deleted_at.is_(None))
            .order_by(ProductionLine.sequence)
        ).all()
        machines = self.session.scalars(
            select(Machine).where(Machine.deleted_at.is_(None)).order_by(Machine.code)
        ).all()
        shifts = self.session.scalars(
            select(ShiftDefinition)
            .where(ShiftDefinition.deleted_at.is_(None))
            .order_by(ShiftDefinition.code)
        ).all()
        return FilterOptions(
            lines=[FilterOption(value=line.code, label=line.name) for line in lines],
            machines=[FilterOption(value=machine.code, label=machine.name) for machine in machines],
            shifts=[FilterOption(value=shift.code, label=shift.name) for shift in shifts],
        )

    def get_overview(self, filters: DashboardFilters) -> DashboardOverview:
        if settings.demo_mode:
            return build_demo_overview(
                period_start=filters.date_from,
                period_end=filters.date_to,
                line_code=filters.line_code,
                machine_code=filters.machine_code,
                shift=filters.shift,
            )
        return self._build_from_db(filters)

    # --------------------------------------------------------------- دیتابیس
    def _build_from_db(self, filters: DashboardFilters) -> DashboardOverview:
        tz = ZoneInfo(settings.timezone)
        window_start = datetime.combine(filters.date_from, time.min, tzinfo=timezone.utc)
        window_end = datetime.combine(filters.date_to, time.max, tzinfo=timezone.utc)

        lines = list(
            self.session.scalars(
                select(ProductionLine)
                .where(ProductionLine.deleted_at.is_(None))
                .order_by(ProductionLine.sequence)
            ).all()
        )
        line_by_id = {line.id: line for line in lines}
        line_by_code = {line.code: line for line in lines}

        machine_stmt = select(Machine).where(Machine.deleted_at.is_(None))
        if filters.line_code and filters.line_code in line_by_code:
            machine_stmt = machine_stmt.where(
                Machine.line_id == line_by_code[filters.line_code].id
            )
        if filters.machine_code:
            machine_stmt = machine_stmt.where(Machine.code == filters.machine_code)
        machines = list(self.session.scalars(machine_stmt.order_by(Machine.code)).all())
        machine_by_id = {machine.id: machine for machine in machines}
        machine_ids = set(machine_by_id)

        stages = {
            stage.id: stage
            for stage in self.session.scalars(select(ProcessStage)).all()
        }
        stages_by_id = stages

        shifts = list(
            self.session.scalars(
                select(ShiftDefinition)
                .where(ShiftDefinition.deleted_at.is_(None), ShiftDefinition.is_active.is_(True))
                .order_by(ShiftDefinition.start_time)
            ).all()
        )
        shift_by_id = {shift.id: shift for shift in shifts}
        shift_filter = next(
            (shift for shift in shifts if shift.code == filters.shift),
            None,
        )
        coverage_hours = _shift_coverage_hours(shifts)

        # --- تقویم کاری بازه
        calendar_rows = self.session.execute(
            select(WorkCalendar.work_date, WorkCalendar.is_working_day).where(
                WorkCalendar.work_date >= filters.date_from,
                WorkCalendar.work_date <= filters.date_to,
            )
        ).all()
        calendar = {work_date: is_working for work_date, is_working in calendar_rows}
        period_days = (filters.date_to - filters.date_from).days + 1
        working_dates = [
            filters.date_from + timedelta(days=offset)
            for offset in range(period_days)
            if calendar.get(filters.date_from + timedelta(days=offset), True)
        ]
        working_days = max(len(working_dates), 1)

        # --- عملیات برنامه‌ریزی‌شده بازه
        op_rows = self.session.execute(
            select(
                ScheduledOperation.id,
                ScheduledOperation.machine_id,
                ScheduledOperation.stage_id,
                ScheduledOperation.product_id,
                ScheduledOperation.order_id,
                ScheduledOperation.compound_id,
                ScheduledOperation.quantity,
                ScheduledOperation.start_at,
                ScheduledOperation.end_at,
            ).where(
                ScheduledOperation.start_at < window_end,
                ScheduledOperation.end_at > window_start,
                ScheduledOperation.status != OperationStatus.CANCELLED,
            )
        ).all()

        planned_by_day: defaultdict[date, float] = defaultdict(float)
        planned_by_line: defaultdict[object, float] = defaultdict(float)
        planned_by_product: defaultdict[object, float] = defaultdict(float)
        planned_minutes_by_machine: defaultdict[object, float] = defaultdict(float)
        planned_minutes_by_line: defaultdict[object, float] = defaultdict(float)
        heatmap_minutes: defaultdict[tuple[str, int], float] = defaultdict(float)
        op_compound: dict[object, object] = {}

        for row in op_rows:
            if filters.machine_code and row.machine_id not in machine_ids:
                continue
            if row.machine_id is not None and machine_ids and row.machine_id not in machine_ids:
                continue
            stage = stages_by_id.get(row.stage_id)
            line_id = stage.default_line_id if stage else None
            if filters.line_code and filters.line_code in line_by_code:
                if line_id != line_by_code[filters.line_code].id:
                    continue
            if shift_filter and not _in_shift(row.start_at, shift_filter, tz):
                continue

            start = _aware(row.start_at)
            end = _aware(row.end_at)
            assert start is not None and end is not None
            quantity = float(row.quantity or 0)
            planned_by_day[start.astimezone(tz).date()] += quantity
            planned_by_product[row.product_id] += quantity
            if line_id is not None:
                planned_by_line[line_id] += quantity
            minutes = _clip_minutes(start, end, window_start, window_end)
            if row.machine_id is not None:
                machine = machine_by_id.get(row.machine_id)
                if machine is not None:
                    planned_minutes_by_machine[machine.code] += minutes
                    if line_id is not None:
                        planned_minutes_by_line[line_id] += minutes
                    cursor = max(start, window_start)
                    limit = min(end, window_end)
                    while cursor < limit:
                        next_hour = (cursor + timedelta(hours=1)).replace(
                            minute=0, second=0, microsecond=0
                        )
                        chunk_end = min(next_hour, limit)
                        local_hour = cursor.astimezone(tz).hour
                        heatmap_minutes[(machine.code, local_hour)] += (
                            chunk_end - cursor
                        ).total_seconds() / 60
                        cursor = chunk_end
            if row.compound_id is not None:
                op_compound[row.id] = row.compound_id

        # --- عملکرد واقعی بازه
        actual_rows = self.session.execute(
            select(
                ProductionActual.id,
                ProductionActual.scheduled_operation_id,
                ProductionActual.order_id,
                ProductionActual.product_id,
                ProductionActual.machine_id,
                ProductionActual.started_at,
                ProductionActual.ended_at,
                ProductionActual.good_quantity,
                ProductionActual.scrap_quantity,
                ProductionActual.compound_used_quantity,
                ProductionActual.shift_id,
            ).where(
                ProductionActual.started_at >= window_start,
                ProductionActual.started_at <= window_end,
            )
        ).all()

        good_by_machine: defaultdict[str, float] = defaultdict(float)
        scrap_by_machine: defaultdict[str, float] = defaultdict(float)
        run_minutes_by_machine: defaultdict[str, float] = defaultdict(float)
        good_by_day: defaultdict[date, float] = defaultdict(float)
        scrap_by_day: defaultdict[date, float] = defaultdict(float)
        good_by_line: defaultdict[object, float] = defaultdict(float)
        good_by_product: defaultdict[object, float] = defaultdict(float)
        good_by_order: defaultdict[object, float] = defaultdict(float)
        compound_used: defaultdict[object, float] = defaultdict(float)
        total_good = total_scrap = total_run_minutes = 0.0

        for row in actual_rows:
            if row.machine_id is not None and machine_ids and row.machine_id not in machine_ids:
                continue
            machine = machine_by_id.get(row.machine_id) if row.machine_id else None
            if filters.line_code and filters.line_code in line_by_code:
                if machine is None or machine.line_id != line_by_code[filters.line_code].id:
                    continue
            if shift_filter and row.shift_id != shift_filter.id:
                continue

            good = float(row.good_quantity or 0)
            scrap = float(row.scrap_quantity or 0)
            total_good += good
            total_scrap += scrap
            local_day = _aware(row.started_at).astimezone(tz).date()  # type: ignore[union-attr]
            good_by_day[local_day] += good
            scrap_by_day[local_day] += scrap
            good_by_product[row.product_id] += good
            if row.order_id is not None:
                good_by_order[row.order_id] += good
            if machine is not None:
                good_by_machine[machine.code] += good
                scrap_by_machine[machine.code] += scrap
                if machine.line_id is not None:
                    good_by_line[machine.line_id] += good
                minutes = _clip_minutes(
                    row.started_at, row.ended_at, window_start, window_end
                )
                run_minutes_by_machine[machine.code] += minutes
                total_run_minutes += minutes
            if row.compound_used_quantity:
                compound_id = op_compound.get(row.scheduled_operation_id)
                if compound_id is not None:
                    compound_used[compound_id] += float(row.compound_used_quantity)

        # --- تعویض و توقف
        setup_rows = self.session.execute(
            select(SetupEvent.machine_id, func.count(SetupEvent.id))
            .where(SetupEvent.starts_at < window_end, SetupEvent.ends_at > window_start)
            .group_by(SetupEvent.machine_id)
        ).all()
        setup_by_machine = {machine_id: count for machine_id, count in setup_rows}

        events = list(
            self.session.scalars(
                select(MaintenanceEvent).where(MaintenanceEvent.starts_at < window_end)
            ).all()
        )
        downtime_by_machine: defaultdict[object, float] = defaultdict(float)
        open_events: list[MaintenanceEvent] = []
        for event in events:
            minutes = _clip_minutes(
                event.starts_at, event.ends_at, window_start, window_end
            )
            if event.machine_id is not None and minutes:
                downtime_by_machine[event.machine_id] += minutes
            if event.status in {MaintenanceStatus.OPEN, MaintenanceStatus.IN_PROGRESS}:
                open_events.append(event)
        total_downtime_hours = round(sum(downtime_by_machine.values()) / 60, 1)

        # --- شاخص‌های ظرفیت و OEE
        usable_machines = [
            machine
            for machine in machines
            if machine.status in {MachineStatus.READY, MachineStatus.RUNNING, MachineStatus.RESERVED}
        ]
        nominal_hours = float(len(usable_machines) * working_days * 24)
        available_hours = float(len(usable_machines) * working_days * coverage_hours)
        reserved_minutes = sum(planned_minutes_by_machine.values())
        reserved_hours = round(reserved_minutes / 60, 1)
        utilization_percent = (
            min(round(reserved_minutes / (available_hours * 60) * 100, 1), 100.0)
            if available_hours
            else 0.0
        )
        capacity = CapacitySummary(
            nominal_hours=round(nominal_hours, 1),
            available_hours=round(available_hours, 1),
            reserved_hours=reserved_hours,
            free_hours=round(max(available_hours - reserved_hours, 0.0), 1),
            utilization_percent=utilization_percent,
        )

        availability = (
            min(total_run_minutes / reserved_minutes * 100, 100.0) if reserved_minutes else 0.0
        )
        ideal_units = sum(
            run_minutes_by_machine[code] / 60 * float(machine.capacity_per_hour or 0)
            for code, machine in ((m.code, m) for m in machines)
        )
        output = total_good + total_scrap
        performance = min(output / ideal_units * 100, 100.0) if ideal_units else 0.0
        quality = (total_good / output * 100) if output else 0.0
        oee = OeeBreakdown(
            availability=round(availability, 1),
            performance=round(performance, 1),
            quality=round(quality, 1),
            oee=round(availability * performance * quality / 10000, 1),
        )

        # --- روند
        categories = [
            (filters.date_from + timedelta(days=offset)).isoformat()
            for offset in range(period_days)
        ]
        planned_values = [
            round(planned_by_day.get(filters.date_from + timedelta(days=offset), 0.0))
            for offset in range(period_days)
        ]
        actual_values = [
            round(good_by_day.get(filters.date_from + timedelta(days=offset), 0.0))
            for offset in range(period_days)
        ]

        # --- خطوط
        machines_per_line: defaultdict[object, int] = defaultdict(int)
        for machine in machines:
            if machine.line_id is not None:
                machines_per_line[machine.line_id] += 1
        line_rows: list[LineProduction] = []
        for line in lines:
            if filters.line_code and line.code != filters.line_code:
                continue
            line_machine_count = machines_per_line.get(line.id, 0)
            line_capacity_minutes = line_machine_count * working_days * coverage_hours * 60
            line_rows.append(
                LineProduction(
                    line_code=line.code,
                    line_name=line.name,
                    planned=round(planned_by_line.get(line.id, 0.0)),
                    actual=round(good_by_line.get(line.id, 0.0)),
                    utilization_percent=round(
                        min(
                            planned_minutes_by_line.get(line.id, 0.0)
                            / line_capacity_minutes
                            * 100,
                            100.0,
                        ),
                        1,
                    )
                    if line_capacity_minutes
                    else 0.0,
                )
            )

        # --- سهم محصولات
        product_by_id = {
            product.id: product
            for product in self.session.scalars(select(Product)).all()
        }
        mix_source = good_by_product or planned_by_product
        mix_total = sum(mix_source.values())
        product_mix = [
            ProductMix(
                product_code=product_by_id[product_id].code,
                product_name=product_by_id[product_id].name,
                quantity=round(quantity),
                share_percent=round(quantity / mix_total * 100, 1) if mix_total else 0.0,
            )
            for product_id, quantity in sorted(
                mix_source.items(), key=lambda item: item[1], reverse=True
            )
            if product_id in product_by_id
        ][:8]

        # --- بهره‌برداری پرس‌ها
        machine_rows: list[MachineUtilization] = []
        for machine in machines:
            minutes = planned_minutes_by_machine.get(machine.code, 0.0)
            machine_capacity_minutes = working_days * coverage_hours * 60
            machine_rows.append(
                MachineUtilization(
                    machine_code=machine.code,
                    machine_name=machine.name,
                    status=machine.status.value,
                    utilization_percent=round(
                        min(minutes / machine_capacity_minutes * 100, 100.0), 1
                    )
                    if machine_capacity_minutes
                    else 0.0,
                    production_quantity=round(good_by_machine.get(machine.code, 0.0)),
                    setup_count=int(setup_by_machine.get(machine.id, 0)),
                    downtime_hours=round(
                        downtime_by_machine.get(machine.id, 0.0) / 60, 1
                    ),
                )
            )

        # --- Heatmap: میانگین بهره‌برداری هر ساعت در روزهای کاری
        x_labels = [f"{hour:02d}" for hour in range(24)]
        heatmap_data: list[list[int | float]] = []
        for y_index, machine in enumerate(machines):
            for x_index, _label in enumerate(x_labels):
                minutes = heatmap_minutes.get((machine.code, x_index), 0.0)
                value = min(round(minutes / (60 * working_days) * 100), 100)
                heatmap_data.append([x_index, y_index, value])

        # --- موجودی
        inventory = self._inventory()

        # --- مواد اولیه
        period_days_actual = max(period_days, 1)
        compounds = list(
            self.session.scalars(
                select(Compound).where(Compound.deleted_at.is_(None)).order_by(Compound.code)
            ).all()
        )
        materials: list[MaterialRow] = []
        for compound in compounds:
            on_hand = float(compound.on_hand_quantity)
            min_stock = float(compound.min_stock_quantity)
            daily_usage = compound_used.get(compound.id, 0.0) / period_days_actual
            materials.append(
                MaterialRow(
                    code=compound.code,
                    name=compound.name,
                    on_hand=on_hand,
                    min_stock=min_stock,
                    uom=compound.uom,
                    shortage=round(max(min_stock - on_hand, 0.0), 3),
                    days_of_cover=round(on_hand / daily_usage, 1) if daily_usage else None,
                )
            )

        # --- سفارشات
        today = datetime.now(timezone.utc).date()
        orders_db = list(
            self.session.scalars(
                select(ProductionOrder)
                .where(ProductionOrder.deleted_at.is_(None))
                .order_by(ProductionOrder.due_date, ProductionOrder.order_code)
                .limit(60)
            ).all()
        )
        orders: list[OrderRow] = []
        for order in orders_db:
            produced = min(good_by_order.get(order.id, 0.0), float(order.quantity))
            remaining = max(float(order.quantity) - produced, 0.0)
            delay = 0
            if (
                order.due_date
                and order.due_date < today
                and order.status is OrderStatus.ACTIVE
                and remaining > 0
            ):
                delay = (today - order.due_date).days
            product = product_by_id.get(order.product_id)
            orders.append(
                OrderRow(
                    order_code=order.order_code,
                    product_code=product.code if product else "",
                    product_name=product.name if product else "",
                    quantity=float(order.quantity),
                    produced=round(produced),
                    remaining=round(remaining),
                    due_date=order.due_date,
                    priority=order.priority.value,
                    status=order.status.value,
                    delay_days=delay,
                )
            )

        # --- هشدارها
        alerts = self._alerts(
            materials=materials,
            orders=orders,
            machines=machines,
            open_events=open_events,
            inventory=inventory,
        )

        # --- شاخص‌ها
        today_planned = planned_by_day.get(today, 0.0) if filters.date_from <= today <= filters.date_to else 0.0
        today_actual = good_by_day.get(today, 0.0) if filters.date_from <= today <= filters.date_to else 0.0
        if not today_actual and actual_values:
            today_actual = actual_values[-1]
            today_planned = planned_values[-1]
        planned_total = sum(planned_values)
        achievement = (total_good / planned_total * 100) if planned_total else 0.0
        wip_total = sum(
            row.quantity
            for row in inventory
            if row.location_code.upper().startswith("WIP")
        )
        shortage_count = sum(1 for material in materials if material.shortage > 0)
        overdue = sum(1 for order in orders if order.delay_days > 0 and order.remaining > 0)
        scrap_rate = (total_scrap / output * 100) if output else 0.0
        machines_summary = MachineSummary(
            total=len(machines),
            available=sum(
                1
                for machine in machines
                if machine.status in {MachineStatus.READY, MachineStatus.RUNNING}
            ),
            running=sum(1 for machine in machines if machine.status is MachineStatus.RUNNING),
            broken=sum(1 for machine in machines if machine.status is MachineStatus.BROKEN),
            repairing=sum(
                1 for machine in machines if machine.status is MachineStatus.REPAIRING
            ),
            reserved=sum(
                1 for machine in machines if machine.status is MachineStatus.RESERVED
            ),
        )

        kpis = [
            Kpi(
                key="production_today",
                label="تولید امروز",
                value=float(round(today_actual)),
                unit="عدد",
                target=float(round(today_planned)) or None,
            ),
            Kpi(
                key="production_achievement",
                label="تحقق برنامه تولید",
                value=round(achievement, 1),
                unit="%",
                target=100.0,
                tone="positive" if achievement >= 95 else "negative",
            ),
            Kpi(
                key="period_production",
                label="تولید دوره",
                value=float(round(total_good)),
                unit="عدد",
            ),
            Kpi(
                key="open_orders",
                label="سفارشات باز",
                value=float(sum(1 for order in orders if order.status == "active")),
                unit="سفارش",
            ),
            Kpi(
                key="overdue_orders",
                label="سفارشات معوق",
                value=float(overdue),
                unit="سفارش",
                tone="negative" if overdue else "neutral",
            ),
            Kpi(
                key="capacity_utilization",
                label="بهره‌برداری ظرفیت",
                value=capacity.utilization_percent,
                unit="%",
                target=85.0,
                tone="warning" if capacity.utilization_percent < 85 else "positive",
            ),
            Kpi(key="oee", label="OEE", value=oee.oee, unit="%", target=70.0),
            Kpi(
                key="scrap_rate",
                label="نرخ ضایعات",
                value=round(scrap_rate, 1),
                unit="%",
                target=2.0,
                tone="warning" if scrap_rate > 2 else "positive",
            ),
            Kpi(
                key="available_machines",
                label="پرس آماده به کار",
                value=float(machines_summary.available),
                unit="دستگاه",
                target=float(machines_summary.total),
            ),
            Kpi(
                key="downtime_hours",
                label="توقف تجهیزات",
                value=total_downtime_hours,
                unit="ساعت",
                tone="negative" if total_downtime_hours else "neutral",
            ),
            Kpi(
                key="wip_inventory",
                label="موجودی در جریان تولید",
                value=float(round(wip_total)),
                unit="عدد",
            ),
            Kpi(
                key="material_shortages",
                label="کمبود مواد",
                value=float(shortage_count),
                unit="قلم",
                tone="negative" if shortage_count else "positive",
            ),
        ]

        sample_rows = (
            self.session.scalar(
                select(func.count()).select_from(Product).where(Product.is_demo.is_(True))
            )
            or 0
        )
        data_source = "sample" if sample_rows else "live"

        return DashboardOverview(
            is_demo=data_source != "live",
            data_source=data_source,
            generated_at=datetime.now(timezone.utc),
            period=Period(start=filters.date_from, end=filters.date_to),
            applied_filters={
                "line_code": filters.line_code,
                "machine_code": filters.machine_code,
                "shift": filters.shift,
            },
            kpis=kpis,
            production_trend=TimeSeries(
                categories=categories,
                series=[
                    Series(key="planned", label="برنامه تولید", values=planned_values),
                    Series(key="actual", label="تولید واقعی", values=actual_values),
                ],
            ),
            line_production=line_rows,
            product_mix=product_mix,
            machine_utilization=machine_rows,
            utilization_heatmap=UtilizationHeatmap(
                x_labels=x_labels,
                y_labels=[machine.name for machine in machines],
                data=heatmap_data,
            ),
            inventory=inventory,
            materials=materials,
            orders=orders,
            alerts=alerts,
            capacity=capacity,
            oee=oee,
            machines=machines_summary,
        )

    # --------------------------------------------------------------- کمکی
    def _inventory(self) -> list[InventoryRow]:
        rows = self.session.execute(
            select(
                InventoryLocation.code,
                InventoryLocation.name,
                InventoryLocation.capacity_quantity,
                InventoryLocation.uom,
                func.coalesce(func.sum(InventoryBalance.physical_quantity), 0),
                func.coalesce(func.sum(InventoryBalance.reserved_quantity), 0),
                func.coalesce(func.sum(InventoryBalance.quality_hold_quantity), 0),
                func.coalesce(func.sum(InventoryBalance.in_transit_quantity), 0),
            )
            .outerjoin(
                InventoryBalance,
                and_(
                    InventoryBalance.location_id == InventoryLocation.id,
                    InventoryBalance.item_type.in_(
                        [ItemType.SEMI_FINISHED, ItemType.PRODUCT, ItemType.METAL_PART]
                    ),
                ),
            )
            .where(InventoryLocation.deleted_at.is_(None))
            .group_by(
                InventoryLocation.id,
                InventoryLocation.code,
                InventoryLocation.name,
                InventoryLocation.sequence,
                InventoryLocation.capacity_quantity,
                InventoryLocation.uom,
            )
            .order_by(InventoryLocation.sequence)
        ).all()

        result: list[InventoryRow] = []
        for code, name, capacity, uom, physical, reserved, hold, in_transit in rows:
            physical_f = float(physical or 0)
            reserved_f = float(reserved or 0)
            hold_f = float(hold or 0)
            result.append(
                InventoryRow(
                    location_code=code,
                    location_name=name,
                    item_label="قطعات و محصول",
                    quantity=physical_f,
                    capacity=float(capacity) if capacity is not None else None,
                    available=max(physical_f - reserved_f - hold_f, 0.0),
                    reserved=reserved_f,
                    in_transit=float(in_transit or 0),
                    uom=uom or "عدد",
                )
            )
        return result

    def _alerts(
        self,
        materials: list[MaterialRow],
        orders: list[OrderRow],
        machines: list[Machine],
        open_events: list[MaintenanceEvent],
        inventory: list[InventoryRow],
    ) -> list[AlertItem]:
        alerts: list[AlertItem] = []

        for material in materials:
            if material.shortage > 0:
                alerts.append(
                    AlertItem(
                        severity="critical",
                        code="MATERIAL_SHORTAGE",
                        title=f"کمبود {material.name}",
                        message=(
                            f"موجودی {material.on_hand:,.0f} {material.uom} در برابر حداقل "
                            f"{material.min_stock:,.0f} {material.uom}؛ کمبود "
                            f"{material.shortage:,.0f} {material.uom}."
                        ),
                        entity_label=material.code,
                    )
                )

        for order in orders:
            if order.delay_days > 0 and order.remaining > 0:
                alerts.append(
                    AlertItem(
                        severity="warning",
                        code="ORDER_DELAY",
                        title=f"تأخیر سفارش {order.order_code}",
                        message=(
                            f"{order.delay_days} روز از موعد تحویل گذشته و "
                            f"{order.remaining:,.0f} عدد باقی مانده است."
                        ),
                        entity_label=order.order_code,
                    )
                )

        broken_molds = list(
            self.session.scalars(
                select(Mold).where(
                    Mold.deleted_at.is_(None),
                    Mold.status.in_([MoldStatus.BROKEN, MoldStatus.REPAIRING]),
                )
            ).all()
        )
        for mold in broken_molds:
            alerts.append(
                AlertItem(
                    severity="critical" if mold.status is MoldStatus.BROKEN else "warning",
                    code="MOLD_UNAVAILABLE",
                    title=f"{mold.name} در وضعیت {mold.status.value}",
                    message="تولید محصولات وابسته تا آماده‌سازی این قالب متوقف یا جایگزین می‌شود.",
                    entity_label=mold.code,
                )
            )

        for machine in machines:
            if machine.status in {MachineStatus.BROKEN, MachineStatus.REPAIRING}:
                alerts.append(
                    AlertItem(
                        severity="warning",
                        code="MACHINE_DOWN",
                        title=f"{machine.name} خارج از سرویس است",
                        message=f"وضعیت دستگاه: {machine.status.value}. ظرفیت برنامه‌ریزی کاهش یافته است.",
                        entity_label=machine.code,
                    )
                )

        for event in open_events[:5]:
            alerts.append(
                AlertItem(
                    severity="warning" if event.status is MaintenanceStatus.OPEN else "info",
                    code="MAINTENANCE_OPEN",
                    title=event.reason or "رویداد تعمیرات باز",
                    message=(
                        f"نوع: {event.kind.value} — وضعیت: {event.status.value} — "
                        f"شروع: {_aware(event.starts_at):%Y-%m-%d %H:%M}"
                    ),
                    entity_label=str(event.machine_id or event.mold_id or "")[:8],
                    occurred_at=_aware(event.starts_at),
                )
            )

        for row in inventory:
            if row.capacity and row.capacity > 0 and row.quantity / row.capacity >= 0.85:
                alerts.append(
                    AlertItem(
                        severity="warning",
                        code="WIP_CAPACITY",
                        title=f"ظرفیت {row.location_name} نزدیک به حد اشباع",
                        message=(
                            f"{row.quantity / row.capacity * 100:.0f}٪ ظرفیت پر است؛ "
                            "ادامه تولید نیازمند تخلیه انبار است."
                        ),
                        entity_label=row.location_code,
                    )
                )

        return alerts
