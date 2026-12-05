"""موتور برنامه‌ریزی با ظرفیت محدود (فاز ۵).

این موتور یک زمان‌بندی امکان‌پذیر می‌سازد: هر عملیات داخل بلوک‌های کاری شیفت‌ها،
پس از عملیات پیش‌نیاز و با احتساب زمان تعویض از ماتریس تعویض جای می‌گیرد؛
دستگاه و قالب هم‌زمان در دو عملیات اشغال نمی‌شوند و توقفات تعمیرات به‌صورت
بلوک‌های مسدود در نظر گرفته می‌شوند.

اولویت سفارش‌ها: تاریخ تحویل، سپس اولویت، سپس تاریخ سفارش (EDD).
هر بار اجرا، نسخه جدید برنامه ساخته می‌شود و نسخه قبلی دست‌نخورده می‌ماند.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.base import utcnow
from app.models.catalog import Machine, Mold, ProductionCapability, Product
from app.models.enums import (
    MachineStatus,
    MoldStatus,
    OperationStatus,
    OrderStatus,
    PlanStatus,
    PlanningJobStatus,
    Priority,
)
from app.models.inventory import WorkCalendar
from app.models.maintenance import MaintenanceEvent, SetupMatrix
from app.models.orders import ProductionOrder
from app.models.planning import PlanningJob, ProductionPlan, ScheduledOperation, SetupEvent
from app.models.routing import ProductRoute, RouteOperation
from app.models.workforce import ShiftDefinition
from app.models.enums import MaintenanceStatus
from app.production.calendar import (
    ShiftPattern,
    WorkingCalendar,
    as_utc,
    build_blocks,
)
from app.repositories.base import display_label
from app.schemas.planning import PlanGenerateRequest, ReplanRequest

UTC = timezone.utc

USABLE_MACHINE = {
    MachineStatus.READY,
    MachineStatus.RUNNING,
    MachineStatus.RESERVED,
    MachineStatus.SCHEDULED_SERVICE,
}
USABLE_MOLD = {MoldStatus.READY, MoldStatus.INSTALLED}

PRIORITY_RANK = {Priority.URGENT: 0, Priority.IMPORTANT: 1, Priority.NORMAL: 2}

# نوع مرحله‌هایی که از قابلیت تولید (قالب/پرس) زمان می‌گیرند.
PRESS_STAGE_TYPES = {"press", "polymer"}


@dataclass
class MachineState:
    busy: dict[uuid.UUID, list[tuple[datetime, datetime]]] = field(default_factory=dict)
    mold_busy: dict[uuid.UUID, list[tuple[datetime, datetime]]] = field(default_factory=dict)
    last_product: dict[uuid.UUID, uuid.UUID] = field(default_factory=dict)
    last_mold: dict[uuid.UUID, uuid.UUID] = field(default_factory=dict)
    last_compound: dict[uuid.UUID, uuid.UUID] = field(default_factory=dict)


def _plan_period(start: date, end: date) -> tuple[datetime, datetime]:
    return (
        datetime(start.year, start.month, start.day, tzinfo=UTC),
        datetime(end.year, end.month, end.day, tzinfo=UTC) + timedelta(days=1),
    )


class PlanningService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.notes: list[str] = []
        self.missing_setup_rules = 0

    # ------------------------------------------------------------- داده پایه
    def _calendar(self, start: date, end: date) -> WorkingCalendar:
        shifts = list(
            self.session.scalars(
                select(ShiftDefinition)
                .where(
                    ShiftDefinition.is_active.is_(True),
                    ShiftDefinition.deleted_at.is_(None),
                )
                .order_by(ShiftDefinition.start_time)
            )
        )
        if not shifts:
            raise HTTPException(
                status_code=422,
                detail="هیچ شیفت فعالی تعریف نشده است؛ ابتدا در «شیفت‌ها» شیفت کاری بسازید.",
            )
        calendar_rows = self.session.scalars(
            select(WorkCalendar).where(
                WorkCalendar.work_date >= start, WorkCalendar.work_date <= end
            )
        )
        working_days = {row.work_date: row.is_working_day for row in calendar_rows}

        # توقفات تعمیرات: دستگاه و قالب از قبل اشغال‌اند.
        period_start, period_end = _plan_period(start, end)
        busy_machines: dict[uuid.UUID, list[tuple[datetime, datetime]]] = {}
        busy_molds: dict[uuid.UUID, list[tuple[datetime, datetime]]] = {}
        events = self.session.scalars(
            select(MaintenanceEvent).where(
                MaintenanceEvent.status.not_in(
                    [MaintenanceStatus.DONE, MaintenanceStatus.CANCELLED]
                )
            )
        )
        for event in events:
            event_start = as_utc(event.starts_at)
            event_end = as_utc(event.ends_at or event.estimated_end_at or period_end)
            if event_end <= period_start or event_start >= period_end:
                continue
            window = (max(event_start, period_start), min(event_end, period_end))
            if event.machine_id:
                busy_machines.setdefault(event.machine_id, []).append(window)
            if event.mold_id:
                busy_molds.setdefault(event.mold_id, []).append(window)

        for key, windows in getattr(self, "_busy_machines", {}).items():
            busy_machines.setdefault(key, []).extend(windows)
        for key, windows in getattr(self, "_busy_molds", {}).items():
            busy_molds.setdefault(key, []).extend(windows)
        # فقط یک بار مصرف می‌شوند؛ اجرای بعدی باید از وضعیت تازه شروع کند.
        self._busy_machines = {}
        self._busy_molds = {}

        self._mold_busy = busy_molds
        self._maintenance_busy = busy_machines

        # هر خط تقویم شیفت خودش را دارد: شیفت‌های مشترک (بدون خط) + شیفت‌های همان خط.
        global_shifts = [shift for shift in shifts if shift.line_id is None]
        line_ids = {shift.line_id for shift in shifts if shift.line_id is not None}
        calendars: dict[uuid.UUID | None, WorkingCalendar] = {}
        for key in [None, *line_ids]:
            applicable = list(global_shifts)
            if key is not None:
                applicable.extend(shift for shift in shifts if shift.line_id == key)
            if not applicable:
                continue
            patterns = [
                ShiftPattern(
                    start_time=shift.start_time,
                    end_time=shift.end_time,
                    break_minutes=shift.break_minutes,
                    working_days=shift.working_days,
                )
                for shift in applicable
            ]
            blocks = build_blocks(patterns, working_days, start, end)
            if not blocks:
                continue
            calendars[key] = WorkingCalendar(blocks, limit=period_end)

        if not calendars:
            raise HTTPException(
                status_code=422,
                detail="در بازه انتخابی هیچ روز کاری با شیفت فعال وجود ندارد.",
            )
        self._calendars = calendars
        return calendars.get(None) or next(iter(calendars.values()))

    def _calendar_for(self, machine: Machine | None) -> WorkingCalendar | None:
        """تقویم کاری دستگاه بر اساس خط آن؛ None یعنی خط شیفت فعالی ندارد."""
        calendars = getattr(self, "_calendars", {})
        if machine is None:
            return calendars.get(None) or next(iter(calendars.values()), None)
        return calendars.get(machine.line_id) or calendars.get(None)

    def _setup_index(self) -> dict[str, Any]:
        rows = list(self.session.scalars(select(SetupMatrix)))
        index: dict[str, Any] = {
            "product": {},
            "mold": {},
            "compound": {},
            "machine_default": {},
            "global_default": None,
        }
        for row in rows:
            minutes = float(row.setup_minutes)
            if row.machine_id is None and row.is_default and index["global_default"] is None:
                index["global_default"] = minutes
                continue
            if row.is_default and row.machine_id is not None:
                index["machine_default"].setdefault(row.machine_id, minutes)
            if row.from_product_id and row.to_product_id:
                index["product"].setdefault(
                    (row.machine_id, row.from_product_id, row.to_product_id), minutes
                )
            if row.from_mold_id and row.to_mold_id:
                index["mold"].setdefault((row.machine_id, row.from_mold_id, row.to_mold_id), minutes)
            if row.from_compound_id and row.to_compound_id:
                index["compound"].setdefault(
                    (row.machine_id, row.from_compound_id, row.to_compound_id), minutes
                )
        return index

    def _resolve_setup(
        self,
        index: dict[str, Any],
        machine_id: uuid.UUID | None,
        previous: dict[str, uuid.UUID | None] | None,
        product_id: uuid.UUID,
        mold_id: uuid.UUID | None,
        compound_id: uuid.UUID | None,
    ) -> tuple[float, bool]:
        if previous is None:
            return 0.0, False
        if machine_id is not None:
            exact = index["product"].get((machine_id, previous.get("product_id"), product_id))
            if exact is not None:
                return exact, False
            if previous.get("mold_id") and mold_id:
                mold_minutes = index["mold"].get(
                    (machine_id, previous.get("mold_id"), mold_id)
                )
                if mold_minutes is not None:
                    return mold_minutes, False
            if previous.get("compound_id") and compound_id:
                compound_minutes = index["compound"].get(
                    (machine_id, previous.get("compound_id"), compound_id)
                )
                if compound_minutes is not None:
                    return compound_minutes, False
            machine_default = index["machine_default"].get(machine_id)
            if machine_default is not None:
                return machine_default, False
        if index["global_default"] is not None:
            return index["global_default"], False
        return 0.0, True

    # ------------------------------------------------------------- زمان‌بندی
    def _duration_minutes(
        self,
        operation: RouteOperation,
        quantity: Decimal,
        capability: ProductionCapability | None,
        machine: Machine | None,
    ) -> float:
        performance = float(machine.performance_factor) if machine else 1.0
        if capability is not None and float(capability.cycle_time_seconds) > 0:
            cavities = max(int(capability.cavities), 1)
            yield_rate = float(capability.yield_rate or Decimal("1")) or 1.0
            cycles = math.ceil(float(quantity) / (cavities * yield_rate))
            cycle_minutes = float(capability.cycle_time_seconds) / 60
            return cycles * cycle_minutes / performance
        if operation.capacity_per_hour and float(operation.capacity_per_hour) > 0:
            return float(quantity) / float(operation.capacity_per_hour) * 60 / performance
        if operation.standard_duration_minutes is not None:
            return float(operation.standard_duration_minutes) / performance
        return 1.0

    def _find_slot(
        self,
        calendar: WorkingCalendar,
        busy_lists: list[list[tuple[datetime, datetime]]],
        earliest: datetime,
        minutes: float,
    ) -> tuple[datetime, datetime] | None:
        candidate = earliest
        for _ in range(500):
            slot = calendar.allocate(candidate, minutes)
            if slot is None:
                return None
            start, end = slot
            conflict_end: datetime | None = None
            for busy in busy_lists:
                for busy_start, busy_end in busy:
                    if busy_start < end and start < busy_end:
                        if conflict_end is None or busy_end > conflict_end:
                            conflict_end = busy_end
            if conflict_end is None:
                return start, end
            candidate = conflict_end
        return None

    # ------------------------------------------------------------- تولید برنامه
    def generate(
        self,
        payload: PlanGenerateRequest,
        quantities: dict[uuid.UUID, Decimal] | None = None,
    ) -> dict[str, Any]:
        started = utcnow()
        calendar = self._calendar(payload.period_start, payload.period_end)
        period_start, period_end = _plan_period(payload.period_start, payload.period_end)
        setup_index = self._setup_index()

        orders = self._orders(payload)
        routes = self._routes([order.product_id for order in orders])
        capabilities = self._capabilities([order.product_id for order in orders])
        machines = self._machines(payload.scope_line_id)
        machines_by_type: dict[str, list[Machine]] = {}
        for machine in machines:
            machines_by_type.setdefault(machine.machine_type.value, []).append(machine)

        state = MachineState()
        maintenance_busy: dict[uuid.UUID, list[tuple[datetime, datetime]]] = getattr(
            self, "_maintenance_busy", {}
        )
        for machine_id, windows in maintenance_busy.items():
            state.busy.setdefault(machine_id, []).extend(windows)
        for mold_id, windows in getattr(self, "_mold_busy", {}).items():
            state.mold_busy.setdefault(mold_id, []).extend(windows)

        scheduled: list[dict[str, Any]] = []
        unscheduled: list[dict[str, Any]] = []
        self.notes = []
        self.missing_setup_rules = 0
        without_calendar = sorted(
            {machine.line.code for machine in machines if self._calendar_for(machine) is None and machine.line}
        )
        if without_calendar:
            self.notes.append(
                "برای این خطوط شیفت فعالی تعریف نشده و برنامه‌ریزی نمی‌شوند: "
                + "، ".join(without_calendar)
            )

        for order in orders:
            quantity = (quantities or {}).get(order.id, order.quantity)
            if quantity is None or quantity <= 0:
                continue
            route = routes.get(order.product_id)
            if route is None or not route.operations:
                unscheduled.append(
                    {
                        "order_id": str(order.id),
                        "order_code": order.order_code,
                        "reason": "مسیر تولید فعالی برای این محصول تعریف نشده است.",
                        "quantity": float(quantity),
                    }
                )
                continue

            ready_at = period_start
            previous_operation: dict[str, Any] | None = None
            order_placed = True
            scheduled_before_order = len(scheduled)
            for operation in sorted(route.operations, key=lambda item: item.sequence):
                if operation.is_optional and not operation.is_required:
                    continue
                transfer = (
                    previous_operation["transfer_minutes"] if previous_operation else 0
                )
                earliest = max(ready_at + timedelta(minutes=transfer), period_start)

                press_like = operation.stage.stage_type.value in PRESS_STAGE_TYPES
                candidates: list[tuple[Machine | None, ProductionCapability | None]] = []
                if press_like:
                    for capability in capabilities.get(order.product_id, []):
                        machine = next(
                            (item for item in machines if item.id == capability.machine_id),
                            None,
                        )
                        if machine is None:
                            continue
                        mold = self.session.get(Mold, capability.mold_id)
                        if mold is not None and mold.status not in USABLE_MOLD:
                            continue
                        candidates.append((machine, capability))
                if not candidates:
                    stage_type = operation.stage.stage_type.value
                    for machine in machines_by_type.get(stage_type, []):
                        candidates.append((machine, None))
                    if not candidates and operation.stage.default_line_id is not None:
                        for machine in machines:
                            if machine.line_id == operation.stage.default_line_id:
                                candidates.append((machine, None))
                    if not candidates:
                        # مرحله‌ای که منبع ماشینی ندارد (مثلاً برون‌سپاری): فقط زمان ثابت.
                        candidates.append((None, None))

                best: dict[str, Any] | None = None
                for machine, capability in candidates:
                    machine_id = machine.id if machine else None
                    # ظرفیت کاری از تقویم شیفت‌های خط همان دستگاه می‌آید.
                    machine_calendar = self._calendar_for(machine)
                    if machine_calendar is None:
                        continue
                    mold_id = capability.mold_id if capability else None
                    compound_id = capability.compound_id if capability else None
                    setup_minutes, missing = self._resolve_setup(
                        setup_index,
                        machine_id,
                        {
                            "product_id": state.last_product.get(machine_id)
                            if machine_id
                            else None,
                            "mold_id": state.last_mold.get(machine_id) if machine_id else None,
                            "compound_id": state.last_compound.get(machine_id)
                            if machine_id
                            else None,
                        }
                        if machine_id and machine_id in state.last_product
                        else None,
                        order.product_id,
                        mold_id,
                        compound_id,
                    )
                    duration = self._duration_minutes(
                        operation, quantity, capability, machine
                    )
                    total = setup_minutes + duration
                    busy_lists = []
                    if machine_id:
                        busy_lists.append(state.busy.get(machine_id, []))
                    if mold_id:
                        busy_lists.append(state.mold_busy.get(mold_id, []))
                    slot = self._find_slot(machine_calendar, busy_lists, earliest, total)
                    if slot is None:
                        continue
                    start, end = slot
                    if best is None or end < best["end"]:
                        best = {
                            "machine": machine,
                            "capability": capability,
                            "start": start,
                            "end": end,
                            "setup_minutes": setup_minutes,
                            "missing_setup": missing,
                            "duration": duration,
                        }

                if best is None:
                    order_placed = False
                    unscheduled.append(
                        {
                            "order_id": str(order.id),
                            "order_code": order.order_code,
                            "reason": (
                                "ظرفیت کافی در بازه برنامه برای مرحله "
                                f"«{operation.stage.name}» پیدا نشد."
                            ),
                            "quantity": float(quantity),
                        }
                    )
                    break

                machine = best["machine"]
                capability = best["capability"]
                self.missing_setup_rules += 1 if best["missing_setup"] else 0
                scheduled.append(
                    {
                        "order": order,
                        "operation": operation,
                        "machine": machine,
                        "capability": capability,
                        "start": best["start"],
                        "end": best["end"],
                        "setup_minutes": best["setup_minutes"],
                        "quantity": quantity,
                    }
                )
                if machine is not None:
                    state.busy.setdefault(machine.id, []).append((best["start"], best["end"]))
                    state.last_product[machine.id] = order.product_id
                    if capability and capability.mold_id:
                        state.mold_busy.setdefault(capability.mold_id, []).append(
                            (best["start"], best["end"])
                        )
                        state.last_mold[machine.id] = capability.mold_id
                    if capability and capability.compound_id:
                        state.last_compound[machine.id] = capability.compound_id

                ready_at = best["end"]
                previous_operation = {
                    "transfer_minutes": self._transfer_minutes(operation, route)
                }

            if order_placed and len(scheduled) == scheduled_before_order:
                unscheduled.append(
                    {
                        "order_id": str(order.id),
                        "order_code": order.order_code,
                        "reason": "هیچ عملیات الزامی در مسیر این محصول وجود ندارد.",
                        "quantity": float(quantity),
                    }
                )

        if self.missing_setup_rules:
            self.notes.append(
                f"برای {self.missing_setup_rules} تعویض، قاعده‌ای در ماتریس تعویض یافت نشد و زمان "
                "تعویض صفر در نظر گرفته شد؛ تکمیل ماتریس دقت برنامه را بالا می‌برد."
            )
        if unscheduled:
            self.notes.append(
                f"{len(unscheduled)} سفارش به‌طور کامل در بازه برنامه جای نگرفت."
            )

        plan = self._persist_plan(
            payload=payload,
            scheduled=scheduled,
            unscheduled_count=len(unscheduled),
            period_start=period_start,
            period_end=period_end,
            notes=payload.notes or ("\n".join(self.notes) if self.notes else None),
        )
        self._record_job(plan, scheduled_count=len(scheduled), unscheduled_count=len(unscheduled), started=started)
        self.session.commit()

        detail = self.detail(plan.id)
        detail["unscheduled"] = unscheduled
        return detail

    def _transfer_minutes(self, operation: RouteOperation, route: ProductRoute) -> int:
        """زمان انتقال به مرحله بعد از وابستگی‌های ثبت‌شده مسیر."""
        rows = self.session.scalars(
            select(RouteOperation).where(
                RouteOperation.route_id == route.id,
                RouteOperation.sequence > operation.sequence,
            )
        )
        next_ids = [row.id for row in rows]
        if not next_ids:
            return 0
        from app.models.routing import OperationDependency

        dependency = self.session.scalars(
            select(OperationDependency).where(
                OperationDependency.operation_id.in_(next_ids),
                OperationDependency.depends_on_operation_id == operation.id,
            )
        ).first()
        if dependency is None:
            return 0
        return int(dependency.transfer_minutes or 0) + int(dependency.min_lag_minutes or 0)

    # ------------------------------------------------------------- ذخیره
    def _next_version(self, name: str) -> int:
        current = self.session.scalar(
            select(func.max(ProductionPlan.version)).where(ProductionPlan.name == name)
        )
        return int(current or 0) + 1

    def _persist_plan(
        self,
        *,
        payload: PlanGenerateRequest | None,
        scheduled: list[dict[str, Any]],
        unscheduled_count: int,
        period_start: datetime,
        period_end: datetime,
        base_plan: ProductionPlan | None = None,
        name: str | None = None,
        notes: str | None = None,
        locked_operations: list[ScheduledOperation] | None = None,
    ) -> ProductionPlan:
        plan_name = (
            name
            or (payload.name if payload else None)
            or (base_plan.name if base_plan else None)
            or f"برنامه تولید {period_start.date().isoformat()}"
        )
        plan = ProductionPlan(
            name=plan_name,
            version=self._next_version(plan_name),
            status=PlanStatus.DRAFT,
            horizon_type=payload.horizon_type if payload else (base_plan.horizon_type if base_plan else "custom"),
            period_start=period_start,
            period_end=period_end,
            scope_type="line" if payload and payload.scope_line_id else "full",
            scope_line_id=payload.scope_line_id if payload else (base_plan.scope_line_id if base_plan else None),
            solver_status="heuristic",
            objective_value=Decimal(len(scheduled)),
            total_setup_minutes=int(sum(item["setup_minutes"] for item in scheduled)),
            setup_count=sum(1 for item in scheduled if item["setup_minutes"] > 0),
            scheduled_count=len(scheduled),
            unscheduled_count=unscheduled_count,
            based_on_plan_id=base_plan.id if base_plan else None,
            notes=notes if notes is not None else (payload.notes if payload else None),
        )
        self.session.add(plan)
        self.session.flush()

        for item in locked_operations or []:
            self.session.add(
                ScheduledOperation(
                    plan_id=plan.id,
                    order_id=item.order_id,
                    product_id=item.product_id,
                    route_operation_id=item.route_operation_id,
                    stage_id=item.stage_id,
                    machine_id=item.machine_id,
                    mold_id=item.mold_id,
                    compound_id=item.compound_id,
                    quantity=item.quantity,
                    produced_quantity=item.produced_quantity,
                    start_at=item.start_at,
                    end_at=item.end_at,
                    setup_minutes=item.setup_minutes,
                    sequence=item.sequence,
                    status=item.status,
                    is_locked=True,
                    notes=item.notes,
                )
            )

        sequence_by_machine: dict[uuid.UUID | None, int] = {}
        for item in scheduled:
            machine_key = item["machine"].id if item["machine"] else None
            sequence_by_machine[machine_key] = sequence_by_machine.get(machine_key, 0) + 1
            operation = ScheduledOperation(
                plan_id=plan.id,
                order_id=item["order"].id,
                product_id=item["order"].product_id,
                route_operation_id=item["operation"].id,
                stage_id=item["operation"].stage_id,
                machine_id=machine_key,
                mold_id=item["capability"].mold_id if item["capability"] else None,
                compound_id=item["capability"].compound_id if item["capability"] else None,
                quantity=item.get("quantity", item["order"].quantity),
                produced_quantity=Decimal("0"),
                start_at=item["start"],
                end_at=item["end"],
                setup_minutes=int(round(item["setup_minutes"])),
                sequence=sequence_by_machine[machine_key],
                status=OperationStatus.PLANNED,
                is_locked=False,
            )
            self.session.add(operation)
            if item["setup_minutes"] > 0:
                self.session.add(
                    SetupEvent(
                        plan_id=plan.id,
                        machine_id=machine_key,
                        from_product_id=None,
                        to_product_id=item["order"].product_id,
                        from_mold_id=None,
                        to_mold_id=operation.mold_id,
                        setup_type="product_change",
                        minutes=int(round(item["setup_minutes"])),
                        starts_at=item["start"],
                        ends_at=item["start"]
                        + timedelta(minutes=item["setup_minutes"]),
                    )
                )
        self.session.flush()
        return plan

    def _record_job(
        self,
        plan: ProductionPlan,
        *,
        scheduled_count: int,
        unscheduled_count: int,
        started: datetime,
    ) -> None:
        finished = utcnow()
        self.session.add(
            PlanningJob(
                plan_id=plan.id,
                status=PlanningJobStatus.OPTIMAL
                if unscheduled_count == 0
                else PlanningJobStatus.FEASIBLE,
                requested_by="کاربر سامانه",
                started_at=started,
                finished_at=finished,
                duration_seconds=Decimal(str(round((finished - started).total_seconds(), 2))),
                solver_status="heuristic",
                objective_value=Decimal(scheduled_count),
                objective_gap=Decimal("0"),
                scheduled_count=scheduled_count,
                unscheduled_count=unscheduled_count,
                message="زمان‌بندی با ظرفیت محدود (موتور داخلی) انجام شد.",
            )
        )

    # ------------------------------------------------------------- داده سفارش
    def _orders(self, payload: PlanGenerateRequest) -> list[ProductionOrder]:
        query = select(ProductionOrder).where(
            ProductionOrder.status == OrderStatus.ACTIVE,
            ProductionOrder.deleted_at.is_(None),
        )
        if payload.order_ids:
            query = query.where(ProductionOrder.id.in_(payload.order_ids))
        else:
            _, period_end = _plan_period(payload.period_start, payload.period_end)
            query = query.where(
                (ProductionOrder.due_date.is_(None))
                | (ProductionOrder.due_date >= payload.period_start)
            )
            query = query.where(ProductionOrder.order_date <= period_end.date())
        orders = list(self.session.scalars(query))
        orders.sort(
            key=lambda order: (
                order.due_date or date.max,
                PRIORITY_RANK.get(order.priority, 3),
                order.order_date,
                order.order_code,
            )
        )
        return orders

    def _routes(self, product_ids: list[uuid.UUID]) -> dict[uuid.UUID, ProductRoute]:
        if not product_ids:
            return {}
        rows = self.session.scalars(
            select(ProductRoute).where(
                ProductRoute.product_id.in_(product_ids),
                ProductRoute.is_active.is_(True),
                ProductRoute.deleted_at.is_(None),
            )
        )
        result: dict[uuid.UUID, ProductRoute] = {}
        for row in rows:
            current = result.get(row.product_id)
            if current is None or row.version > current.version:
                result[row.product_id] = row
        return result

    def _capabilities(
        self, product_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[ProductionCapability]]:
        if not product_ids:
            return {}
        rows = self.session.scalars(
            select(ProductionCapability).where(
                ProductionCapability.product_id.in_(product_ids),
                ProductionCapability.is_active.is_(True),
            )
        )
        result: dict[uuid.UUID, list[ProductionCapability]] = {}
        for row in rows:
            result.setdefault(row.product_id, []).append(row)
        return result

    def _machines(self, line_id: uuid.UUID | None) -> list[Machine]:
        query = select(Machine).where(
            Machine.deleted_at.is_(None),
            Machine.is_active.is_(True),
        )
        if line_id is not None:
            query = query.where(Machine.line_id == line_id)
        machines = list(self.session.scalars(query.order_by(Machine.code)))
        return [machine for machine in machines if machine.status in USABLE_MACHINE]

    # ------------------------------------------------------------- خواندن
    def list_plans(self, limit: int = 50) -> dict[str, Any]:
        plans = list(
            self.session.scalars(
                select(ProductionPlan)
                .order_by(ProductionPlan.created_at.desc(), ProductionPlan.version.desc())
                .limit(min(max(limit, 1), 200))
            )
        )
        return {"items": [self._serialize_plan(plan) for plan in plans]}

    def _serialize_plan(self, plan: ProductionPlan) -> dict[str, Any]:
        return {
            "id": str(plan.id),
            "name": plan.name,
            "version": plan.version,
            "status": plan.status.value,
            "horizon_type": plan.horizon_type,
            "period_start": as_utc(plan.period_start).isoformat(),
            "period_end": as_utc(plan.period_end).isoformat(),
            "scope_type": plan.scope_type,
            "scope_line_id": str(plan.scope_line_id) if plan.scope_line_id else None,
            "solver_status": plan.solver_status,
            "total_setup_minutes": plan.total_setup_minutes,
            "setup_count": plan.setup_count,
            "scheduled_count": plan.scheduled_count,
            "unscheduled_count": plan.unscheduled_count,
            "based_on_plan_id": str(plan.based_on_plan_id) if plan.based_on_plan_id else None,
            "approved_at": as_utc(plan.approved_at).isoformat() if plan.approved_at else None,
            "approved_by": plan.approved_by,
            "created_at": as_utc(plan.created_at).isoformat() if plan.created_at else None,
            "is_demo": plan.is_demo,
            "notes": plan.notes,
        }

    def _plan_row(self, plan_id: uuid.UUID) -> ProductionPlan:
        plan = self.session.get(ProductionPlan, plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail="نسخه برنامه یافت نشد.")
        return plan

    def detail(self, plan_id: uuid.UUID) -> dict[str, Any]:
        plan = self._plan_row(plan_id)
        operations = list(
            self.session.scalars(
                select(ScheduledOperation)
                .where(ScheduledOperation.plan_id == plan.id)
                .order_by(ScheduledOperation.start_at, ScheduledOperation.sequence)
            )
        )
        rows = [self._serialize_operation(operation) for operation in operations]
        return {
            "plan": self._serialize_plan(plan),
            "operations": rows,
            "summary": self._summarize(plan, operations),
        }

    def _serialize_operation(self, operation: ScheduledOperation) -> dict[str, Any]:
        product = self.session.get(Product, operation.product_id)
        machine = self.session.get(Machine, operation.machine_id) if operation.machine_id else None
        mold = self.session.get(Mold, operation.mold_id) if operation.mold_id else None
        order = (
            self.session.get(ProductionOrder, operation.order_id)
            if operation.order_id
            else None
        )
        return {
            "id": str(operation.id),
            "order_id": str(operation.order_id) if operation.order_id else None,
            "order_code": order.order_code if order else None,
            "product_id": str(operation.product_id),
            "product_label": display_label(product),
            "machine_id": str(operation.machine_id) if operation.machine_id else None,
            "machine_label": display_label(machine),
            "mold_id": str(operation.mold_id) if operation.mold_id else None,
            "mold_label": display_label(mold),
            "stage_id": str(operation.stage_id) if operation.stage_id else None,
            "route_operation_id": str(operation.route_operation_id)
            if operation.route_operation_id
            else None,
            "quantity": float(operation.quantity),
            "produced_quantity": float(operation.produced_quantity),
            "start_at": as_utc(operation.start_at).isoformat(),
            "end_at": as_utc(operation.end_at).isoformat(),
            "setup_minutes": operation.setup_minutes,
            "sequence": operation.sequence,
            "status": operation.status.value,
            "is_locked": operation.is_locked,
            "notes": operation.notes,
        }

    def _summarize(
        self, plan: ProductionPlan, operations: list[ScheduledOperation]
    ) -> dict[str, Any]:
        by_product: dict[uuid.UUID, dict[str, Any]] = {}
        by_machine: dict[uuid.UUID | None, dict[str, Any]] = {}
        for operation in operations:
            product_entry = by_product.setdefault(
                operation.product_id,
                {
                    "product_id": str(operation.product_id),
                    "product_label": display_label(self.session.get(Product, operation.product_id)),
                    "quantity": 0.0,
                    "operations": 0,
                    "machine_minutes": 0.0,
                },
            )
            minutes = (as_utc(operation.end_at) - as_utc(operation.start_at)).total_seconds() / 60
            product_entry["quantity"] += float(operation.quantity)
            product_entry["operations"] += 1
            product_entry["machine_minutes"] += minutes

            machine_entry = by_machine.setdefault(
                operation.machine_id,
                {
                    "machine_id": str(operation.machine_id) if operation.machine_id else None,
                    "machine_label": display_label(
                        self.session.get(Machine, operation.machine_id)
                        if operation.machine_id
                        else None
                    ),
                    "operations": 0,
                    "machine_minutes": 0.0,
                    "setup_minutes": 0.0,
                },
            )
            machine_entry["operations"] += 1
            machine_entry["machine_minutes"] += minutes
            machine_entry["setup_minutes"] += operation.setup_minutes

        starts = [as_utc(operation.start_at) for operation in operations]
        ends = [as_utc(operation.end_at) for operation in operations]
        makespan_hours = (
            (max(ends) - min(starts)).total_seconds() / 3600 if operations else 0.0
        )
        return {
            "operations": len(operations),
            "by_product": sorted(by_product.values(), key=lambda item: -item["quantity"]),
            "by_machine": sorted(
                by_machine.values(), key=lambda item: -(item["machine_minutes"])
            ),
            "makespan_hours": round(makespan_hours, 2),
            "setup_minutes": sum(operation.setup_minutes for operation in operations),
            "scheduled_count": plan.scheduled_count,
            "unscheduled_count": plan.unscheduled_count,
        }

    # ------------------------------------------------------------- عملیات برنامه
    def approve(self, plan_id: uuid.UUID, actor: str | None) -> dict[str, Any]:
        plan = self._plan_row(plan_id)
        if plan.status in {PlanStatus.CANCELLED}:
            raise HTTPException(status_code=409, detail="برنامه لغوشده قابل تأیید نیست.")
        plan.status = PlanStatus.APPROVED
        plan.approved_at = utcnow()
        plan.approved_by = actor
        self.session.commit()
        return self.detail(plan.id)

    def release(self, plan_id: uuid.UUID) -> dict[str, Any]:
        plan = self._plan_row(plan_id)
        if plan.status not in {PlanStatus.APPROVED, PlanStatus.RELEASED, PlanStatus.IN_PROGRESS}:
            raise HTTPException(
                status_code=409,
                detail="برای ابلاغ، برنامه باید ابتدا تأیید شده باشد.",
            )
        plan.status = (
            PlanStatus.IN_PROGRESS if plan.status == PlanStatus.IN_PROGRESS else PlanStatus.RELEASED
        )
        operations = self.session.scalars(
            select(ScheduledOperation).where(
                ScheduledOperation.plan_id == plan.id,
                ScheduledOperation.status == OperationStatus.PLANNED,
            )
        )
        for operation in operations:
            operation.status = OperationStatus.RELEASED
        self.session.commit()
        return self.detail(plan.id)

    def replan(self, plan_id: uuid.UUID, payload: ReplanRequest) -> dict[str, Any]:
        base = self._plan_row(plan_id)
        operations = list(
            self.session.scalars(
                select(ScheduledOperation)
                .where(ScheduledOperation.plan_id == base.id)
                .order_by(ScheduledOperation.start_at)
            )
        )
        locked = [
            operation
            for operation in operations
            if operation.is_locked or operation.status not in {OperationStatus.PLANNED}
        ]

        start = as_utc(base.period_start).date()
        end = (as_utc(base.period_end) - timedelta(days=1)).date()
        self._busy_machines = {}
        self._busy_molds = {}
        for operation in locked:
            if operation.machine_id:
                self._busy_machines.setdefault(operation.machine_id, []).append(
                    (as_utc(operation.start_at), as_utc(operation.end_at))
                )
            if operation.mold_id:
                self._busy_molds.setdefault(operation.mold_id, []).append(
                    (as_utc(operation.start_at), as_utc(operation.end_at))
                )

        order_ids = {operation.order_id for operation in operations if operation.order_id}
        produced_by_order: dict[uuid.UUID, Decimal] = {}
        for operation in operations:
            if operation.order_id is None:
                continue
            produced_by_order[operation.order_id] = max(
                produced_by_order.get(operation.order_id, Decimal("0")),
                Decimal(operation.produced_quantity or 0),
            )
        quantities: dict[uuid.UUID, Decimal] = {}
        if order_ids:
            for order in self.session.scalars(
                select(ProductionOrder).where(ProductionOrder.id.in_(order_ids))
            ):
                quantities[order.id] = max(
                    Decimal(order.quantity) - produced_by_order.get(order.id, Decimal("0")),
                    Decimal("0"),
                )

        payload_generate = PlanGenerateRequest(
            period_start=start,
            period_end=end,
            name=payload.name or base.name,
            horizon_type=base.horizon_type,  # type: ignore[arg-type]
            scope_line_id=base.scope_line_id,
            order_ids=sorted(order_ids, key=str) if order_ids else None,
            notes=payload.notes,
        )
        result = self.generate(payload_generate, quantities=quantities)

        new_plan = self._plan_row(uuid.UUID(result["plan"]["id"]))
        for operation in locked:
            self.session.add(
                ScheduledOperation(
                    plan_id=new_plan.id,
                    order_id=operation.order_id,
                    product_id=operation.product_id,
                    route_operation_id=operation.route_operation_id,
                    stage_id=operation.stage_id,
                    machine_id=operation.machine_id,
                    mold_id=operation.mold_id,
                    compound_id=operation.compound_id,
                    quantity=operation.quantity,
                    produced_quantity=operation.produced_quantity,
                    start_at=operation.start_at,
                    end_at=operation.end_at,
                    setup_minutes=operation.setup_minutes,
                    sequence=operation.sequence,
                    status=operation.status,
                    is_locked=True,
                    notes="از نسخه قبلی حفظ شد (عملیات قطعی/در حال اجرا)",
                )
            )
        new_plan.scheduled_count += len(locked)
        new_plan.based_on_plan_id = base.id
        if payload.notes:
            new_plan.notes = payload.notes
        self.session.commit()
        return self.detail(new_plan.id)

    def move_operation(
        self, plan_id: uuid.UUID, operation_id: uuid.UUID, start_at: datetime
    ) -> dict[str, Any]:
        """جابه‌جایی دستی عملیات با حفظ مدت، بدون تداخل دستگاه/قالب و بیرون از شیفت."""
        plan = self._plan_row(plan_id)
        if plan.status in {PlanStatus.COMPLETED, PlanStatus.CANCELLED}:
            raise HTTPException(
                status_code=409, detail="برنامه تکمیل/لغو‌شده قابل ویرایش نیست."
            )
        operation = self.session.get(ScheduledOperation, operation_id)
        if operation is None or operation.plan_id != plan.id:
            raise HTTPException(status_code=404, detail="عملیات در این برنامه یافت نشد.")
        if operation.is_locked:
            raise HTTPException(
                status_code=409,
                detail="این عملیات قطعی/در حال اجراست و از این مسیر جابه‌جا نمی‌شود.",
            )
        if float(operation.produced_quantity or 0) > 0 or operation.status not in {
            OperationStatus.PLANNED,
            OperationStatus.RELEASED,
        }:
            raise HTTPException(
                status_code=409, detail="عملیات شروع/تکمیل‌شده قابل جابه‌جایی نیست."
            )

        duration = as_utc(operation.end_at) - as_utc(operation.start_at)
        if duration.total_seconds() <= 0:
            raise HTTPException(status_code=422, detail="مدت عملیات نامعتبر است.")
        new_start = as_utc(start_at)
        new_end = new_start + duration

        period_start = as_utc(plan.period_start)
        period_end = as_utc(plan.period_end)
        if new_start < period_start or new_end > period_end:
            raise HTTPException(
                status_code=422,
                detail="زمان جدید باید داخل بازه برنامه باشد.",
            )

        conflicts = self.session.scalars(
            select(ScheduledOperation).where(
                ScheduledOperation.plan_id == plan.id,
                ScheduledOperation.id != operation.id,
            )
        )
        for other in conflicts:
            other_start = as_utc(other.start_at)
            other_end = as_utc(other.end_at)
            if other_end <= new_start or new_end <= other_start:
                continue
            same_machine = operation.machine_id and other.machine_id == operation.machine_id
            same_mold = operation.mold_id and other.mold_id == operation.mold_id
            if same_machine or same_mold:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "در این زمان عملیات دیگری روی همین "
                        + ("دستگاه" if same_machine else "قالب")
                        + " برنامه‌ریزی شده است."
                    ),
                )

        machine = self.session.get(Machine, operation.machine_id) if operation.machine_id else None
        try:
            calendar = self._calendar(
                as_utc(plan.period_start).date(),
                (as_utc(plan.period_end) - timedelta(days=1)).date(),
            )
        except HTTPException:
            calendar = None
        if calendar is not None:
            machine_calendar = self._calendar_for(machine) or calendar
            available = machine_calendar.available_minutes(new_start, new_end)
            if available + 1 < duration.total_seconds() / 60:
                raise HTTPException(
                    status_code=422,
                    detail="بخشی از بازه جدید خارج از ساعت کاری شیفت‌ها است.",
                )

        operation.start_at = new_start
        operation.end_at = new_end
        self.session.commit()
        self.session.refresh(operation)
        return self._serialize_operation(operation)

    def compare(self, plan_id: uuid.UUID, other_id: uuid.UUID) -> dict[str, Any]:
        first = self.detail(plan_id)
        second = self.detail(other_id)

        def _products(detail: dict[str, Any]) -> dict[str, float]:
            return {
                item["product_label"] or item["product_id"]: item["quantity"]
                for item in detail["summary"]["by_product"]
            }

        first_products = _products(first)
        second_products = _products(second)
        labels = sorted(set(first_products) | set(second_products))
        return {
            "left": {"plan": first["plan"], "summary": first["summary"]},
            "right": {"plan": second["plan"], "summary": second["summary"]},
            "products": [
                {
                    "product_label": label,
                    "left_quantity": first_products.get(label, 0.0),
                    "right_quantity": second_products.get(label, 0.0),
                    "delta": second_products.get(label, 0.0) - first_products.get(label, 0.0),
                }
                for label in labels
            ],
            "makespan_delta_hours": round(
                second["summary"]["makespan_hours"] - first["summary"]["makespan_hours"], 2
            ),
            "setup_delta_minutes": second["summary"]["setup_minutes"]
            - first["summary"]["setup_minutes"],
        }

    def jobs(self, limit: int = 50) -> dict[str, Any]:
        rows = list(
            self.session.scalars(
                select(PlanningJob)
                .order_by(PlanningJob.created_at.desc())
                .limit(min(max(limit, 1), 200))
            )
        )
        return {
            "items": [
                {
                    "id": str(row.id),
                    "plan_id": str(row.plan_id) if row.plan_id else None,
                    "status": row.status.value,
                    "solver_status": row.solver_status,
                    "scheduled_count": row.scheduled_count,
                    "unscheduled_count": row.unscheduled_count,
                    "duration_seconds": float(row.duration_seconds or 0),
                    "message": row.message,
                    "created_at": as_utc(row.created_at).isoformat() if row.created_at else None,
                }
                for row in rows
            ]
        }
