"""قراردادهای ورودی/خروجی اطلاعات پایه.

تاریخ‌ها میلادی ISO هستند و تبدیل شمسی در رابط کاربری انجام می‌شود.
همه مدل‌های ورودی `extra="forbid"` دارند تا فیلد ناشناس بی‌صدا پذیرفته نشود.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import (
    DependencyType,
    InputRelationType,
    ItemType,
    LineType,
    LocationType,
    MachineStatus,
    MoldStatus,
    OrderStatus,
    Priority,
    TransactionType,
)


class InModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class OutModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------------------- محصولات و مواد
class ProductCreate(InModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    family: str | None = Field(default=None, max_length=64)
    item_type: ItemType = ItemType.PRODUCT
    uom: str = Field(default="عدد", max_length=32)
    notes: str | None = None


class CompoundCreate(InModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    uom: str = Field(default="kg", max_length=32)
    on_hand_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    min_stock_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    lead_time_days: int | None = Field(default=None, ge=0, le=3650)
    default_scrap_rate: Decimal = Field(default=Decimal("0"), ge=0, lt=1)
    notes: str | None = None


# --------------------------------------------------------------- خط و دستگاه
class LineCreate(InModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    line_type: LineType
    sequence: int = Field(default=0, ge=0, le=999)
    capacity_per_hour: Decimal | None = Field(default=None, ge=0)
    capacity_unit: str | None = Field(default=None, max_length=32)
    operators_required: int = Field(default=1, ge=0, le=500)
    is_active: bool = True
    notes: str | None = None


class MachineCreate(InModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    line_id: UUID | None = None
    machine_type: LineType
    capacity_per_hour: Decimal | None = Field(default=None, ge=0)
    capacity_unit: str | None = Field(default=None, max_length=32)
    status: MachineStatus = MachineStatus.READY
    operators_required: int = Field(default=1, ge=0, le=500)
    performance_factor: Decimal = Field(default=Decimal("1"), gt=0, le=2)
    scrap_rate: Decimal = Field(default=Decimal("0"), ge=0, lt=1)
    max_parallel_operations: int = Field(default=1, ge=1, le=50)
    is_active: bool = True
    notes: str | None = None


class MoldCreate(InModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    cavities: int = Field(gt=0, le=512)
    status: MoldStatus = MoldStatus.READY
    physical_sets: int = Field(default=1, ge=1, le=100)
    last_repair_at: datetime | None = None
    next_service_at: date | None = None
    cycles_used: int = Field(default=0, ge=0)
    max_cycles: int | None = Field(default=None, ge=0)
    notes: str | None = None


class CompatibilityCreate(InModel):
    mold_id: UUID
    machine_id: UUID
    is_active: bool = True
    notes: str | None = None


class CapabilityCreate(InModel):
    product_id: UUID
    mold_id: UUID
    machine_id: UUID
    compound_id: UUID | None = None
    rubber_code: str | None = Field(default=None, max_length=64)
    cavities: int = Field(gt=0, le=512)
    cycle_time_seconds: Decimal = Field(gt=0, le=100_000)
    compound_consumption: Decimal = Field(default=Decimal("0"), ge=0)
    compound_consumption_base: Literal["per_part", "per_cycle", "per_batch"] = "per_part"
    compound_consumption_unit: str | None = Field(default="kg", max_length=32)
    yield_rate: Decimal = Field(default=Decimal("0.98"), gt=0, le=1)
    scrap_rate: Decimal = Field(default=Decimal("0"), ge=0, lt=1)
    is_active: bool = True
    data_status: Literal["unverified", "verified"] = "unverified"

    @model_validator(mode="after")
    def _consumption_needs_compound(self) -> "CapabilityCreate":
        if self.compound_consumption > 0 and self.compound_id is None:
            raise ValueError("وقتی مصرف کامپاند بیشتر از صفر است، انتخاب کامپاند الزامی است.")
        return self


# --------------------------------------------------------------- سفارشات
class OrderCreate(InModel):
    order_code: str = Field(min_length=1, max_length=64)
    product_id: UUID
    quantity: Decimal = Field(gt=0)
    order_month: date
    order_date: date
    due_date: date | None = None
    priority: Priority = Priority.NORMAL
    status: OrderStatus = OrderStatus.ACTIVE
    customer: str | None = Field(default=None, max_length=255)
    notes: str | None = None

    @model_validator(mode="after")
    def _due_after_order(self) -> "OrderCreate":
        if self.due_date and self.due_date < self.order_date:
            raise ValueError("مهلت تحویل نمی‌تواند پیش از تاریخ سفارش باشد.")
        return self


# --------------------------------------------------------------- مسیر تولید
class StageCreate(InModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    stage_type: LineType
    sequence: int = Field(default=0, ge=0, le=999)
    default_line_id: UUID | None = None
    notes: str | None = None


class RouteOperationIn(InModel):
    stage_id: UUID
    sequence: int = Field(ge=1, le=999)
    standard_duration_minutes: Decimal | None = Field(default=None, ge=0)
    capacity_per_hour: Decimal | None = Field(default=None, ge=0)
    capacity_unit: str | None = Field(default=None, max_length=32)
    yield_rate: Decimal = Field(default=Decimal("0.98"), gt=0, le=1)
    is_required: bool = True
    is_optional: bool = False
    is_removable: bool = False
    is_parallel: bool = False
    alternative_group: str | None = Field(default=None, max_length=64)
    notes: str | None = None


class RouteCreate(InModel):
    product_id: UUID
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    is_active: bool = True
    notes: str | None = None
    operations: list[RouteOperationIn] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_sequence(self) -> "RouteCreate":
        sequences = [operation.sequence for operation in self.operations]
        if len(sequences) != len(set(sequences)):
            raise ValueError("شماره ترتیب عملیات مسیر باید یکتا باشد.")
        return self


class RouteOperationCreate(RouteOperationIn):
    route_id: UUID


class DependencyCreate(InModel):
    operation_id: UUID
    depends_on_operation_id: UUID
    dependency_type: DependencyType = DependencyType.FINISH_TO_START
    min_lag_minutes: int = Field(default=0, ge=0)
    transfer_minutes: int = Field(default=0, ge=0)
    notes: str | None = None

    @model_validator(mode="after")
    def _no_self_dependency(self) -> "DependencyCreate":
        if self.operation_id == self.depends_on_operation_id:
            raise ValueError("یک عملیات نمی‌تواند به خودش وابسته باشد.")
        return self


class OperationInputCreate(InModel):
    operation_id: UUID
    input_product_id: UUID | None = None
    input_compound_id: UUID | None = None
    quantity_per_unit: Decimal = Field(gt=0, le=100_000)
    uom: str | None = Field(default=None, max_length=32)
    relation_type: InputRelationType = InputRelationType.REQUIRED
    alternative_group: str | None = Field(default=None, max_length=64)
    notes: str | None = None

    @model_validator(mode="after")
    def _needs_reference(self) -> "OperationInputCreate":
        if self.input_product_id is None and self.input_compound_id is None:
            raise ValueError("هر ورودی عملیات باید به یک قطعه یا یک کامپاند متصل باشد.")
        if self.input_product_id is not None and self.input_compound_id is not None:
            raise ValueError("هر ورودی فقط می‌تواند قطعه یا کامپاند باشد، نه هر دو.")
        return self


# --------------------------------------------------------------- موجودی
class LocationCreate(InModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    sequence: int = Field(default=0, ge=0, le=999)
    location_type: LocationType
    line_id: UUID | None = None
    capacity_quantity: Decimal | None = Field(default=None, ge=0)
    uom: str | None = Field(default=None, max_length=32)
    is_quality_hold: bool = False
    notes: str | None = None


class ReceiptCreate(InModel):
    item_type: ItemType
    product_id: UUID | None = None
    compound_id: UUID | None = None
    quantity: Decimal = Field(gt=0)
    expected_at: datetime
    location_id: UUID | None = None
    supplier: str | None = Field(default=None, max_length=255)
    notes: str | None = None

    @model_validator(mode="after")
    def _needs_item(self) -> "ReceiptCreate":
        if self.product_id is None and self.compound_id is None:
            raise ValueError("برای دریافت مواد باید قطعه یا کامپاند انتخاب شود.")
        return self


class TransactionCreate(InModel):
    transaction_type: TransactionType
    item_type: ItemType
    product_id: UUID | None = None
    compound_id: UUID | None = None
    quantity: Decimal = Field(gt=0)
    from_location_id: UUID | None = None
    to_location_id: UUID | None = None
    occurred_at: datetime | None = None
    reference: str | None = Field(default=None, max_length=128)
    notes: str | None = None

    @model_validator(mode="after")
    def _validate(self) -> "TransactionCreate":
        if (self.product_id is None) == (self.compound_id is None):
            raise ValueError("دقیقاً یکی از قطعه یا کامپاند باید انتخاب شود.")

        needs_source = {
            TransactionType.ISSUE,
            TransactionType.CONSUMPTION,
            TransactionType.SCRAP,
            TransactionType.SHIPMENT,
            TransactionType.TRANSFER,
        }
        needs_target = {
            TransactionType.RECEIPT,
            TransactionType.PRODUCTION,
            TransactionType.TRANSFER,
            TransactionType.RETURN_TO_PRODUCTION,
        }

        if self.transaction_type in needs_source and self.from_location_id is None:
            raise ValueError("این نوع تراکنش نیازمند محل مبدا است.")
        if self.transaction_type in needs_target and self.to_location_id is None:
            raise ValueError("این نوع تراکنش نیازمند محل مقصد است.")
        if self.transaction_type == TransactionType.TRANSFER and (
            self.from_location_id == self.to_location_id
        ):
            raise ValueError("محل مبدا و مقصد انتقال باید متفاوت باشند.")
        if self.transaction_type == TransactionType.ADJUSTMENT and not (
            self.from_location_id or self.to_location_id
        ):
            raise ValueError("برای اصلاح موجودی، محل کاهش یا افزایش باید مشخص شود.")
        return self


def as_dict(model: BaseModel) -> dict[str, Any]:
    """تبدیل مدل ورودی به دیکشنری قابل استفاده برای ORM."""
    return model.model_dump(exclude_unset=True)
