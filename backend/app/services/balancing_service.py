"""توزیع سفارش‌های باز بین خطوط با حل‌گر CP-SAT (OR-Tools).

این مدل جایگزین زمان‌بندی جزئی نیست؛ یک تصمیم تاکتیکی می‌گیرد: با ظرفیت واقعی
هر خط و هر محصول در بازه انتخابی، مقدار هر سفارش را بین خطوط تقسیم می‌کند تا
مقدار تخصیص‌نیافته کمینه و بدترین نسبت بار به ظرفیت (گلوگاه) کوچک شود. هیچ خطی
از ظرفیت محصول خود بیشتر بار نمی‌گیرد؛ مانده هر سفارش با دلیل گزارش می‌شود.
"""

from __future__ import annotations

import math
import uuid
from collections import defaultdict
from datetime import date
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Product
from app.models.enums import OrderStatus
from app.models.orders import ProductionOrder
from app.repositories.base import display_label
from app.services.capacity_service import CapacityService

RATIO_SCALE = 1000  # دقت نسبت بار/ظرفیت
UNASSIGNED_WEIGHT = 1_000_000


def _load_ortools():
    try:
        from ortools.sat.python import cp_model  # type: ignore

        return cp_model
    except ImportError as error:  # pragma: no cover - وابستگی در requirements هست
        raise HTTPException(
            status_code=503,
            detail="کتابخانه OR-Tools نصب نیست؛ برای توزیع بهینه، ortools را نصب کنید.",
        ) from error


class BalancingService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _line_capacity(
        self, start: date, end: date, line_id: uuid.UUID | None
    ) -> dict[uuid.UUID, dict[str, Any]]:
        overview = CapacityService(self.session).overview(start=start, end=end)
        lines: dict[uuid.UUID, dict[str, Any]] = {}
        for machine in overview["machines"]:
            raw_line = machine.get("line_id")
            if not raw_line:
                continue
            current_line_id = uuid.UUID(raw_line)
            if line_id is not None and current_line_id != line_id:
                continue
            entry = lines.setdefault(
                current_line_id,
                {
                    "line_id": str(current_line_id),
                    "code": machine.get("line_code"),
                    "minutes": 0.0,
                    "capacity": defaultdict(int),
                },
            )
            entry["minutes"] += float(machine.get("effective_minutes") or 0)
            for product in machine.get("products", []):
                entry["capacity"][product["product_id"]] += int(product["capacity_quantity"])
        return lines

    def _product_row(
        self,
        product_key: str,
        quantity: int,
        capacity_by_line: dict[uuid.UUID, dict[str, int]],
    ) -> dict[str, Any]:
        capacity = sum(capacity_by_line[key].get(product_key, 0) for key in capacity_by_line)
        product = self.session.get(Product, uuid.UUID(product_key))
        return {
            "product_id": product_key,
            "product_label": display_label(product),
            "demand_quantity": quantity,
            "capacity_quantity": capacity,
            "gap_quantity": max(quantity - capacity, 0),
        }

    def balance(
        self,
        *,
        start: date,
        end: date,
        line_id: uuid.UUID | None = None,
        time_limit_seconds: int = 10,
    ) -> dict[str, Any]:
        cp_model = _load_ortools()
        lines = self._line_capacity(start, end, line_id)
        if not lines:
            raise HTTPException(
                status_code=422,
                detail="برای بازه انتخابی خطی با ظرفیت و شیفت فعال یافت نشد.",
            )
        capacity_by_line = {
            key: {product: value for product, value in entry["capacity"].items() if value > 0}
            for key, entry in lines.items()
        }

        orders = [
            order
            for order in self.session.scalars(
                select(ProductionOrder).where(
                    ProductionOrder.status == OrderStatus.ACTIVE,
                    ProductionOrder.deleted_at.is_(None),
                )
            )
            if (order.quantity or 0) > 0
        ]
        orders.sort(key=lambda order: (order.due_date or date.max, order.order_code))

        unschedulable: list[dict[str, Any]] = []
        demands: dict[uuid.UUID, tuple[ProductionOrder, int, list[uuid.UUID]]] = {}
        for order in orders:
            product_key = str(order.product_id)
            eligible = [
                key for key, capacity in capacity_by_line.items() if product_key in capacity
            ]
            if not eligible:
                unschedulable.append(
                    {
                        "order_id": str(order.id),
                        "order_code": order.order_code,
                        "reason": "هیچ خطی در این بازه قابلیت تولید این محصول را ندارد.",
                        "quantity": float(order.quantity),
                    }
                )
                continue
            demands[order.id] = (order, int(math.ceil(float(order.quantity))), eligible)

        if not demands:
            return {
                "solver_status": "optimal",
                "objective": None,
                "lines": [],
                "assignments": [],
                "bottlenecks": [],
                "unschedulable": unschedulable,
                "notes": ["هیچ سفارش بازی برای توزیع بین خطوط وجود ندارد."],
            }

        model = cp_model.CpModel()
        flow: dict[tuple[uuid.UUID, uuid.UUID], Any] = {}
        for order_id, (_order, quantity, eligible) in demands.items():
            for key in eligible:
                flow[(order_id, key)] = model.NewIntVar(0, quantity, f"f_{order_id}_{key}")

        # ظرفیت هر خط به تفکیک محصول
        for key, capacity in capacity_by_line.items():
            for product_key, limit in capacity.items():
                terms = [
                    flow[(order_id, key)]
                    for order_id, (order, _quantity, _eligible) in demands.items()
                    if str(order.product_id) == product_key and (order_id, key) in flow
                ]
                if terms:
                    model.Add(sum(terms) <= limit)

        # کمینه‌سازی بدترین نسبت بار به ظرفیت
        bottleneck = model.NewIntVar(0, 1000 * RATIO_SCALE, "bottleneck")
        for key, entry in lines.items():
            total_capacity = sum(entry["capacity"].values())
            if total_capacity <= 0:
                continue
            terms = [
                flow[(order_id, key)]
                for (order_id, current_key) in flow
                if current_key == key
            ]
            if not terms:
                continue
            model.Add(bottleneck * total_capacity >= sum(terms) * RATIO_SCALE)

        # مقدار تخصیص‌نیافته گران‌ترین بخش هدف است تا حل‌گر تا حد ظرفیت تخصیص دهد.
        unassigned_terms = []
        for order_id, (_order, quantity, eligible) in demands.items():
            unassigned_terms.append(quantity - sum(flow[(order_id, key)] for key in eligible))
        unassigned_total = model.NewIntVar(0, 10**12, "unassigned")
        model.Add(unassigned_total == sum(unassigned_terms))
        model.Minimize(unassigned_total * UNASSIGNED_WEIGHT + bottleneck)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = float(time_limit_seconds)
        solver.parameters.num_search_workers = 4
        status = solver.Solve(model)
        status_name = solver.StatusName(status).lower()

        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return {
                "solver_status": status_name,
                "objective": None,
                "lines": [],
                "assignments": [],
                "bottlenecks": [],
                "unschedulable": unschedulable,
                "notes": ["حل‌گر نتوانست توزیع امکان‌پذیری پیدا کند؛ بازه یا ظرفیت را تغییر دهید."],
            }

        line_loads: dict[uuid.UUID, int] = defaultdict(int)
        assigned_by_order: dict[uuid.UUID, int] = defaultdict(int)
        assignment_rows: list[dict[str, Any]] = []
        for (order_id, key), variable in flow.items():
            value = solver.Value(variable)
            if value <= 0:
                continue
            order = demands[order_id][0]
            line_loads[key] += value
            assigned_by_order[order_id] += value
            assignment_rows.append(
                {
                    "order_id": str(order.id),
                    "order_code": order.order_code,
                    "product_id": str(order.product_id),
                    "product_label": display_label(self.session.get(Product, order.product_id)),
                    "quantity": float(value),
                    "ordered_quantity": float(order.quantity),
                    "due_date": order.due_date.isoformat() if order.due_date else None,
                    "line_id": str(key),
                    "line_code": lines[key]["code"],
                }
            )

        remaining_by_product: dict[str, int] = defaultdict(int)
        for order_id, (order, quantity, _eligible) in demands.items():
            remaining = quantity - assigned_by_order.get(order_id, 0)
            if remaining <= 0:
                continue
            remaining_by_product[str(order.product_id)] += remaining
            unschedulable.append(
                {
                    "order_id": str(order.id),
                    "order_code": order.order_code,
                    "reason": "ظرفیت خطوط در این بازه برای کل مقدار سفارش کافی نبود.",
                    "quantity": float(remaining),
                }
            )

        bottlenecks = sorted(
            (
                self._product_row(product_key, quantity, capacity_by_line)
                for product_key, quantity in remaining_by_product.items()
            ),
            key=lambda item: -item["gap_quantity"],
        )

        line_rows = []
        for key, entry in lines.items():
            total_capacity = sum(entry["capacity"].values())
            assigned = line_loads.get(key, 0)
            line_rows.append(
                {
                    "line_id": entry["line_id"],
                    "code": entry["code"],
                    "capacity_quantity": total_capacity,
                    "assigned_quantity": assigned,
                    "load_ratio": round(assigned / total_capacity, 4) if total_capacity else 0.0,
                    "effective_hours": round(entry["minutes"] / 60, 2),
                }
            )

        notes = [
            "مقدار هر سفارش بین خطوط تقسیم شد تا کمبود تخصیص کمینه و گلوگاه کوچک شود.",
            "ظرفیت هر خط به تفکیک محصول محدودیت دارد؛ مقدار تخصیص‌داده‌شده از آن بیشتر نمی‌شود.",
            "این توزیع پیشنهادی است و برنامه تولید را تغییر نمی‌دهد.",
        ]
        if unschedulable:
            notes.append(
                f"{len(unschedulable)} مورد کامل تخصیص نیافت؛ مقدار مانده در گلوگاه‌ها آمده است."
            )

        return {
            "solver_status": status_name,
            "objective": round(solver.Value(bottleneck) / RATIO_SCALE, 4),
            "routing_seconds": round(solver.WallTime(), 3),
            "lines": sorted(line_rows, key=lambda item: item["code"] or ""),
            "assignments": sorted(assignment_rows, key=lambda item: item["line_code"] or ""),
            "bottlenecks": bottlenecks,
            "unschedulable": unschedulable,
            "notes": notes,
        }
