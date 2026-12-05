"""فهرست موجودیت‌های اطلاعات پایه.

هر موجودیت یک ``ResourceSpec`` دارد که هم API و هم رابط کاربری از آن ساخته می‌شود:
برچسب فارسی، نوع فیلد، گزینه‌های Enum، رابطه‌ها و قابلیت ویرایش.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from pydantic import BaseModel

from app.models.catalog import (
    Compound,
    Machine,
    Mold,
    MoldMachineCompatibility,
    Product,
    ProductionCapability,
    ProductionLine,
)
from app.models.inventory import (
    ImportBatch,
    InventoryBalance,
    InventoryLocation,
    InventoryTransaction,
    MaterialReceipt,
)
from app.models.maintenance import MaintenanceEvent, SetupMatrix
from app.models.orders import ProductionOrder
from app.models.workforce import OperatorAvailability, ShiftDefinition
from app.models.routing import (
    OperationDependency,
    OperationInput,
    ProcessStage,
    ProductRoute,
    RouteOperation,
)
from app.schemas import base_data as schemas


# --------------------------------------------------------------- برچسب Enum ها
ITEM_TYPE_OPTIONS = (
    ("product", "محصول نهایی"),
    ("semi_finished", "نیمه‌ساخته"),
    ("metal_part", "قطعه فلزی"),
    ("raw_material", "مواد اولیه"),
    ("compound", "کامپاند"),
)

LINE_TYPE_OPTIONS = (
    ("metal", "فلز"),
    ("preparation", "آماده‌سازی"),
    ("glue", "چسب"),
    ("polymer", "پلیمر"),
    ("finishing", "تکمیل و بسته‌بندی"),
    ("cnc", "سی‌ان‌سی"),
    ("machining", "ماشین‌کاری"),
    ("press", "پرس"),
    ("other", "سایر"),
)

MACHINE_STATUS_OPTIONS = (
    ("ready", "آماده به کار"),
    ("running", "در حال تولید"),
    ("reserved", "رزرو شده"),
    ("broken", "خراب"),
    ("repairing", "در تعمیر"),
    ("scheduled_service", "سرویس دوره‌ای"),
    ("out_of_service", "خارج از سرویس"),
    ("inactive", "غیرفعال"),
)

MOLD_STATUS_OPTIONS = (
    ("ready", "آماده"),
    ("installed", "نصب‌شده روی پرس"),
    ("broken", "خراب"),
    ("repairing", "در تعمیر"),
    ("inactive", "غیرفعال"),
)

ORDER_STATUS_OPTIONS = (
    ("active", "فعال"),
    ("completed", "تکمیل‌شده"),
    ("cancelled", "لغوشده"),
)

PRIORITY_OPTIONS = (
    ("normal", "عادی"),
    ("important", "مهم"),
    ("urgent", "فوری"),
)

LOCATION_TYPE_OPTIONS = (
    ("raw_warehouse", "انبار مواد اولیه"),
    ("line", "انبار کنار خط"),
    ("wip_warehouse", "انبار میانی (WIP)"),
    ("product_warehouse", "انبار محصول"),
    ("shipping", "محل ارسال"),
    ("quarantine", "قرنطینه کیفیت"),
    ("other", "سایر"),
)

TRANSACTION_TYPE_OPTIONS = (
    ("receipt", "رسید دریافت"),
    ("issue", "حواله مصرف"),
    ("transfer", "انتقال بین محل‌ها"),
    ("consumption", "مصرف در تولید"),
    ("production", "ورود از تولید"),
    ("scrap", "ضایعات"),
    ("adjustment", "اصلاح موجودی"),
    ("return_to_production", "برگشت از قرنطینه"),
    ("quality_hold", "قرنطینه کیفیت"),
    ("shipment", "ارسال به مشتری"),
)

INPUT_RELATION_OPTIONS = (
    ("required", "الزامی"),
    ("alternative", "جایگزین"),
)

DEPENDENCY_TYPE_OPTIONS = (
    ("finish_to_start", "پایان به شروع"),
    ("material", "وابستگی مواد"),
    ("operation", "وابستگی عملیات"),
)

DATA_STATUS_OPTIONS = (
    ("unverified", "تأییدنشده"),
    ("verified", "تأییدشده"),
)

CONSUMPTION_BASE_OPTIONS = (
    ("per_part", "به ازای هر قطعه"),
    ("per_cycle", "به ازای هر سیکل"),
    ("per_batch", "به ازای هر بچ"),
)

EQUIPMENT_TYPE_OPTIONS = (
    ("machine", "دستگاه/پرس"),
    ("mold", "قالب"),
)

MAINTENANCE_KIND_OPTIONS = (
    ("planned", "برنامه‌ریزی‌شده"),
    ("unplanned", "خرابی پیش‌بینی‌نشده"),
    ("shortage", "کمبود قطعه/ابزار"),
)

MAINTENANCE_STATUS_OPTIONS = (
    ("open", "باز"),
    ("in_progress", "در حال تعمیر"),
    ("done", "پایان‌یافته"),
    ("cancelled", "لغوشده"),
)

SETUP_TYPE_OPTIONS = (
    ("none", "بدون تعویض"),
    ("product_change", "تعویض محصول"),
    ("mold_change", "تعویض قالب"),
    ("compound_change", "تعویض کامپاند"),
    ("tool_change", "تعویض ابزار"),
    ("full", "تعویض کامل"),
)


# --------------------------------------------------------------- ساختار
@dataclass(frozen=True)
class FieldMeta:
    name: str
    label: str
    type: str = "text"  # text | textarea | number | decimal | boolean | select | date | datetime | fk
    required: bool = False
    options: tuple[tuple[str, str], ...] = ()
    resource: str | None = None  # برای فیلدهای fk
    in_list: bool = True
    in_form: bool = True
    read_only: bool = False
    help_text: str | None = None
    placeholder: str | None = None


@dataclass(frozen=True)
class ResourceSpec:
    name: str
    label: str
    singular: str
    model: type
    create: type[BaseModel]
    fields: tuple[FieldMeta, ...]
    description: str = ""
    search_fields: tuple[str, ...] = ()
    filters: tuple[str, ...] = ()
    relations: Mapping[str, str] = field(default_factory=dict)
    read_only: bool = False
    soft_delete: bool = True
    order_field: str = "created_at"

    @property
    def create_fields(self) -> dict[str, Any]:
        return dict(self.create.model_fields)

    def field(self, name: str) -> FieldMeta | None:
        for item in self.fields:
            if item.name == name:
                return item
        return None


def _text(name: str, label: str, **kwargs: Any) -> FieldMeta:
    return FieldMeta(name=name, label=label, **kwargs)


def _num(name: str, label: str, **kwargs: Any) -> FieldMeta:
    return FieldMeta(name=name, label=label, type="number", **kwargs)


def _dec(name: str, label: str, **kwargs: Any) -> FieldMeta:
    return FieldMeta(name=name, label=label, type="decimal", **kwargs)


def _bool(name: str, label: str, **kwargs: Any) -> FieldMeta:
    return FieldMeta(name=name, label=label, type="boolean", **kwargs)


def _select(name: str, label: str, options: tuple[tuple[str, str], ...], **kwargs: Any) -> FieldMeta:
    return FieldMeta(name=name, label=label, type="select", options=options, **kwargs)


def _fk(name: str, label: str, resource: str, **kwargs: Any) -> FieldMeta:
    return FieldMeta(name=name, label=label, type="fk", resource=resource, **kwargs)


def _date(name: str, label: str, **kwargs: Any) -> FieldMeta:
    return FieldMeta(name=name, label=label, type="date", **kwargs)


def _datetime(name: str, label: str, **kwargs: Any) -> FieldMeta:
    return FieldMeta(name=name, label=label, type="datetime", **kwargs)


def _time(name: str, label: str, **kwargs: Any) -> FieldMeta:
    return FieldMeta(name=name, label=label, type="time", **kwargs)


# --------------------------------------------------------------- موجودیت‌ها
PRODUCTS = ResourceSpec(
    name="products",
    label="محصولات",
    singular="محصول",
    model=Product,
    create=schemas.ProductCreate,
    description="محصول نهایی، نیمه‌ساخته، قطعه فلزی و مواد اولیه‌ای که در مسیر تولید استفاده می‌شود.",
    search_fields=("code", "name", "family"),
    filters=("item_type",),
    fields=(
        _text("code", "کد", required=True, placeholder="FG-1101"),
        _text("name", "نام", required=True),
        _text("family", "خانواده محصول", help_text="مبنای کاهش تعویض و ماتریس تعویض است."),
        _select("item_type", "نوع قلم", ITEM_TYPE_OPTIONS, required=True),
        _text("uom", "واحد سنجش"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

COMPOUNDS = ResourceSpec(
    name="compounds",
    label="کامپاند و مواد اولیه",
    singular="کامپاند",
    model=Compound,
    create=schemas.CompoundCreate,
    description="کامپاندهای لاستیکی و موجودی/نقطه سفارش هرکدام.",
    search_fields=("code", "name"),
    fields=(
        _text("code", "کد", required=True, placeholder="CMP-01"),
        _text("name", "نام", required=True),
        _text("uom", "واحد"),
        _dec("on_hand_quantity", "موجودی فعلی"),
        _dec("min_stock_quantity", "حداقل موجودی"),
        _num("lead_time_days", "زمان تأمین (روز)"),
        _dec("default_scrap_rate", "نرخ ضایعات پیش‌فرض", help_text="عدد اعشاری؛ مثلاً ۰٫۰۱۵ یعنی ۱٫۵٪"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

LINES = ResourceSpec(
    name="lines",
    label="خطوط تولید",
    singular="خط تولید",
    model=ProductionLine,
    create=schemas.LineCreate,
    description="ترتیب خطوط در جریان تولید از داده خوانده می‌شود و در کد ثابت نیست.",
    search_fields=("code", "name"),
    filters=("line_type", "is_active"),
    fields=(
        _text("code", "کد", required=True, placeholder="POLYMER"),
        _text("name", "نام", required=True),
        _select("line_type", "نوع خط", LINE_TYPE_OPTIONS, required=True),
        _num("sequence", "ترتیب در جریان"),
        _dec("capacity_per_hour", "ظرفیت ساعتی"),
        _text("capacity_unit", "واحد ظرفیت"),
        _num("operators_required", "اپراتور مورد نیاز"),
        _bool("is_active", "فعال"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

MACHINES = ResourceSpec(
    name="machines",
    label="پرس‌ها و ماشین‌آلات",
    singular="دستگاه",
    model=Machine,
    create=schemas.MachineCreate,
    description="پرس‌ها و ایستگاه‌های تولیدی با ضریب عملکرد و نرخ ضایعات واقعی هر دستگاه.",
    search_fields=("code", "name"),
    filters=("line_id", "machine_type", "status", "is_active"),
    relations={"line_id": "line"},
    fields=(
        _text("code", "کد", required=True, placeholder="P01"),
        _text("name", "نام", required=True),
        _fk("line_id", "خط تولید", "lines"),
        _select("machine_type", "نوع دستگاه", LINE_TYPE_OPTIONS, required=True),
        _dec("capacity_per_hour", "ظرفیت ساعتی"),
        _text("capacity_unit", "واحد ظرفیت"),
        _select("status", "وضعیت", MACHINE_STATUS_OPTIONS),
        _num("operators_required", "اپراتور مورد نیاز"),
        _dec("performance_factor", "ضریب عملکرد", help_text="عدد بین ۰ و ۲؛ مثلاً ۰٫۹۵"),
        _dec("scrap_rate", "نرخ ضایعات"),
        _num("max_parallel_operations", "حداکثر عملیات هم‌زمان"),
        _bool("is_active", "فعال"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

MOLDS = ResourceSpec(
    name="molds",
    label="قالب‌ها",
    singular="قالب",
    model=Mold,
    create=schemas.MoldCreate,
    description="قالب‌های پرس با تعداد حفره، تعداد مجموعه فیزیکی و سابقه سرویس.",
    search_fields=("code", "name"),
    filters=("status",),
    fields=(
        _text("code", "کد", required=True, placeholder="MT-101"),
        _text("name", "نام", required=True),
        _num("cavities", "تعداد حفره", required=True),
        _select("status", "وضعیت", MOLD_STATUS_OPTIONS),
        _num("physical_sets", "تعداد مجموعه فیزیکی"),
        _datetime("last_repair_at", "آخرین تعمیر"),
        _date("next_service_at", "سرویس بعدی"),
        _num("cycles_used", "سیکل مصرف‌شده"),
        _num("max_cycles", "حداکثر سیکل مجاز"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

COMPATIBILITIES = ResourceSpec(
    name="compatibilities",
    label="روابط پرس و قالب",
    singular="سازگاری قالب و پرس",
    model=MoldMachineCompatibility,
    create=schemas.CompatibilityCreate,
    description="هر قالب با کدام پرس‌ها سازگار است؛ پیش‌نیاز تعریف قابلیت تولید.",
    search_fields=(),
    filters=("mold_id", "machine_id", "is_active"),
    relations={"mold_id": "mold", "machine_id": "machine"},
    fields=(
        _fk("mold_id", "قالب", "molds", required=True),
        _fk("machine_id", "پرس", "machines", required=True),
        _bool("is_active", "فعال"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

CAPABILITIES = ResourceSpec(
    name="capabilities",
    label="قابلیت‌های تولید",
    singular="قابلیت تولید",
    model=ProductionCapability,
    create=schemas.CapabilityCreate,
    description="ترکیب معتبر محصول، قالب، پرس، کد رابر و کامپاند با زمان سیکل و مصرف.",
    search_fields=("rubber_code",),
    filters=("product_id", "mold_id", "machine_id", "data_status", "is_active"),
    relations={
        "product_id": "product",
        "mold_id": "mold",
        "machine_id": "machine",
        "compound_id": "compound",
    },
    fields=(
        _fk("product_id", "محصول", "products", required=True),
        _fk("mold_id", "قالب", "molds", required=True),
        _fk("machine_id", "پرس", "machines", required=True),
        _fk("compound_id", "کامپاند", "compounds"),
        _text("rubber_code", "کد رابر"),
        _num("cavities", "تعداد حفره", required=True),
        _dec("cycle_time_seconds", "زمان سیکل (ثانیه)", required=True),
        _dec("compound_consumption", "مصرف کامپاند"),
        _select("compound_consumption_base", "مبنای مصرف", CONSUMPTION_BASE_OPTIONS),
        _text("compound_consumption_unit", "واحد مصرف"),
        _dec("yield_rate", "راندمان (۰ تا ۱)"),
        _dec("scrap_rate", "نرخ ضایعات"),
        _bool("is_active", "فعال"),
        _select("data_status", "وضعیت داده", DATA_STATUS_OPTIONS),
        _num("source_row_number", "شماره ردیف فایل", in_form=False),
    ),
)

ORDERS = ResourceSpec(
    name="orders",
    label="سفارشات تولید",
    singular="سفارش",
    model=ProductionOrder,
    create=schemas.OrderCreate,
    description="سفارشات مشتریان؛ مبنای برنامه‌ریزی تولید.",
    search_fields=("order_code", "customer"),
    filters=("product_id", "status", "priority"),
    relations={"product_id": "product"},
    order_field="order_date",
    fields=(
        _text("order_code", "کد سفارش", required=True, placeholder="ORD-2501"),
        _fk("product_id", "محصول", "products", required=True),
        _dec("quantity", "مقدار", required=True),
        _date("order_month", "ماه سفارش", required=True),
        _date("order_date", "تاریخ سفارش", required=True),
        _date("due_date", "مهلت تحویل"),
        _select("priority", "اولویت", PRIORITY_OPTIONS),
        _select("status", "وضعیت", ORDER_STATUS_OPTIONS),
        _text("customer", "مشتری"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

STAGES = ResourceSpec(
    name="stages",
    label="مراحل تولید",
    singular="مرحله تولید",
    model=ProcessStage,
    create=schemas.StageCreate,
    description="مراحل جریان تولید (فلز، آماده‌سازی، چسب، پلیمر، تکمیل، CNC و ...) با ترتیب قابل تغییر.",
    search_fields=("code", "name"),
    filters=("stage_type",),
    fields=(
        _text("code", "کد", required=True, placeholder="ST-POLYMER"),
        _text("name", "نام", required=True),
        _select("stage_type", "نوع مرحله", LINE_TYPE_OPTIONS, required=True),
        _num("sequence", "ترتیب"),
        _fk("default_line_id", "خط پیش‌فرض", "lines"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

ROUTES = ResourceSpec(
    name="routes",
    label="مسیر تولید محصولات",
    singular="مسیر تولید",
    model=ProductRoute,
    create=schemas.RouteCreate,
    description="مسیر تولید هر محصول به‌صورت گراف؛ عملیات و وابستگی‌ها قابل تعریف است.",
    search_fields=("code", "name"),
    filters=("product_id", "is_active"),
    relations={"product_id": "product"},
    fields=(
        _text("code", "کد مسیر", required=True, placeholder="RT-1101"),
        _text("name", "نام مسیر", required=True),
        _fk("product_id", "محصول", "products", required=True),
        _num("version", "نسخه", in_list=False, read_only=True, in_form=False),
        _bool("is_active", "فعال"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

OPERATIONS = ResourceSpec(
    name="route-operations",
    label="عملیات مسیر",
    singular="عملیات",
    model=RouteOperation,
    create=schemas.RouteOperationCreate,
    description="عملیات هر مسیر با ترتیب، مدت استاندارد، ظرفیت و راندمان.",
    search_fields=(),
    filters=("route_id", "stage_id"),
    relations={"route_id": "route", "stage_id": "stage"},
    order_field="sequence",
    fields=(
        _fk("route_id", "مسیر", "routes", required=True),
        _fk("stage_id", "مرحله", "stages", required=True),
        _num("sequence", "ترتیب", required=True),
        _dec("standard_duration_minutes", "مدت استاندارد (دقیقه)"),
        _dec("capacity_per_hour", "ظرفیت ساعتی"),
        _text("capacity_unit", "واحد ظرفیت"),
        _dec("yield_rate", "راندمان (۰ تا ۱)"),
        _bool("is_required", "الزامی"),
        _bool("is_optional", "اختیاری"),
        _bool("is_removable", "قابل حذف"),
        _bool("is_parallel", "موازی"),
        _text("alternative_group", "گروه جایگزین"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

DEPENDENCIES = ResourceSpec(
    name="operation-dependencies",
    label="وابستگی عملیات",
    singular="وابستگی",
    model=OperationDependency,
    create=schemas.DependencyCreate,
    description="هر عملیات پس از تکمیل پیش‌نیازها قابل شروع است.",
    search_fields=(),
    filters=("operation_id", "depends_on_operation_id"),
    relations={"operation_id": "operation", "depends_on_operation_id": "depends_on_operation"},
    fields=(
        _fk("operation_id", "عملیات", "route-operations", required=True),
        _fk("depends_on_operation_id", "پیش‌نیاز", "route-operations", required=True),
        _select("dependency_type", "نوع وابستگی", DEPENDENCY_TYPE_OPTIONS),
        _num("min_lag_minutes", "حداقل تأخیر (دقیقه)"),
        _num("transfer_minutes", "زمان انتقال (دقیقه)"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

INPUTS = ResourceSpec(
    name="inputs",
    label="روابط قطعات ورودی",
    singular="ورودی عملیات",
    model=OperationInput,
    create=schemas.OperationInputCreate,
    description="قطعه یا کامپاندی که هر عملیات مصرف می‌کند؛ شامل ورودی الزامی و جایگزین.",
    search_fields=(),
    filters=("operation_id", "input_product_id", "input_compound_id", "relation_type"),
    relations={
        "operation_id": "operation",
        "input_product_id": "input_product",
        "input_compound_id": "input_compound",
    },
    fields=(
        _fk("operation_id", "عملیات", "route-operations", required=True),
        _fk("input_product_id", "قطعه ورودی", "products"),
        _fk("input_compound_id", "کامپاند ورودی", "compounds"),
        _dec("quantity_per_unit", "مقدار به ازای واحد", required=True),
        _text("uom", "واحد"),
        _select("relation_type", "نوع رابطه", INPUT_RELATION_OPTIONS),
        _text("alternative_group", "گروه جایگزین"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

LOCATIONS = ResourceSpec(
    name="locations",
    label="محل‌های نگهداری",
    singular="محل نگهداری",
    model=InventoryLocation,
    create=schemas.LocationCreate,
    description="انبار مواد اولیه، انبار کنار خط و ظرفیت انبارهای میانی (WIP).",
    search_fields=("code", "name"),
    filters=("location_type", "line_id", "is_quality_hold"),
    relations={"line_id": "line"},
    order_field="sequence",
    fields=(
        _text("code", "کد", required=True, placeholder="WIP-METAL"),
        _text("name", "نام", required=True),
        _select("location_type", "نوع محل", LOCATION_TYPE_OPTIONS, required=True),
        _num("sequence", "ترتیب"),
        _fk("line_id", "خط مرتبط", "lines"),
        _dec("capacity_quantity", "ظرفیت"),
        _text("uom", "واحد"),
        _bool("is_quality_hold", "قرنطینه کیفیت"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

BALANCES = ResourceSpec(
    name="balances",
    label="موجودی لحظه‌ای",
    singular="مانده موجودی",
    model=InventoryBalance,
    create=schemas.LocationCreate,  # استفاده نمی‌شود؛ این موجودیت فقط خواندنی است
    description="موجودی هر قلم در هر محل. برای تغییر موجودی از تراکنش استفاده کنید.",
    search_fields=(),
    filters=("location_id", "item_type", "product_id", "compound_id"),
    relations={"location_id": "location", "product_id": "product", "compound_id": "compound"},
    read_only=True,
    soft_delete=False,
    fields=(
        _fk("location_id", "محل", "locations"),
        _select("item_type", "نوع قلم", ITEM_TYPE_OPTIONS),
        _fk("product_id", "قطعه", "products"),
        _fk("compound_id", "کامپاند", "compounds"),
        _dec("physical_quantity", "موجودی فیزیکی"),
        _dec("reserved_quantity", "رزرو شده"),
        _dec("quality_hold_quantity", "قرنطینه"),
        _dec("in_transit_quantity", "در راه"),
        _datetime("last_movement_at", "آخرین گردش"),
    ),
)

TRANSACTIONS = ResourceSpec(
    name="transactions",
    label="گردش و انتقال مواد",
    singular="تراکنش موجودی",
    model=InventoryTransaction,
    create=schemas.TransactionCreate,
    description="ثبت فقط افزودنی؛ هر تراکنش مانده موجودی مبدا و مقصد را به‌روز می‌کند.",
    search_fields=("reference",),
    filters=("transaction_type", "item_type", "product_id", "compound_id"),
    relations={"from_location_id": "from_location", "to_location_id": "to_location"},
    read_only=True,
    soft_delete=False,
    order_field="occurred_at",
    fields=(
        _select("transaction_type", "نوع تراکنش", TRANSACTION_TYPE_OPTIONS),
        _select("item_type", "نوع قلم", ITEM_TYPE_OPTIONS),
        _fk("product_id", "قطعه", "products"),
        _fk("compound_id", "کامپاند", "compounds"),
        _dec("quantity", "مقدار"),
        _fk("from_location_id", "محل مبدا", "locations"),
        _fk("to_location_id", "محل مقصد", "locations"),
        _datetime("occurred_at", "زمان"),
        _text("reference", "مرجع"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

RECEIPTS = ResourceSpec(
    name="receipts",
    label="دریافت مواد",
    singular="دریافت",
    model=MaterialReceipt,
    create=schemas.ReceiptCreate,
    description="دریافت قطعی یا برنامه‌ریزی‌شده مواد اولیه و کامپاند (موجودی در راه).",
    search_fields=("supplier",),
    filters=("item_type", "is_confirmed", "product_id", "compound_id"),
    relations={"product_id": "product", "compound_id": "compound", "location_id": "location"},
    fields=(
        _select("item_type", "نوع قلم", ITEM_TYPE_OPTIONS, required=True),
        _fk("product_id", "قطعه", "products"),
        _fk("compound_id", "کامپاند", "compounds"),
        _dec("quantity", "مقدار", required=True),
        _datetime("expected_at", "زمان تحویل مورد انتظار", required=True),
        _fk("location_id", "محل تخلیه", "locations"),
        _text("supplier", "تأمین‌کننده"),
        _bool("is_confirmed", "تأییدشده", read_only=True),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

IMPORT_BATCHES = ResourceSpec(
    name="import-batches",
    label="سابقه ورود فایل",
    singular="دسته ورود",
    model=ImportBatch,
    create=schemas.StageCreate,  # فقط خواندنی
    description="تاریخچه ورود فایل‌های اکسل با تعداد ردیف پذیرفته و رد شده.",
    search_fields=("file_name",),
    filters=("status",),
    read_only=True,
    soft_delete=False,
    fields=(
        _text("file_name", "نام فایل"),
        _text("sheet_name", "شیت"),
        _num("row_count", "کل ردیف"),
        _num("accepted_count", "پذیرفته"),
        _num("rejected_count", "رد شده"),
        _select("status", "وضعیت", (("pending", "در انتظار"), ("validated", "اعتبارسنجی‌شده"), ("committed", "ثبت‌شده"), ("rejected", "رد شده"))),
        _text("imported_by", "ورود توسط"),
        _datetime("created_at", "زمان"),
        _text("notes", "یادداشت", type="textarea", in_list=False),
    ),
)


SHIFTS = ResourceSpec(
    name="shifts",
    label="شیفت‌ها",
    singular="شیفت",
    model=ShiftDefinition,
    create=schemas.ShiftCreate,
    description=(
        "الگوی شیفت‌های کارخانه با ساعت شروع/پایان، استراحت، روزهای کاری و تعداد اپراتور."
    ),
    search_fields=("code", "name", "group_name"),
    filters=("is_active", "group_name", "line_id"),
    relations={"line_id": "line"},
    fields=(
        _text("code", "کد", required=True, placeholder="S-MORNING"),
        _text("name", "نام", required=True),
        _fk("line_id", "خط تولید", "lines", help_text="خالی = شیفت مشترک همه خطوط"),
        _time("start_time", "ساعت شروع", required=True),
        _time("end_time", "ساعت پایان", required=True, help_text="شیفت شب می‌تواند از ۲۲ به ۶ روز بعد باشد."),
        _num("break_minutes", "استراحت (دقیقه)"),
        _text("working_days", "روزهای کاری", help_text="اعداد ۰ (دوشنبه) تا ۶ (یکشنبه) با کاما"),
        _num("operators_count", "تعداد اپراتور"),
        _text("group_name", "گروه شیفت"),
        _bool("is_active", "فعال"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

AVAILABILITY = ResourceSpec(
    name="operator-availability",
    label="ظرفیت نیروی انسانی",
    singular="ظرفیت روزانه شیفت",
    model=OperatorAvailability,
    create=schemas.AvailabilityCreate,
    description=(
        "تعداد اپراتور حاضر و غایب در هر تاریخ و شیفت؛ مبنای محدودیت نیروی انسانی در ظرفیت واقعی."
    ),
    search_fields=(),
    filters=("shift_id", "work_date"),
    relations={"shift_id": "shift"},
    order_field="work_date",
    fields=(
        _date("work_date", "تاریخ", required=True),
        _fk("shift_id", "شیفت", "shifts", required=True),
        _num("available_count", "حاضر"),
        _num("absent_count", "غایب"),
        _text("note", "یادداشت", type="textarea", in_list=False),
    ),
)

MAINTENANCE = ResourceSpec(
    name="maintenance",
    label="تعمیرات و توقفات",
    singular="رکورد تعمیر",
    model=MaintenanceEvent,
    create=schemas.MaintenanceCreate,
    description=(
        "توقفات برنامه‌ریزی‌شده و خرابی دستگاه/قالب؛ زمان آن‌ها از ظرفیت واقعی کسر می‌شود."
    ),
    search_fields=("reason",),
    filters=("equipment_type", "kind", "status", "machine_id", "mold_id"),
    relations={"machine_id": "machine", "mold_id": "mold"},
    order_field="starts_at",
    fields=(
        _select("equipment_type", "نوع تجهیز", EQUIPMENT_TYPE_OPTIONS, required=True),
        _fk("machine_id", "دستگاه", "machines"),
        _fk("mold_id", "قالب", "molds"),
        _select("kind", "نوع توقف", MAINTENANCE_KIND_OPTIONS),
        _select("status", "وضعیت", MAINTENANCE_STATUS_OPTIONS),
        _datetime("starts_at", "شروع", required=True),
        _datetime("ends_at", "پایان واقعی"),
        _datetime("estimated_end_at", "پایان برآوردی"),
        _text("reason", "علت", required=True),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)

SETUP_MATRIX = ResourceSpec(
    name="setup-matrix",
    label="ماتریس تعویض",
    singular="قاعده تعویض",
    model=SetupMatrix,
    create=schemas.SetupMatrixCreate,
    description=(
        "زمان تعویض برای هر انتقال (محصول، قالب، کامپاند) روی هر دستگاه؛ مبنای زمان‌بندی واقعی."
    ),
    search_fields=(),
    filters=("machine_id", "setup_type", "is_default", "to_product_id"),
    relations={
        "machine_id": "machine",
        "from_product_id": "from_product",
        "to_product_id": "to_product",
        "from_mold_id": "from_mold",
        "to_mold_id": "to_mold",
        "from_compound_id": "from_compound",
        "to_compound_id": "to_compound",
    },
    fields=(
        _fk("machine_id", "دستگاه", "machines", help_text="خالی یعنی قاعده عمومی همه دستگاه‌ها"),
        _fk("from_product_id", "از محصول", "products"),
        _fk("to_product_id", "به محصول", "products"),
        _fk("from_mold_id", "از قالب", "molds", in_list=False),
        _fk("to_mold_id", "به قالب", "molds", in_list=False),
        _fk("from_compound_id", "از کامپاند", "compounds", in_list=False),
        _fk("to_compound_id", "به کامپاند", "compounds", in_list=False),
        _select("setup_type", "نوع تعویض", SETUP_TYPE_OPTIONS),
        _dec("setup_minutes", "زمان تعویض (دقیقه)", required=True),
        _bool("is_default", "قاعده پیش‌فرض دستگاه"),
        _text("notes", "توضیحات", type="textarea", in_list=False),
    ),
)


RESOURCE_SPECS: dict[str, ResourceSpec] = {
    spec.name: spec
    for spec in (
        PRODUCTS,
        COMPOUNDS,
        LINES,
        MACHINES,
        MOLDS,
        COMPATIBILITIES,
        CAPABILITIES,
        ORDERS,
        STAGES,
        ROUTES,
        OPERATIONS,
        DEPENDENCIES,
        INPUTS,
        SHIFTS,
        AVAILABILITY,
        MAINTENANCE,
        SETUP_MATRIX,
        LOCATIONS,
        BALANCES,
        TRANSACTIONS,
        RECEIPTS,
        IMPORT_BATCHES,
    )
}


def get_spec(name: str) -> ResourceSpec:
    spec = RESOURCE_SPECS.get(name)
    if spec is None:
        raise KeyError(name)
    return spec


def spec_meta(spec: ResourceSpec) -> dict[str, Any]:
    return {
        "name": spec.name,
        "label": spec.label,
        "singular": spec.singular,
        "description": spec.description,
        "read_only": spec.read_only,
        "search_fields": list(spec.search_fields),
        "filters": list(spec.filters),
        "fields": [
            {
                "name": item.name,
                "label": item.label,
                "type": item.type,
                "required": item.required,
                "options": [{"value": value, "label": label} for value, label in item.options],
                "resource": item.resource,
                "in_list": item.in_list,
                "in_form": item.in_form,
                "read_only": item.read_only,
                "help_text": item.help_text,
                "placeholder": item.placeholder,
            }
            for item in spec.fields
        ],
    }
