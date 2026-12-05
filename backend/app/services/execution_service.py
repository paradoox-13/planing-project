"""اجرای تولید و ثبت واقعی (فاز ۶).

هر ثبت تولید می‌تواند به‌طور هم‌زمان موجودی را هم حرکت دهد: ورود محصول سالم به
انبار مقصد و کسر کامپاند مصرفی از انبار مواد. همه این تغییرات در یک تراکنش
دیتابیس انجام می‌شود تا موجودی و برنامه هرگز از هم جدا نشوند.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.base import utcnow
from app.models.catalog import Machine, Mold, Product
from app.models.enums import (
    ItemType,
    OperationStatus,
    PlanStatus,
    TransactionType,
)
from app.models.execution import ProductionActual, QualityInspection, ScrapRecord
from app.models.orders import ProductionOrder
from app.models.planning import ProductionPlan, ScheduledOperation
from app.repositories.base import display_label
from app.schemas.base_data import TransactionCreate
from app.schemas.planning import ActualCreate, InspectionCreate
from app.services.inventory_service import InventoryService

ACTIVE_PLAN_STATUSES = {
    PlanStatus.APPROVED,
    PlanStatus.RELEASED,
    PlanStatus.IN_PROGRESS,
    PlanStatus.PARTIALLY_COMPLETED,
}


def _item_type(product: Product) -> ItemType:
    return product.item_type


class ExecutionService:
    def __init__(self, session: Session) -> None:
        self.session = session

    # ------------------------------------------------------------- عملیات
    def operations(self, plan_id: uuid.UUID | None = None, limit: int = 300) -> dict[str, Any]:
        query = select(ScheduledOperation).order_by(
            ScheduledOperation.start_at, ScheduledOperation.sequence
        )
        if plan_id is not None:
            query = query.where(ScheduledOperation.plan_id == plan_id)
        else:
            active_plans = select(ProductionPlan.id).where(
                ProductionPlan.status.in_(list(ACTIVE_PLAN_STATUSES))
            )
            query = query.where(ScheduledOperation.plan_id.in_(active_plans))
        operations = list(self.session.scalars(query.limit(min(max(limit, 1), 1000))))
        return {"items": [self._serialize_operation(operation) for operation in operations]}

    def _serialize_operation(self, operation: ScheduledOperation) -> dict[str, Any]:
        plan = self.session.get(ProductionPlan, operation.plan_id)
        return {
            "id": str(operation.id),
            "plan_id": str(operation.plan_id),
            "plan_name": plan.name if plan else None,
            "plan_version": plan.version if plan else None,
            "order_id": str(operation.order_id) if operation.order_id else None,
            "product_id": str(operation.product_id),
            "product_label": display_label(self.session.get(Product, operation.product_id)),
            "machine_label": display_label(
                self.session.get(Machine, operation.machine_id) if operation.machine_id else None
            ),
            "mold_label": display_label(
                self.session.get(Mold, operation.mold_id) if operation.mold_id else None
            ),
            "quantity": float(operation.quantity),
            "produced_quantity": float(operation.produced_quantity),
            "remaining_quantity": max(
                float(operation.quantity) - float(operation.produced_quantity), 0.0
            ),
            "start_at": operation.start_at.isoformat() if operation.start_at else None,
            "end_at": operation.end_at.isoformat() if operation.end_at else None,
            "status": operation.status.value,
            "is_locked": operation.is_locked,
        }

    def set_operation_status(
        self, operation_id: uuid.UUID, status: str, notes: str | None
    ) -> dict[str, Any]:
        operation = self.session.get(ScheduledOperation, operation_id)
        if operation is None:
            raise HTTPException(status_code=404, detail="عملیات برنامه‌ریزی‌شده یافت نشد.")
        try:
            operation.status = OperationStatus(status)
        except ValueError:
            raise HTTPException(status_code=422, detail="وضعیت انتخاب‌شده معتبر نیست.") from None
        if notes is not None:
            operation.notes = notes
        if status in {"in_progress", "paused", "completed", "blocked"}:
            operation.is_locked = True
        self.session.flush()
        return self._serialize_operation(operation)

    # ------------------------------------------------------------- ثبت تولید
    def record_actual(self, payload: ActualCreate) -> dict[str, Any]:
        product = self.session.get(Product, payload.product_id)
        if product is None:
            raise HTTPException(status_code=422, detail="محصول انتخاب‌شده یافت نشد.")

        operation: ScheduledOperation | None = None
        if payload.scheduled_operation_id is not None:
            operation = self.session.get(ScheduledOperation, payload.scheduled_operation_id)
            if operation is None:
                raise HTTPException(status_code=404, detail="عملیات برنامه‌ریزی‌شده یافت نشد.")
            if operation.status == OperationStatus.CANCELLED:
                raise HTTPException(status_code=409, detail="این عملیات لغو شده است.")
            plan = self.session.get(ProductionPlan, operation.plan_id)
            if plan is not None and plan.status == PlanStatus.DRAFT:
                raise HTTPException(
                    status_code=409,
                    detail="این برنامه هنوز تأیید/ابلاغ نشده است؛ ابتدا برنامه را تأیید کنید.",
                )

        good = Decimal(payload.good_quantity)
        scrap = Decimal(payload.scrap_quantity)
        occurred = payload.started_at

        actual = ProductionActual(
            scheduled_operation_id=payload.scheduled_operation_id,
            order_id=payload.order_id or (operation.order_id if operation else None),
            product_id=payload.product_id,
            machine_id=payload.machine_id or (operation.machine_id if operation else None),
            mold_id=payload.mold_id or (operation.mold_id if operation else None),
            started_at=payload.started_at,
            ended_at=payload.ended_at,
            good_quantity=good,
            scrap_quantity=scrap,
            compound_used_quantity=payload.compound_used_quantity,
            material_used_quantity=payload.material_used_quantity,
            operator_name=payload.operator_name,
            shift_id=payload.shift_id,
            downtime_reason=payload.downtime_reason,
            recorded_by=payload.recorded_by,
            notes=payload.notes,
        )
        self.session.add(actual)
        self.session.flush()

        if scrap > 0:
            self.session.add(
                ScrapRecord(
                    production_actual_id=actual.id,
                    product_id=payload.product_id,
                    quantity=scrap,
                    reason=payload.scrap_reason or payload.downtime_reason,
                    shift_id=payload.shift_id,
                )
            )

        inventory = InventoryService(self.session)
        transactions: list[dict[str, Any]] = []

        if good > 0 and payload.produced_to_location_id is not None:
            transactions.append(
                inventory.create_transaction(
                    TransactionCreate(
                        transaction_type=TransactionType.PRODUCTION,
                        item_type=_item_type(product),
                        product_id=product.id,
                        quantity=good,
                        to_location_id=payload.produced_to_location_id,
                        occurred_at=occurred,
                        reference=f"actual:{actual.id}",
                        notes="ورود محصول از ثبت تولید",
                    )
                )
            )

        if payload.compound_used_quantity > 0:
            compound_id = operation.compound_id if operation else None
            if compound_id is None:
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "برای کسر کامپاند مصرفی، عملیات باید به یک کامپاند متصل باشد "
                        "(یا مصرف را در تراکنش موجودی ثبت کنید)."
                    ),
                )
            transactions.append(
                inventory.create_transaction(
                    TransactionCreate(
                        transaction_type=TransactionType.CONSUMPTION,
                        item_type=ItemType.COMPOUND,
                        compound_id=compound_id,
                        quantity=payload.compound_used_quantity,
                        from_location_id=payload.compound_from_location_id,
                        occurred_at=occurred,
                        reference=f"actual:{actual.id}",
                        notes="مصرف کامپاند در ثبت تولید",
                    )
                )
            )

        if operation is not None:
            operation.produced_quantity = Decimal(operation.produced_quantity) + good
            operation.is_locked = True
            if operation.produced_quantity >= operation.quantity:
                operation.status = OperationStatus.COMPLETED
            else:
                operation.status = OperationStatus.IN_PROGRESS
            self._refresh_plan_status(operation.plan_id)

        self.session.flush()
        result = self._serialize_actual(actual)
        result["transactions"] = transactions
        result["operation"] = self._serialize_operation(operation) if operation else None
        return result

    def _refresh_plan_status(self, plan_id: uuid.UUID) -> None:
        plan = self.session.get(ProductionPlan, plan_id)
        if plan is None or plan.status not in ACTIVE_PLAN_STATUSES:
            return
        operations = list(
            self.session.scalars(
                select(ScheduledOperation).where(ScheduledOperation.plan_id == plan_id)
            )
        )
        if not operations:
            return
        completed = [op for op in operations if op.status == OperationStatus.COMPLETED]
        started = [
            op
            for op in operations
            if op.status in {OperationStatus.IN_PROGRESS, OperationStatus.PAUSED}
        ]
        if len(completed) == len(operations):
            plan.status = PlanStatus.COMPLETED
        elif started:
            plan.status = PlanStatus.IN_PROGRESS
        elif completed:
            plan.status = PlanStatus.PARTIALLY_COMPLETED

    # ------------------------------------------------------------- خواندن
    def _serialize_actual(self, actual: ProductionActual) -> dict[str, Any]:
        return {
            "id": str(actual.id),
            "scheduled_operation_id": str(actual.scheduled_operation_id)
            if actual.scheduled_operation_id
            else None,
            "order_id": str(actual.order_id) if actual.order_id else None,
            "order_code": (
                self.session.get(ProductionOrder, actual.order_id).order_code
                if actual.order_id
                else None
            ),
            "product_id": str(actual.product_id),
            "product_label": display_label(self.session.get(Product, actual.product_id)),
            "machine_label": display_label(
                self.session.get(Machine, actual.machine_id) if actual.machine_id else None
            ),
            "started_at": actual.started_at.isoformat() if actual.started_at else None,
            "ended_at": actual.ended_at.isoformat() if actual.ended_at else None,
            "good_quantity": float(actual.good_quantity),
            "scrap_quantity": float(actual.scrap_quantity),
            "compound_used_quantity": float(actual.compound_used_quantity),
            "operator_name": actual.operator_name,
            "downtime_reason": actual.downtime_reason,
            "recorded_by": actual.recorded_by,
            "notes": actual.notes,
            "created_at": actual.created_at.isoformat() if actual.created_at else None,
        }

    def actuals(self, limit: int = 100) -> dict[str, Any]:
        rows = list(
            self.session.scalars(
                select(ProductionActual)
                .order_by(ProductionActual.started_at.desc())
                .limit(min(max(limit, 1), 500))
            )
        )
        return {"items": [self._serialize_actual(row) for row in rows]}

    def create_inspection(self, payload: InspectionCreate) -> dict[str, Any]:
        product = self.session.get(Product, payload.product_id)
        if product is None:
            raise HTTPException(status_code=422, detail="محصول انتخاب‌شده یافت نشد.")
        if payload.production_actual_id is not None:
            exists = self.session.get(ProductionActual, payload.production_actual_id)
            if exists is None:
                raise HTTPException(status_code=422, detail="ثبت تولید انتخاب‌شده یافت نشد.")
        inspection = QualityInspection(
            production_actual_id=payload.production_actual_id,
            product_id=payload.product_id,
            inspected_at=payload.inspected_at,
            inspected_quantity=payload.inspected_quantity,
            approved_quantity=payload.approved_quantity,
            rejected_quantity=payload.rejected_quantity,
            reject_reason=payload.reject_reason,
            rework_possible=payload.rework_possible,
            inspected_by=payload.inspected_by,
            notes=payload.notes,
        )
        self.session.add(inspection)
        self.session.flush()
        return self._serialize_inspection(inspection)

    def _serialize_inspection(self, inspection: QualityInspection) -> dict[str, Any]:
        return {
            "id": str(inspection.id),
            "production_actual_id": str(inspection.production_actual_id)
            if inspection.production_actual_id
            else None,
            "product_id": str(inspection.product_id),
            "product_label": display_label(
                self.session.get(Product, inspection.product_id)
            ),
            "inspected_at": inspection.inspected_at.isoformat()
            if inspection.inspected_at
            else None,
            "inspected_quantity": float(inspection.inspected_quantity),
            "approved_quantity": float(inspection.approved_quantity),
            "rejected_quantity": float(inspection.rejected_quantity),
            "reject_reason": inspection.reject_reason,
            "rework_possible": inspection.rework_possible,
            "inspected_by": inspection.inspected_by,
            "notes": inspection.notes,
        }

    def inspections(self, limit: int = 100) -> dict[str, Any]:
        rows = list(
            self.session.scalars(
                select(QualityInspection)
                .order_by(QualityInspection.inspected_at.desc())
                .limit(min(max(limit, 1), 500))
            )
        )
        return {"items": [self._serialize_inspection(row) for row in rows]}

    def summary(self) -> dict[str, Any]:
        planned = self.session.scalar(
            select(func.coalesce(func.sum(ScheduledOperation.quantity), 0)).where(
                ScheduledOperation.plan_id.in_(
                    select(ProductionPlan.id).where(
                        ProductionPlan.status.in_(list(ACTIVE_PLAN_STATUSES))
                    )
                )
            )
        ) or Decimal("0")
        produced = self.session.scalar(
            select(func.coalesce(func.sum(ProductionActual.good_quantity), 0))
        ) or Decimal("0")
        scrap = self.session.scalar(
            select(func.coalesce(func.sum(ProductionActual.scrap_quantity), 0))
        ) or Decimal("0")
        actuals_count = int(
            self.session.scalar(select(func.count()).select_from(ProductionActual)) or 0
        )
        status_rows = self.session.execute(
            select(ScheduledOperation.status, func.count())
            .where(
                ScheduledOperation.plan_id.in_(
                    select(ProductionPlan.id).where(
                        ProductionPlan.status.in_(list(ACTIVE_PLAN_STATUSES))
                    )
                )
            )
            .group_by(ScheduledOperation.status)
        ).all()
        total = float(planned) or 0.0
        return {
            "planned_quantity": float(planned),
            "produced_quantity": float(produced),
            "scrap_quantity": float(scrap),
            "completion_ratio": round(float(produced) / total, 4) if total > 0 else 0.0,
            "scrap_ratio": round(
                float(scrap) / (float(produced) + float(scrap)), 4
            )
            if (float(produced) + float(scrap)) > 0
            else 0.0,
            "actuals": actuals_count,
            "status_breakdown": {status.value: count for status, count in status_rows},
            "generated_at": utcnow().isoformat(),
        }
