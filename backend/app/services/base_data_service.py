"""منطق تجاری اطلاعات پایه (فاز ۲ و ۳).

همه عملیات CRUD از یک مسیر واحد عبور می‌کنند تا قواعد اعتبارسنجی یک‌جا باشد.
"""

from __future__ import annotations

import math
import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import Uuid, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.catalog import (
    Compound,
    Machine,
    Mold,
    MoldMachineCompatibility,
    Product,
)
from app.models.enums import EquipmentType
from app.models.inventory import InventoryLocation
from app.models.routing import (
    OperationDependency,
    ProcessStage,
    ProductRoute,
    RouteOperation,
)
from app.models.workforce import ShiftDefinition
from app.repositories.base import CrudRepository, display_label
from app.schemas.base_data import RouteOperationIn
from app.services.base_data_specs import RESOURCE_SPECS, ResourceSpec, get_spec, spec_meta

UNIQUE_MESSAGES = {
    "uq_mold_machine": "این قالب قبلاً به همین پرس متصل شده است.",
    "uq_capability_product_mold_machine_rubber": (
        "برای این ترکیب محصول/قالب/پرس/کد رابر قبلاً قابلیت تولید ثبت شده است."
    ),
    "uq_route_product_code": "این کد مسیر برای این محصول و نسخه قبلاً ثبت شده است.",
    "uq_route_op_sequence": "این ترتیب در همین مسیر قبلاً استفاده شده است.",
    "uq_balance_location_item": "برای این محل و قلم قبلاً مانده موجودی وجود دارد.",
    "uq_availability_date_shift": "برای این تاریخ و شیفت قبلاً ظرفیت نیروی انسانی ثبت شده است.",
}


# SQLite نام index را در پیام خطا نمی‌آورد و فقط ستون‌ها را می‌گوید؛
# بنابراین برای پیام دقیق، ستون‌های هر یکتایی هم نگه داشته می‌شود.
UNIQUE_COLUMN_HINTS = {
    "uq_availability_date_shift": ("operator_availability.work_date", "operator_availability.shift_id"),
    "uq_mold_machine": ("mold_machine_compatibility.mold_id", "mold_machine_compatibility.machine_id"),
    "uq_balance_location_item": ("inventory_balances.location_id", "inventory_balances.item_type"),
}


def _constraint_name(error: IntegrityError) -> str | None:
    diag = getattr(getattr(error, "orig", None), "diag", None)
    name = getattr(diag, "constraint_name", None)
    if name:
        return str(name)
    text = str(getattr(error, "orig", error))
    for candidate in UNIQUE_MESSAGES:
        if candidate in text:
            return candidate
    lowered = text.lower()
    for candidate, columns in UNIQUE_COLUMN_HINTS.items():
        if all(column in lowered for column in columns):
            return candidate
    if "UNIQUE" in text.upper():
        return "unique"
    return None


def _conflict(error: IntegrityError) -> HTTPException:
    name = _constraint_name(error)
    if name in UNIQUE_MESSAGES:
        return HTTPException(status_code=409, detail=UNIQUE_MESSAGES[name])
    if name == "unique":
        return HTTPException(
            status_code=409,
            detail="رکوردی با همین کد/شناسه از قبل وجود دارد. کد دیگری انتخاب کنید.",
        )
    if "FOREIGN KEY" in str(getattr(error, "orig", error)).upper():
        return HTTPException(
            status_code=409,
            detail="این رکورد به داده دیگری وابسته است؛ ابتدا رکوردهای وابسته را بررسی کنید.",
        )
    return HTTPException(
        status_code=409,
        detail="ثبت تغییر ممکن نشد؛ داده با محدودیت‌های دیتابیس سازگار نیست.",
    )


class BaseDataService:
    def __init__(self, session: Session) -> None:
        self.session = session

    # ------------------------------------------------------------- کمکی
    def spec(self, name: str) -> ResourceSpec:
        try:
            return get_spec(name)
        except KeyError:
            raise HTTPException(status_code=404, detail=f"موجودیت «{name}» تعریف نشده است.") from None

    def repo(self, spec: ResourceSpec) -> CrudRepository:
        return CrudRepository(self.session, spec.model)

    def _coerce_filters(self, spec: ResourceSpec, filters: dict[str, Any]) -> dict[str, Any]:
        columns = spec.model.__table__.columns
        result: dict[str, Any] = {}
        for name, value in filters.items():
            if value in (None, "") or name not in columns:
                continue
            column_type = columns[name].type
            if isinstance(column_type, Uuid) and isinstance(value, str):
                try:
                    result[name] = uuid.UUID(value)
                except ValueError:
                    raise HTTPException(
                        status_code=422, detail=f"مقدار «{value}» برای {name} شناسه معتبری نیست."
                    ) from None
            elif isinstance(column_type, Uuid):
                result[name] = value
            elif isinstance(value, str) and value.lower() in {"true", "false"}:
                result[name] = value.lower() == "true"
            else:
                result[name] = value
        return result

    def _serialize(self, spec: ResourceSpec, record: Any) -> dict[str, Any]:
        return self.repo(spec).serialize(record, spec.relations)

    # ------------------------------------------------------------- خواندن
    def list_rows(
        self,
        name: str,
        *,
        search: str | None = None,
        filters: dict[str, Any] | None = None,
        sort: str | None = None,
        order: str | None = None,
        page: int = 1,
        page_size: int = 25,
        include_deleted: bool = False,
    ) -> dict[str, Any]:
        spec = self.spec(name)
        page = max(page, 1)
        page_size = min(max(page_size, 1), 200)
        allowed_filters = {key: value for key, value in (filters or {}).items() if key in spec.filters}

        rows, total = self.repo(spec).list(
            search=search,
            search_fields=spec.search_fields,
            filters=self._coerce_filters(spec, allowed_filters),
            sort=sort or spec.order_field,
            descending=(order or "desc").lower() != "asc",
            page=page,
            page_size=page_size,
            include_deleted=include_deleted,
        )
        return {
            "items": [self._serialize(spec, row) for row in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": math.ceil(total / page_size) if total else 0,
        }

    def get_row(self, name: str, record_id: uuid.UUID, include_deleted: bool = False) -> Any:
        spec = self.spec(name)
        record = self.repo(spec).get(record_id, include_deleted=include_deleted)
        if record is None:
            raise HTTPException(status_code=404, detail=f"{spec.singular} مورد نظر یافت نشد.")
        return record

    def detail(self, name: str, record_id: uuid.UUID) -> dict[str, Any]:
        spec = self.spec(name)
        record = self.get_row(name, record_id)
        data = self._serialize(spec, record)
        if spec.name == "routes":
            data["operations"] = self.route_operations(record_id)
            data["graph"] = self.route_graph(record_id)
        return data

    def options(self, name: str, search: str | None = None, limit: int = 50) -> list[dict[str, str]]:
        spec = self.spec(name)
        rows, _total = self.repo(spec).list(
            search=search,
            search_fields=spec.search_fields,
            page=1,
            page_size=min(max(limit, 1), 200),
            sort=spec.order_field,
            descending=False,
        )
        return [{"value": str(row.id), "label": self._option_label(spec, row)} for row in rows]

    def _option_label(self, spec: ResourceSpec, row: Any) -> str:
        if spec.name == "route-operations":
            route = getattr(row, "route", None)
            stage = getattr(row, "stage", None)
            route_label = getattr(route, "code", "") or ""
            stage_label = getattr(stage, "name", "") or ""
            return f"{route_label} › {stage_label} (ترتیب {row.sequence})"
        if spec.name == "orders":
            return f"{row.order_code} — مقدار {row.quantity}"
        return display_label(row)

    # ------------------------------------------------------------- اعتبارسنجی
    def _ensure(self, model: type, record_id: uuid.UUID | None, message: str) -> Any:
        if record_id is None:
            return None
        record = self.session.get(model, record_id)
        if record is None:
            raise HTTPException(status_code=422, detail=message)
        return record

    def _validate(self, spec: ResourceSpec, data: dict[str, Any]) -> dict[str, Any]:
        """قواعد تجاری فراتر از نوع داده."""
        if spec.name == "compatibilities":
            self._ensure(Mold, data.get("mold_id"), "قالب انتخاب‌شده یافت نشد.")
            self._ensure(Machine, data.get("machine_id"), "پرس انتخاب‌شده یافت نشد.")

        if spec.name == "capabilities":
            product = self._ensure(
                Product, data.get("product_id"), "محصول انتخاب‌شده یافت نشد."
            )
            mold = self._ensure(Mold, data.get("mold_id"), "قالب انتخاب‌شده یافت نشد.")
            machine = self._ensure(Machine, data.get("machine_id"), "پرس انتخاب‌شده یافت نشد.")
            if data.get("compound_id"):
                self._ensure(
                    Compound, data.get("compound_id"), "کامپاند انتخاب‌شده یافت نشد."
                )
            if mold and data.get("cavities") and int(data["cavities"]) > mold.cavities:
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"تعداد حفره ({data['cavities']}) از تعداد حفره قالب {mold.code} "
                        f"({mold.cavities}) بیشتر است."
                    ),
                )
            compatibility = self.session.scalars(
                select(MoldMachineCompatibility).where(
                    MoldMachineCompatibility.mold_id == mold.id,
                    MoldMachineCompatibility.machine_id == machine.id,
                    MoldMachineCompatibility.is_active.is_(True),
                )
            ).first()
            if compatibility is None:
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"قالب {mold.code} با پرس {machine.code} سازگار نیست. "
                        "ابتدا در «روابط پرس و قالب» این سازگاری را ثبت کنید."
                    ),
                )
            if product is not None and product.item_type.value == "raw_material":
                raise HTTPException(
                    status_code=422,
                    detail="مواد اولیه نمی‌تواند محصول یک قابلیت تولید باشد.",
                )

        if spec.name == "routes":
            self._ensure(Product, data.get("product_id"), "محصول انتخاب‌شده یافت نشد.")

        if spec.name == "route-operations":
            route = self._ensure(ProductRoute, data.get("route_id"), "مسیر انتخاب‌شده یافت نشد.")
            if route is not None and route.deleted_at is not None:
                raise HTTPException(status_code=422, detail="این مسیر حذف شده است.")
            self._ensure(ProcessStage, data.get("stage_id"), "مرحله تولید انتخاب‌شده یافت نشد.")

        if spec.name == "operation-dependencies":
            operation = self._ensure(
                RouteOperation, data.get("operation_id"), "عملیات انتخاب‌شده یافت نشد."
            )
            depends_on = self._ensure(
                RouteOperation,
                data.get("depends_on_operation_id"),
                "عملیات پیش‌نیاز یافت نشد.",
            )
            if operation and depends_on and operation.route_id != depends_on.route_id:
                raise HTTPException(
                    status_code=422,
                    detail="وابستگی فقط بین عملیات‌های یک مسیر معنا دارد.",
                )

        if spec.name == "inputs":
            operation = self._ensure(
                RouteOperation, data.get("operation_id"), "عملیات انتخاب‌شده یافت نشد."
            )
            if operation is not None and data.get("input_product_id") == operation.route_id:
                raise HTTPException(status_code=422, detail="ورودی عملیات معتبر نیست.")
            if data.get("input_product_id"):
                self._ensure(
                    Product, data.get("input_product_id"), "قطعه ورودی انتخاب‌شده یافت نشد."
                )
            if data.get("input_compound_id"):
                self._ensure(
                    Compound, data.get("input_compound_id"), "کامپاند ورودی انتخاب‌شده یافت نشد."
                )

        if spec.name == "orders":
            self._ensure(Product, data.get("product_id"), "محصول انتخاب‌شده یافت نشد.")

        if spec.name == "operator-availability":
            shift = self._ensure(
                ShiftDefinition, data.get("shift_id"), "شیفت انتخاب‌شده یافت نشد."
            )
            if shift is not None and shift.operators_count > 0:
                total = int(data.get("available_count") or 0) + int(data.get("absent_count") or 0)
                if total > shift.operators_count:
                    raise HTTPException(
                        status_code=422,
                        detail=(
                            f"جمع حاضر و غایب ({total}) از تعداد اپراتور شیفت "
                            f"({shift.operators_count}) بیشتر است."
                        ),
                    )

        if spec.name == "maintenance":
            if data.get("equipment_type") == EquipmentType.MACHINE:
                self._ensure(Machine, data.get("machine_id"), "دستگاه انتخاب‌شده یافت نشد.")
            else:
                self._ensure(Mold, data.get("mold_id"), "قالب انتخاب‌شده یافت نشد.")

        if spec.name == "setup-matrix":
            if data.get("machine_id"):
                self._ensure(Machine, data.get("machine_id"), "دستگاه انتخاب‌شده یافت نشد.")
            for field_name, model, message in (
                ("from_product_id", Product, "محصول مبدأ یافت نشد."),
                ("to_product_id", Product, "محصول مقصد یافت نشد."),
                ("from_mold_id", Mold, "قالب مبدأ یافت نشد."),
                ("to_mold_id", Mold, "قالب مقصد یافت نشد."),
                ("from_compound_id", Compound, "کامپاند مبدأ یافت نشد."),
                ("to_compound_id", Compound, "کامپاند مقصد یافت نشد."),
            ):
                if data.get(field_name):
                    self._ensure(model, data.get(field_name), message)

        if spec.name == "receipts":
            if data.get("location_id"):
                self._ensure(
                    InventoryLocation,
                    data.get("location_id"),
                    "محل تخلیه انتخاب‌شده یافت نشد.",
                )

        return data

    # ------------------------------------------------------------- نوشتن
    def create(self, name: str, payload: dict[str, Any]) -> dict[str, Any]:
        spec = self.spec(name)
        if spec.read_only:
            raise HTTPException(status_code=405, detail="این موجودیت فقط خواندنی است.")

        model = spec.create.model_validate(payload)  # ValidationError از نوع 422
        data = self._validate(spec, model.model_dump())

        try:
            record = self.repo(spec).create(self._clean(spec, data))
            self._after_write(spec, record, payload)
            self.session.commit()
        except IntegrityError as error:
            self.session.rollback()
            raise _conflict(error) from None

        self.session.refresh(record)
        return self.detail(spec.name, record.id)

    def update(self, name: str, record_id: uuid.UUID, payload: dict[str, Any]) -> dict[str, Any]:
        spec = self.spec(name)
        if spec.read_only:
            raise HTTPException(status_code=405, detail="این موجودیت فقط خواندنی است.")

        record = self.get_row(name, record_id)
        columns = spec.model.__table__.columns
        current = {
            field: getattr(record, field)
            for field in spec.create.model_fields
            if field in columns
        }
        merged = {**current, **{key: value for key, value in payload.items() if key in current}}

        model = spec.create.model_validate(merged)
        data = self._validate(spec, model.model_dump())

        try:
            self.repo(spec).update(record, self._clean(spec, data))
            self._after_write(spec, record, payload)
            self.session.commit()
        except IntegrityError as error:
            self.session.rollback()
            raise _conflict(error) from None

        return self.detail(spec.name, record.id)

    def _clean(self, spec: ResourceSpec, data: dict[str, Any]) -> dict[str, Any]:
        columns = spec.model.__table__.columns
        return {key: value for key, value in data.items() if key in columns}

    def _after_write(self, spec: ResourceSpec, record: Any, payload: dict[str, Any]) -> None:
        """کارهای وابسته پس از ثبت رکورد اصلی (مثل عملیات مسیر)."""
        if spec.name == "routes" and payload.get("operations") is not None:
            self._replace_operations(record, payload["operations"])

    def _replace_operations(self, route: ProductRoute, operations: list[Any]) -> None:
        existing = list(
            self.session.scalars(select(RouteOperation).where(RouteOperation.route_id == route.id))
        )
        for operation in existing:
            self.session.delete(operation)
        self.session.flush()
        for item in operations:
            parsed = RouteOperationIn.model_validate(item) if isinstance(item, dict) else item
            self.session.add(RouteOperation(route_id=route.id, **parsed.model_dump()))
        self.session.flush()

    def delete(self, name: str, record_id: uuid.UUID) -> dict[str, Any]:
        spec = self.spec(name)
        if spec.read_only:
            raise HTTPException(status_code=405, detail="این موجودیت قابل حذف نیست.")

        record = self.get_row(name, record_id)
        try:
            if spec.name == "routes":
                for operation in list(
                    self.session.scalars(select(RouteOperation).where(RouteOperation.route_id == record.id))
                ):
                    self.session.delete(operation)
                self.session.flush()
            self.repo(spec).delete(record)
            self.session.commit()
        except IntegrityError as error:
            self.session.rollback()
            raise _conflict(error) from None

        return {"deleted": True, "id": str(record_id)}

    # ------------------------------------------------------------- مسیر تولید
    def route_operations(self, route_id: uuid.UUID) -> list[dict[str, Any]]:
        spec = RESOURCE_SPECS["route-operations"]
        rows = list(
            self.session.scalars(
                select(RouteOperation)
                .where(RouteOperation.route_id == route_id)
                .order_by(RouteOperation.sequence)
            )
        )
        return [self._serialize(spec, row) for row in rows]

    def route_graph(self, route_id: uuid.UUID) -> dict[str, Any]:
        """گراف مسیر: عملیات‌ها به‌ترتیب و وابستگی‌های صریح."""
        route = self.session.get(ProductRoute, route_id)
        if route is None:
            raise HTTPException(status_code=404, detail="مسیر تولید یافت نشد.")

        operations = list(
            self.session.scalars(
                select(RouteOperation)
                .where(RouteOperation.route_id == route_id)
                .order_by(RouteOperation.sequence)
            )
        )
        nodes = [
            {
                "id": str(operation.id),
                "sequence": operation.sequence,
                "stage_code": operation.stage.code if operation.stage else None,
                "stage_name": operation.stage.name if operation.stage else None,
                "stage_type": operation.stage.stage_type.value if operation.stage else None,
                "duration_minutes": float(operation.standard_duration_minutes or 0),
                "capacity_per_hour": float(operation.capacity_per_hour or 0),
                "yield_rate": float(operation.yield_rate or 0),
                "is_required": operation.is_required,
                "is_parallel": operation.is_parallel,
            }
            for operation in operations
        ]

        dependency_rows = list(
            self.session.scalars(
                select(OperationDependency).where(
                    OperationDependency.operation_id.in_([operation.id for operation in operations])
                )
            )
        ) if operations else []

        edges = [
            {
                "from": str(item.depends_on_operation_id),
                "to": str(item.operation_id),
                "type": item.dependency_type.value,
                "lag_minutes": item.min_lag_minutes,
                "transfer_minutes": item.transfer_minutes,
                "explicit": True,
            }
            for item in dependency_rows
        ]

        if not edges:
            ordered = sorted(operations, key=lambda item: item.sequence)
            edges = [
                {
                    "from": str(previous.id),
                    "to": str(current.id),
                    "type": "finish_to_start",
                    "lag_minutes": 0,
                    "transfer_minutes": 0,
                    "explicit": False,
                }
                for previous, current in zip(ordered, ordered[1:])
            ]

        return {
            "route_id": str(route.id),
            "route_code": route.code,
            "product_label": display_label(route.product) if route.product else None,
            "nodes": nodes,
            "edges": edges,
        }

    # ------------------------------------------------------------- متادیتا
    def meta(self) -> list[dict[str, Any]]:
        return [spec_meta(spec) for spec in RESOURCE_SPECS.values()]

    def summary(self) -> list[dict[str, Any]]:
        """تعداد رکوردهای هر موجودیت برای صفحه فهرست اطلاعات پایه."""
        from sqlalchemy import func

        result: list[dict[str, Any]] = []
        for spec in RESOURCE_SPECS.values():
            query = select(func.count()).select_from(spec.model)
            if "deleted_at" in spec.model.__table__.columns:
                query = query.where(spec.model.__table__.columns["deleted_at"].is_(None))
            count = self.session.scalar(query) or 0
            result.append(
                {
                    "name": spec.name,
                    "label": spec.label,
                    "description": spec.description,
                    "count": int(count),
                    "read_only": spec.read_only,
                }
            )
        return result


