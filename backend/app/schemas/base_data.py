"""قراردادهای ورودی/خروجی اطلاعات پایه.

تاریخ‌ها میلادی ISO هستند و تبدیل شمسی در رابط کاربری انجام می‌شود.
همه مدل‌های ورودی `extra="forbid"` دارند تا فیلد ناشناس بی‌صدا پذیرفته نشود.
"""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import (
    DependencyType,
    EquipmentType,
    InputRelationType,
    ItemType,
    LineType,
    LocationType,
    MachineStatus,
    MaintenanceKind,
    MaintenanceStatus,
    MoldStatus,
    OrderStatus,
    Priority,
    SetupType,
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


# --------------------------------------------------------------- شیفت و نیروی انسانی
class ShiftCreate(InModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    line_id: UUID | None = None
    start_time: time
    end_time: time
    break_minutes: int = Field(default=0, ge=0, le=720)
    working_days: str = Field(default="0,1,2,3,4,5,6", max_length=32)
    operators_count: int = Field(default=0, ge=0, le=5000)
    group_name: str | None = Field(default=None, max_length=64)
    is_active: bool = True
    notes: str | None = None

    @model_validator(mode="after")
    def _normalise_working_days(self) -> "ShiftCreate":
        raw = [part.strip() for part in self.working_days.split(",") if part.strip()]
        days: list[int] = []
        for part in raw:
            if not part.isdigit() or not 0 <= int(part) <= 6:
                raise ValueError("روزهای کاری باید اعداد ۰ تا ۶ و با کاما جدا شوند.")
            days.append(int(part))
        if not days:
            raise ValueError("حداقل یک روز کاری برای شیفت باید انتخاب شود.")
        self.working_days = ",".join(str(day) for day in sorted(set(days)))
        return self

    @model_validator(mode="after")
    def _shift_length(self) -> "ShiftCreate":
        start = self.start_time.hour * 60 + self.start_time.minute
        end = self.end_time.hour * 60 + self.end_time.minute
        length = (end - start) % 1440 or 1440
        if length <= self.break_minutes:
            raise ValueError("زمان استراحت از طول شیفت بیشتر است.")
        return self


class AvailabilityCreate(InModel):
    work_date: date
    shift_id: UUID
    available_count: int = Field(default=0, ge=0, le=5000)
    absent_count: int = Field(default=0, ge=0, le=5000)
    note: str | None = None


# --------------------------------------------------------------- تعمیرات
class MaintenanceCreate(InModel):
    equipment_type: EquipmentType
    machine_id: UUID | None = None
    mold_id: UUID | None = None
    kind: MaintenanceKind = MaintenanceKind.UNPLANNED
    status: MaintenanceStatus = MaintenanceStatus.OPEN
    starts_at: datetime
    ends_at: datetime | None = None
    estimated_end_at: datetime | None = None
    reason: str | None = Field(default=None, max_length=255)
    notes: str | None = None

    @model_validator(mode="after")
    def _equipment_matches(self) -> "MaintenanceCreate":
        if self.equipment_type == EquipmentType.MACHINE:
            if self.machine_id is None:
                raise ValueError("برای توقفات دستگاه، انتخاب دستگاه الزامی است.")
            if self.mold_id is not None:
                raise ValueError("وقتی نوع تجهیز «دستگاه» است، قالب نباید انتخاب شود.")
        else:
            if self.mold_id is None:
                raise ValueError("برای توقفات قالب، انتخاب قالب الزامی است.")
            if self.machine_id is not None:
                raise ValueError("وقتی نوع تجهیز «قالب» است، دستگاه نباید انتخاب شود.")
        if self.ends_at is not None and self.ends_at <= self.starts_at:
            raise ValueError("زمان پایان تعمیر باید پس از زمان شروع باشد.")
        if self.estimated_end_at is not None and self.estimated_end_at <= self.starts_at:
            raise ValueError("زمان پایان برآوردی باید پس از زمان شروع باشد.")
        return self


# --------------------------------------------------------------- ماتریس تعویض
class SetupMatrixCreate(InModel):
    machine_id: UUID | None = None
    from_product_id: UUID | None = None
    to_product_id: UUID | None = None
    from_mold_id: UUID | None = None
    to_mold_id: UUID | None = None
    from_compound_id: UUID | None = None
    to_compound_id: UUID | None = None
    setup_type: SetupType = SetupType.PRODUCT_CHANGE
    setup_minutes: Decimal = Field(default=Decimal("0"), ge=0, le=10_000)
    is_default: bool = False
    notes: str | None = None

    @model_validator(mode="after")
    def _change_has_target(self) -> "SetupMatrixCreate":
        if self.setup_type == SetupType.NONE and self.setup_minutes != 0:
            raise ValueError("برای تعویض نوع «بدون تعویض»، زمان باید صفر باشد.")
        has_pairs = any(
            pair is not None
            for pair in (
                self.from_product_id,
                self.to_product_id,
                self.from_mold_id,
                self.to_mold_id,
                self.from_compound_id,
                self.to_compound_id,
            )
        )
        if not has_pairs and not self.is_default:
            raise ValueError(
                "هر قاعده تعویض باید حداقل یک جفت مبدأ/مقصد داشته باشد یا «پیش‌فرض» باشد."
            )
        return self


def as_dict(model: BaseModel) -> dict[str, Any]:
    """تبدیل مدل ورودی به دیکشنری قابل استفاده برای ORM."""
    return model.model_dump(exclude_unset=True)
