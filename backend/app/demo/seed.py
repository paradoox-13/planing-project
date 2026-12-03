"""داده نمونه کامل برای ارائه واقعی سامانه برنامه‌ریزی تولید.

این ماژول همه جدول‌های سامانه را با داده نمونه پر می‌کند تا پروژه بدون هیچ ورود
دستی، با تمام حالت‌ها (وضعیت‌های سفارش، پرس، قالب، برنامه، عملیات، انبار، شیفت،
تعمیرات، کیفیت و ...) قابل ارائه باشد.

نکات:
* داده‌ها به تاریخ اجرا لنگر می‌خورند: ۸ روز گذشته تا ۵ روز آینده.
* خروجی برای هر بار اجرا در همان روز یکسان (deterministic) است.
* رکوردها در جدول‌هایی که ستون ``is_demo`` دارند با is_demo=True ذخیره می‌شوند.
* پاک‌سازی کامل و بدون باقی‌مانده FK انجام می‌شود؛ این اسکریپت فقط برای محیط
  غیر production است.

اجرا:
    python -m app.demo.seed            # پاک‌سازی و درج دوباره داده نمونه
    python -m app.demo.seed --purge    # فقط پاک‌سازی داده نمونه
    python -m app.demo.seed --check    # نمایش تعداد ردیف هر جدول
"""

from __future__ import annotations

import argparse
import random
from datetime import date, datetime, timedelta, timezone
from datetime import time as dtime
from decimal import Decimal

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import (
    AppSetting,
    AuditLog,
    Base,
    Compound,
    ImportBatch,
    InventoryBalance,
    InventoryLocation,
    InventoryTransaction,
    Machine,
    MaintenanceEvent,
    MaterialReceipt,
    Mold,
    MoldMachineCompatibility,
    OperationDependency,
    OperationInput,
    OperatorAvailability,
    OrderChangeLog,
    PlanningJob,
    ProcessStage,
    Product,
    ProductionActual,
    ProductionCapability,
    ProductionLine,
    ProductionOrder,
    ProductionOrderItem,
    ProductionPlan,
    ProductRoute,
    QualityInspection,
    RouteOperation,
    ScheduledOperation,
    ScrapRecord,
    SetupEvent,
    SetupMatrix,
    ShiftDefinition,
    User,
    WorkCalendar,
)
from app.models.enums import (
    DependencyType,
    EquipmentType,
    ImportStatus,
    InputRelationType,
    ItemType,
    LineType,
    LocationType,
    MachineStatus,
    MaintenanceKind,
    MaintenanceStatus,
    MoldStatus,
    OperationStatus,
    OrderStatus,
    PlanStatus,
    PlanningJobStatus,
    Priority,
    SetupType,
    TransactionType,
    UserRole,
)

UTC = timezone.utc
D = Decimal

USABLE_MACHINE_STATUSES = {
    MachineStatus.READY,
    MachineStatus.RUNNING,
    MachineStatus.RESERVED,
}

OPERATOR_NAMES = [
    "رضا کریمی",
    "مهدی رضایی",
    "حسین مرادی",
    "سعید احمدی",
    "علی موسوی",
    "مریم حسینی",
    "امیر قاسمی",
    "فاطمه صادقی",
]


# --------------------------------------------------------------------------- داده خام
_PRODUCTS = [
    ("FG-1101", "بوش طاق خودرو", "بوش", ItemType.PRODUCT, "عدد"),
    ("FG-1102", "واشر درب موتور", "واشر", ItemType.PRODUCT, "عدد"),
    ("FG-1140", "بوش کمک‌فنر", "بوش", ItemType.PRODUCT, "عدد"),
    ("FG-1203", "لاستیک پایدارکننده", "لاستیک", ItemType.PRODUCT, "عدد"),
    ("FG-1310", "درپوش گردگیر", "درپوش", ItemType.PRODUCT, "عدد"),
    ("FG-1402", "بوش متعادل‌کننده", "بوش", ItemType.PRODUCT, "عدد"),
    ("FG-1505", "دسته موتور", "دسته", ItemType.PRODUCT, "عدد"),
    ("FG-1610", "کاپشن کمک‌فنر", "درپوش", ItemType.PRODUCT, "عدد"),
    ("SF-2201", "بوش فلزی ماشین‌کاری‌شده", "فلز", ItemType.METAL_PART, "عدد"),
    ("SF-2202", "واشر فلزی پرس‌شده", "فلز", ItemType.METAL_PART, "عدد"),
    ("SF-2301", "بوش طاق چسب‌خورده", "بوش", ItemType.SEMI_FINISHED, "عدد"),
    ("SF-2302", "واشر درب موتور چسب‌خورده", "واشر", ItemType.SEMI_FINISHED, "عدد"),
    ("RM-ST12", "ورق فولادی ST12", "مواد اولیه", ItemType.RAW_MATERIAL, "kg"),
]

FINISHED_PRODUCT_CODES = [code for code, *_rest in _PRODUCTS if code.startswith("FG-")]

_COMPOUNDS = [
    {
        "code": "CMP-01",
        "name": "کامپاند EPDM 70",
        "on_hand": D("12400"),
        "min_stock": D("6000"),
        "lead": 21,
        "scrap": D("0.015"),
    },
    {
        "code": "CMP-02",
        "name": "کامپاند NBR 60",
        "on_hand": D("3100"),
        "min_stock": D("4000"),
        "lead": 30,
        "scrap": D("0.018"),
    },
    {
        "code": "CMP-03",
        "name": "کامپاند NR/SBR",
        "on_hand": D("8600"),
        "min_stock": D("3500"),
        "lead": 14,
        "scrap": D("0.02"),
    },
    {
        "code": "CMP-04",
        "name": "کامپاند CR ضدآب",
        "on_hand": D("1750"),
        "min_stock": D("2000"),
        "lead": 45,
        "scrap": D("0.022"),
    },
    {
        "code": "CMP-05",
        "name": "کامپاند سیلیکون",
        "on_hand": D("0"),
        "min_stock": D("800"),
        "lead": 60,
        "scrap": D("0.025"),
    },
    {
        "code": "CMP-06",
        "name": "کامپاند FKM",
        "on_hand": D("24000"),
        "min_stock": D("5000"),
        "lead": 40,
        "scrap": D("0.012"),
    },
]

_LINES = [
    ("METAL", "خط فلز", LineType.METAL, 1, 780, "عدد", 6, True),
    ("PREP", "خط آماده‌سازی", LineType.PREPARATION, 2, 650, "عدد", 4, True),
    ("GLUE", "خط چسب", LineType.GLUE, 3, 540, "عدد", 5, True),
    ("POLYMER", "خط پلیمر (پرس)", LineType.POLYMER, 4, 380, "عدد", 9, True),
    ("FINISH", "خط تکمیل و بسته‌بندی", LineType.FINISHING, 5, 900, "عدد", 7, True),
    ("CNC", "خط سی‌ان‌سی", LineType.CNC, 6, 120, "عدد", 2, True),
    ("MACHINING", "خط ماشین‌کاری", LineType.MACHINING, 7, 260, "عدد", 3, True),
    ("PAINT", "خط رنگ و پوشش", LineType.OTHER, 8, 150, "عدد", 2, False),
]

_MACHINES = [
    ("METAL", "M-101", "پرس ضربه فلز ۱", LineType.METAL, 780, MachineStatus.READY, 2, 0.95, 0.012, 1),
    ("METAL", "M-102", "پرس ضربه فلز ۲", LineType.METAL, 780, MachineStatus.RUNNING, 2, 0.93, 0.015, 1),
    ("METAL", "M-103", "گیوتین فلز", LineType.METAL, 620, MachineStatus.SCHEDULED_SERVICE, 1, 0.9, 0.02, 1),
    ("PREP", "PR-201", "خط آماده‌سازی ۱", LineType.PREPARATION, 650, MachineStatus.READY, 2, 0.97, 0.01, 1),
    ("PREP", "PR-202", "خط آماده‌سازی ۲", LineType.PREPARATION, 650, MachineStatus.RUNNING, 2, 0.96, 0.011, 1),
    ("GLUE", "G-301", "خط چسب ۱", LineType.GLUE, 540, MachineStatus.RUNNING, 3, 0.94, 0.018, 1),
    ("GLUE", "G-302", "خط چسب ۲", LineType.GLUE, 540, MachineStatus.READY, 3, 0.95, 0.016, 1),
    ("POLYMER", "P01", "پرس ۱", LineType.PRESS, 190, MachineStatus.RUNNING, 1, 0.96, 0.02, 2),
    ("POLYMER", "P02", "پرس ۲", LineType.PRESS, 190, MachineStatus.RUNNING, 1, 0.95, 0.022, 1),
    ("POLYMER", "P03", "پرس ۳", LineType.PRESS, 190, MachineStatus.READY, 1, 0.94, 0.024, 1),
    ("POLYMER", "P04", "پرس ۴", LineType.PRESS, 190, MachineStatus.REPAIRING, 1, 0.91, 0.03, 1),
    ("POLYMER", "P05", "پرس ۵", LineType.PRESS, 190, MachineStatus.RUNNING, 1, 0.95, 0.021, 1),
    ("POLYMER", "P06", "پرس ۶", LineType.PRESS, 190, MachineStatus.BROKEN, 1, 0.9, 0.035, 1),
    ("POLYMER", "P07", "پرس ۷", LineType.PRESS, 190, MachineStatus.RUNNING, 1, 0.94, 0.023, 1),
    ("POLYMER", "P08", "پرس ۸", LineType.PRESS, 190, MachineStatus.RESERVED, 1, 0.93, 0.025, 2),
    ("POLYMER", "P09", "پرس ۹", LineType.PRESS, 190, MachineStatus.OUT_OF_SERVICE, 1, 0.9, 0.03, 1),
    ("POLYMER", "P10", "پرس ۱۰", LineType.PRESS, 190, MachineStatus.INACTIVE, 1, 0.9, 0.03, 1),
    ("FINISH", "F-201", "خط تکمیل ۱", LineType.FINISHING, 900, MachineStatus.RUNNING, 4, 0.97, 0.008, 1),
    ("FINISH", "F-202", "خط تکمیل ۲", LineType.FINISHING, 900, MachineStatus.READY, 4, 0.96, 0.009, 1),
    ("CNC", "C-301", "مرکز سی‌ان‌سی", LineType.CNC, 120, MachineStatus.RUNNING, 1, 0.93, 0.015, 1),
    ("MACHINING", "MC-401", "دستگاه ماشین‌کاری", LineType.MACHINING, 260, MachineStatus.READY, 1, 0.94, 0.014, 1),
]

_MOLDS = [
    {
        "code": "MT-101",
        "name": "قالب بوش طاق ۴ حفره",
        "cavities": 4,
        "status": MoldStatus.INSTALLED,
        "physical_sets": 1,
        "cycles_used": 240_000,
        "max_cycles": 400_000,
        "next_service_offset": 12,
        "last_repair_offset": -40,
    },
    {
        "code": "MT-102",
        "name": "قالب واشر درب موتور ۲ حفره",
        "cavities": 2,
        "status": MoldStatus.READY,
        "physical_sets": 1,
        "cycles_used": 248_500,
        "max_cycles": 250_000,
        "next_service_offset": 3,
        "last_repair_offset": -120,
    },
    {
        "code": "MT-103",
        "name": "قالب بوش کمک‌فنر ۴ حفره",
        "cavities": 4,
        "status": MoldStatus.BROKEN,
        "physical_sets": 1,
        "cycles_used": 180_000,
        "max_cycles": 300_000,
        "next_service_offset": None,
        "last_repair_offset": -200,
    },
    {
        "code": "MT-104",
        "name": "قالب لاستیک پایدارکننده ۲ حفره",
        "cavities": 2,
        "status": MoldStatus.REPAIRING,
        "physical_sets": 1,
        "cycles_used": 96_000,
        "max_cycles": 250_000,
        "next_service_offset": 8,
        "last_repair_offset": -1,
    },
    {
        "code": "MT-105",
        "name": "قالب درپوش گردگیر ۸ حفره",
        "cavities": 8,
        "status": MoldStatus.READY,
        "physical_sets": 2,
        "cycles_used": 42_000,
        "max_cycles": 300_000,
        "next_service_offset": 25,
        "last_repair_offset": -15,
    },
    {
        "code": "MT-106",
        "name": "قالب بوش متعادل‌کننده ۴ حفره",
        "cavities": 4,
        "status": MoldStatus.INACTIVE,
        "physical_sets": 1,
        "cycles_used": 310_000,
        "max_cycles": 300_000,
        "next_service_offset": None,
        "last_repair_offset": -300,
    },
    {
        "code": "MT-107",
        "name": "قالب دسته موتور ۲ حفره",
        "cavities": 2,
        "status": MoldStatus.READY,
        "physical_sets": 1,
        "cycles_used": 208_000,
        "max_cycles": 320_000,
        "next_service_offset": -5,
        "last_repair_offset": -60,
    },
    {
        "code": "MT-108",
        "name": "قالب کاپشن کمک‌فنر ۴ حفره",
        "cavities": 4,
        "status": MoldStatus.READY,
        "physical_sets": 1,
        "cycles_used": 12_000,
        "max_cycles": None,
        "next_service_offset": 40,
        "last_repair_offset": None,
    },
]

# (محصول، قالب، پرس، کامپاند، کد رابر، حفره، زمان سیکل ثانیه، مصرف، مبنا، واحد، راندمان، ضایعات، وضعیت داده)
_CAPABILITIES = [
    ("FG-1101", "MT-101", "P01", "CMP-01", "R-1101", 4, "38.5", "0.42", "per_cycle", "kg", "0.985", "0.018", "verified"),
    ("FG-1101", "MT-101", "P02", "CMP-01", "R-1101", 4, "39.0", "0.42", "per_cycle", "kg", "0.980", "0.020", "verified"),
    ("FG-1101", "MT-105", "P03", "CMP-01", "R-1101", 8, "46.0", "0.80", "per_cycle", "kg", "0.960", "0.030", "unverified"),
    ("FG-1102", "MT-102", "P02", "CMP-03", "R-1102", 2, "31.0", "0.24", "per_cycle", "kg", "0.982", "0.020", "verified"),
    ("FG-1102", "MT-102", "P05", "CMP-03", "R-1102", 2, "31.5", "0.24", "per_cycle", "kg", "0.978", "0.022", "verified"),
    ("FG-1140", "MT-103", "P03", "CMP-02", "R-1140", 4, "41.0", "0.38", "per_cycle", "kg", "0.975", "0.025", "verified"),
    ("FG-1140", "MT-105", "P08", "CMP-02", "R-1140", 8, "55.0", "0.75", "per_cycle", "kg", "0.950", "0.035", "unverified"),
    ("FG-1203", "MT-104", "P05", "CMP-04", "R-1203", 2, "29.0", "0.30", "per_cycle", "kg", "0.970", "0.028", "verified"),
    ("FG-1310", "MT-105", "P07", "CMP-01", "R-1310", 8, "44.0", "0.85", "per_cycle", "kg", "0.980", "0.020", "verified"),
    ("FG-1402", "MT-106", "P06", "CMP-05", "R-1402", 4, "52.0", "0.55", "per_cycle", "kg", "0.940", "0.040", "unverified"),
    ("FG-1505", "MT-107", "P01", "CMP-03", "R-1505", 2, "36.0", "0.26", "per_cycle", "kg", "0.972", "0.026", "verified"),
    ("FG-1610", "MT-108", "P05", "CMP-06", "R-1610", 4, "47.0", "1.20", "per_batch", "kg", "0.965", "0.030", "unverified"),
]

_STAGES = [
    ("ST-METAL", "فلز", LineType.METAL, 1, "METAL"),
    ("ST-PREP", "آماده‌سازی", LineType.PREPARATION, 2, "PREP"),
    ("ST-GLUE", "چسب", LineType.GLUE, 3, "GLUE"),
    ("ST-POLYMER", "پلیمر (پرس)", LineType.POLYMER, 4, "POLYMER"),
    ("ST-FINISH", "تکمیل", LineType.FINISHING, 5, "FINISH"),
    ("ST-CNC", "سی‌ان‌سی", LineType.CNC, 6, "CNC"),
    ("ST-MACHINE", "ماشین‌کاری", LineType.MACHINING, 7, "MACHINING"),
    ("ST-PACK", "بسته‌بندی", LineType.FINISHING, 8, "FINISH"),
]

_ROUTE_STAGES = {
    "FG-1101": ["ST-METAL", "ST-PREP", "ST-GLUE", "ST-POLYMER", "ST-FINISH", "ST-PACK"],
    "FG-1102": ["ST-METAL", "ST-GLUE", "ST-POLYMER", "ST-FINISH", "ST-PACK"],
    "FG-1140": ["ST-CNC", "ST-PREP", "ST-GLUE", "ST-POLYMER", "ST-FINISH"],
    "FG-1203": ["ST-METAL", "ST-POLYMER", "ST-FINISH"],
    "FG-1310": ["ST-PREP", "ST-POLYMER", "ST-FINISH", "ST-PACK"],
    "FG-1402": ["ST-METAL", "ST-MACHINE", "ST-GLUE", "ST-POLYMER", "ST-FINISH"],
    "FG-1505": ["ST-METAL", "ST-PREP", "ST-POLYMER", "ST-FINISH", "ST-PACK"],
    "FG-1610": ["ST-METAL", "ST-POLYMER", "ST-FINISH"],
}

# (کد سفارش، محصول، مقدار، اولویت، وضعیت، مشتری، مهلت نسبت به امروز، ماه نسبت به امروز)
_ORDERS = [
    ("ORD-2501", "FG-1101", 210000, Priority.URGENT, OrderStatus.ACTIVE, "ایران‌خودرو", 6, 0),
    ("ORD-2502", "FG-1102", 175000, Priority.IMPORTANT, OrderStatus.ACTIVE, "سایپا", 4, 0),
    ("ORD-2503", "FG-1140", 140000, Priority.NORMAL, OrderStatus.ACTIVE, "قطعات خودرو سازان", -2, 0),
    ("ORD-2504", "FG-1203", 120000, Priority.IMPORTANT, OrderStatus.ACTIVE, "سایپا", 3, 0),
    ("ORD-2505", "FG-1310", 90000, Priority.NORMAL, OrderStatus.ACTIVE, "پارس‌خودرو", 5, 0),
    ("ORD-2506", "FG-1402", 60000, Priority.URGENT, OrderStatus.ACTIVE, "ایران‌خودرو", -1, 0),
    ("ORD-2507", "FG-1505", 45000, Priority.NORMAL, OrderStatus.ACTIVE, "بازار آزاد", 9, 0),
    ("ORD-2508", "FG-1610", 30000, Priority.NORMAL, OrderStatus.ACTIVE, "سایپا", 12, 0),
    ("ORD-2509", "FG-1101", 110000, Priority.IMPORTANT, OrderStatus.ACTIVE, "ایران‌خودرو", 18, 1),
    ("ORD-2495", "FG-1101", 150000, Priority.NORMAL, OrderStatus.COMPLETED, "ایران‌خودرو", -8, -1),
    ("ORD-2496", "FG-1102", 75000, Priority.IMPORTANT, OrderStatus.COMPLETED, "سایپا", -6, -1),
    ("ORD-2497", "FG-1140", 40000, Priority.NORMAL, OrderStatus.CANCELLED, "قطعات خودرو سازان", -3, 0),
]

_SHIFTS = [
    ("S-MORNING", "شیفت صبح", dtime(6, 0), dtime(14, 0), 30, "A", 9, True),
    ("S-EVENING", "شیفت عصر", dtime(14, 0), dtime(22, 0), 30, "B", 9, True),
    ("S-NIGHT", "شیفت شب", dtime(22, 0), dtime(6, 0), 45, "C", 9, True),
    ("S-12A", "شیفت ۱۲ ساعته اول", dtime(6, 0), dtime(18, 0), 60, "A", 8, True),
    ("S-12B", "شیفت ۱۲ ساعته دوم", dtime(18, 0), dtime(6, 0), 60, "B", 8, False),
]

_LOCATIONS = [
    ("RAW-METAL", "انبار مواد اولیه فلزی", LocationType.RAW_WAREHOUSE, 1, "METAL", 60000, "kg", False),
    ("LINE-METAL", "انبار کنار خط فلز", LocationType.LINE, 2, "METAL", 6000, "عدد", False),
    ("LINE-POLYMER", "انبار کنار خط پلیمر", LocationType.LINE, 3, "POLYMER", 8000, "عدد", False),
    ("WIP-METAL", "انبار میانی فلز", LocationType.WIP_WAREHOUSE, 4, None, 40000, "عدد", False),
    ("WIP-PREP", "انبار میانی آماده‌سازی", LocationType.WIP_WAREHOUSE, 5, None, 26000, "عدد", False),
    ("WIP-GLUE", "انبار میانی چسب", LocationType.WIP_WAREHOUSE, 6, None, 12000, "عدد", False),
    ("WIP-FINISH", "انبار میانی تکمیل", LocationType.WIP_WAREHOUSE, 7, None, 16000, "عدد", False),
    ("FG-WH", "انبار محصول نهایی", LocationType.PRODUCT_WAREHOUSE, 8, None, 40000, "عدد", False),
    ("SHIP", "محل بارگیری و ارسال", LocationType.SHIPPING, 9, None, 5000, "عدد", False),
    ("QC-HOLD", "انبار قرنطینه کیفیت", LocationType.QUARANTINE, 10, None, 3000, "عدد", True),
    ("SCRAP-ZONE", "محل جمع‌آوری ضایعات", LocationType.OTHER, 11, None, 2000, "عدد", False),
]


# --------------------------------------------------------------------------- ابزار
def _dt(day: date, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC)


def _shift_day(day: date, days: int) -> date:
    return day + timedelta(days=days)


def _is_working_day(day: date) -> bool:
    # جمعه تعطیل رسمی هفتگی است.
    return day.weekday() != 4


def _count_rows(session: Session) -> dict[str, int]:
    counts: dict[str, int] = {}
    for table in Base.metadata.sorted_tables:
        counts[table.name] = session.scalar(select(func.count()).select_from(table)) or 0
    return counts


# --------------------------------------------------------------------------- پاک‌سازی
# جدول‌هایی که ستون is_demo دارند؛ مبنای تشخیص «داده واقعی» همین‌ها هستند.
DEMO_FLAGGED_MODELS = (
    Product,
    Compound,
    ProductionLine,
    Machine,
    Mold,
    ProductionOrder,
    InventoryLocation,
    ProductionPlan,
)


def _count_real_rows(session: Session) -> int:
    total = 0
    for model in DEMO_FLAGGED_MODELS:
        column = model.__table__.columns["is_demo"]
        total += int(
            session.scalar(select(func.count()).select_from(model).where(column.is_(False))) or 0
        )
    return total


def count_real_rows() -> int:
    """تعداد رکوردهای واقعی (is_demo=False) در جدول‌های پایه."""
    with SessionLocal() as session:
        return _count_real_rows(session)


def count_sample_rows() -> int:
    """تعداد رکوردهای نمونه (is_demo=True) در جدول‌های پایه."""
    total = 0
    with SessionLocal() as session:
        for model in DEMO_FLAGGED_MODELS:
            column = model.__table__.columns["is_demo"]
            total += int(
                session.scalar(select(func.count()).select_from(model).where(column.is_(True))) or 0
            )
    return total


def purge(force: bool = False) -> int:
    """حذف کامل داده‌ها با ترتیب صحیح وابستگی‌های کلید خارجی.

    اگر داده واقعی وجود داشته باشد و ``force`` نباشد، عمل انجام نمی‌شود تا
    داده ورودی کاربر از دست نرود.
    """
    removed = 0
    with SessionLocal() as session:
        if not force:
            real = _count_real_rows(session)
            if real:
                raise RuntimeError(
                    f"پایگاه داده شامل {real} رکورد واقعی است. برای جلوگیری از حذف داده واقعی، "
                    "پاک‌سازی انجام نشد. ابتدا داده واقعی را حذف کنید یا از --force استفاده کنید."
                )
        # ارجاع خودی نسخه‌های برنامه باید پیش از حذف باز شود (SQLite FK فوری است).
        session.execute(update(ProductionPlan).values(based_on_plan_id=None))
        for table in reversed(Base.metadata.sorted_tables):
            result = session.execute(delete(table))
            removed += result.rowcount or 0
        session.commit()
    return removed


# --------------------------------------------------------------------------- کاتالوگ
def _seed_catalog(session: Session, ctx: dict) -> None:
    today: date = ctx["today"]

    products: dict[str, Product] = {}
    for code, name, family, item_type, uom in _PRODUCTS:
        product = Product(
            code=code,
            name=name,
            family=family,
            item_type=item_type,
            uom=uom,
            is_demo=True,
        )
        session.add(product)
        products[code] = product

    compounds: dict[str, Compound] = {}
    for item in _COMPOUNDS:
        compound = Compound(
            code=item["code"],
            name=item["name"],
            uom="kg",
            on_hand_quantity=item["on_hand"],
            min_stock_quantity=item["min_stock"],
            lead_time_days=item["lead"],
            default_scrap_rate=item["scrap"],
            is_demo=True,
        )
        session.add(compound)
        compounds[item["code"]] = compound

    lines: dict[str, ProductionLine] = {}
    for code, name, line_type, sequence, capacity, unit, operators, active in _LINES:
        line = ProductionLine(
            code=code,
            name=name,
            line_type=line_type,
            sequence=sequence,
            capacity_per_hour=D(capacity),
            capacity_unit=unit,
            operators_required=operators,
            is_active=active,
            is_demo=True,
        )
        session.add(line)
        lines[code] = line
    session.flush()

    machines: dict[str, Machine] = {}
    for index, (
        line_code,
        code,
        name,
        machine_type,
        capacity,
        status,
        operators,
        performance,
        scrap,
        parallel,
    ) in enumerate(_MACHINES):
        machine = Machine(
            line_id=lines[line_code].id,
            code=code,
            name=name,
            machine_type=machine_type,
            capacity_per_hour=D(capacity),
            capacity_unit="عدد/ساعت",
            status=status,
            operators_required=operators,
            performance_factor=D(str(performance)),
            scrap_rate=D(str(scrap)),
            max_parallel_operations=parallel,
            is_active=status is not MachineStatus.INACTIVE,
            is_demo=True,
            notes=None if index % 5 else "داده نمونه برای نمایش وضعیت‌های مختلف دستگاه",
        )
        session.add(machine)
        machines[code] = machine
    session.flush()

    molds: dict[str, Mold] = {}
    for item in _MOLDS:
        last_repair = item["last_repair_offset"]
        next_service = item["next_service_offset"]
        mold = Mold(
            code=item["code"],
            name=item["name"],
            cavities=item["cavities"],
            status=item["status"],
            physical_sets=item["physical_sets"],
            cycles_used=item["cycles_used"],
            max_cycles=item["max_cycles"],
            last_repair_at=_dt(_shift_day(today, last_repair), 9) if last_repair is not None else None,
            next_service_at=_shift_day(today, next_service) if next_service is not None else None,
            is_demo=True,
        )
        session.add(mold)
        molds[item["code"]] = mold
    session.flush()

    # ورود فرضی فایل روابط پرس و قالب؛ همه قابلیت‌ها به این batch ارجاع می‌دهند.
    import_batch = ImportBatch(
        file_name="press-mold-relations.xlsx",
        sheet_name="روابط پرس و قالب",
        file_hash="sample-data-deterministic-hash",
        row_count=len(_CAPABILITIES) + 6,
        accepted_count=len(_CAPABILITIES),
        rejected_count=6,
        status=ImportStatus.COMMITTED,
        imported_by="کارشناس برنامه‌ریزی",
        notes="بارگذاری نمونه ساختار روابط پرس و قالب",
    )
    session.add(import_batch)
    session.flush()

    compatible: set[tuple[str, str]] = set()
    capabilities: list[ProductionCapability] = []
    for row_number, (
        product_code,
        mold_code,
        machine_code,
        compound_code,
        rubber_code,
        cavities,
        cycle_time,
        consumption,
        base,
        unit,
        yield_rate,
        scrap_rate,
        data_status,
    ) in enumerate(_CAPABILITIES, start=2):
        capability = ProductionCapability(
            product_id=products[product_code].id,
            mold_id=molds[mold_code].id,
            machine_id=machines[machine_code].id,
            compound_id=compounds[compound_code].id,
            rubber_code=rubber_code,
            cavities=cavities,
            cycle_time_seconds=D(cycle_time),
            compound_consumption=D(consumption),
            compound_consumption_base=base,
            compound_consumption_unit=unit,
            yield_rate=D(yield_rate),
            scrap_rate=D(scrap_rate),
            source_import_id=import_batch.id,
            source_row_number=row_number,
            data_status=data_status,
        )
        session.add(capability)
        capabilities.append(capability)
        compatible.add((mold_code, machine_code))

    # چند سازگاری اضافه که در فایل قابلیت‌ها نیامده است.
    compatible.add(("MT-101", "P07"))
    compatible.add(("MT-105", "P01"))
    for mold_code, machine_code in sorted(compatible):
        session.add(
            MoldMachineCompatibility(
                mold_id=molds[mold_code].id,
                machine_id=machines[machine_code].id,
                is_active=True,
            )
        )

    ctx.update(
        {
            "products": products,
            "compounds": compounds,
            "lines": lines,
            "machines": machines,
            "molds": molds,
            "capabilities": capabilities,
            "import_batch": import_batch,
        }
    )
    session.flush()


# --------------------------------------------------------------------------- مسیر تولید
def _seed_routing(session: Session, ctx: dict) -> None:
    products: dict[str, Product] = ctx["products"]
    compounds: dict[str, Compound] = ctx["compounds"]
    lines: dict[str, ProductionLine] = ctx["lines"]

    stages: dict[str, ProcessStage] = {}
    for code, name, stage_type, sequence, line_code in _STAGES:
        stage = ProcessStage(
            code=code,
            name=name,
            stage_type=stage_type,
            sequence=sequence,
            default_line_id=lines[line_code].id,
        )
        session.add(stage)
        stages[code] = stage
    session.flush()

    routes: dict[str, ProductRoute] = {}
    route_operations: dict[tuple[str, str], RouteOperation] = {}

    for product_code, stage_codes in _ROUTE_STAGES.items():
        product = products[product_code]

        # نسخه قدیمی و غیرفعال برای یکی از محصولات تا حالت تاریخچه مسیر هم پوشش داده شود.
        versions = [1, 2] if product_code == "FG-1101" else [1]
        for version in versions:
            route = ProductRoute(
                product_id=product.id,
                code=f"RT-{product_code}",
                name=f"مسیر تولید {product.name} - نسخه {version}",
                version=version,
                is_active=version == max(versions),
                notes="نسخه بازنگری‌شده با حذف مرحله اضافی" if version > 1 else None,
            )
            session.add(route)
            routes[f"{product_code}-v{version}"] = route
            session.flush()

            for index, stage_code in enumerate(stage_codes, start=1):
                stage = stages[stage_code]
                is_glue = stage_code == "ST-GLUE"
                operation = RouteOperation(
                    route_id=route.id,
                    stage_id=stage.id,
                    sequence=index,
                    is_required=not (stage_code == "ST-PREP" and version == 2),
                    is_optional=stage_code == "ST-PREP" and version == 2,
                    is_removable=stage_code == "ST-PACK",
                    is_parallel=is_glue,
                    alternative_group="glue-line" if is_glue else None,
                    rework_target_sequence=2 if stage_code == "ST-FINISH" else None,
                    standard_duration_minutes=D("45") if stage_code != "ST-POLYMER" else D("240"),
                    capacity_per_hour=D("540")
                    if stage_code == "ST-GLUE"
                    else D("900")
                    if stage_code in {"ST-FINISH", "ST-PACK"}
                    else D("650"),
                    capacity_unit="عدد/ساعت",
                    yield_rate=D("0.98") if stage_code != "ST-POLYMER" else D("0.965"),
                )
                session.add(operation)
                route_operations[(f"{product_code}-v{version}", stage_code)] = operation
            session.flush()

            # یک وابستگی از نوع OPERATION برای پوشش کامل انواع وابستگی
            if product_code == "FG-1101" and version == 1:
                session.add(
                    OperationDependency(
                        operation_id=route_operations[("FG-1101-v1", "ST-GLUE")].id,
                        depends_on_operation_id=route_operations[("FG-1101-v1", "ST-METAL")].id,
                        dependency_type=DependencyType.OPERATION,
                        min_lag_minutes=0,
                        transfer_minutes=15,
                        notes="شروع چسب‌کاری پس از آزادسازی عملیات فلز",
                    )
                )

            # وابستگی زنجیره‌ای و وابستگی مواد
            for index, stage_code in enumerate(stage_codes[1:], start=1):
                previous_stage = stage_codes[index - 1]
                session.add(
                    OperationDependency(
                        operation_id=route_operations[(f"{product_code}-v{version}", stage_code)].id,
                        depends_on_operation_id=route_operations[
                            (f"{product_code}-v{version}", previous_stage)
                        ].id,
                        dependency_type=DependencyType.MATERIAL
                        if stage_code == "ST-POLYMER"
                        else DependencyType.FINISH_TO_START,
                        min_lag_minutes=30 if stage_code == "ST-POLYMER" else 0,
                        transfer_minutes=10,
                    )
                )

            # ورودی‌های عملیات پلیمر و چسب
            polymer_key = (f"{product_code}-v{version}", "ST-POLYMER")
            if polymer_key in route_operations:
                polymer_op = route_operations[polymer_key]
                metal_code = "SF-2202" if product_code == "FG-1102" else "SF-2201"
                session.add(
                    OperationInput(
                        operation_id=polymer_op.id,
                        input_product_id=products[metal_code].id,
                        quantity_per_unit=D("1"),
                        uom="عدد",
                        relation_type=InputRelationType.REQUIRED,
                    )
                )
                # ورودی جایگزین: قطعه فلزی نیمه‌ساخته یا قطعه فلزی خام
                session.add(
                    OperationInput(
                        operation_id=polymer_op.id,
                        input_product_id=products["SF-2301"].id,
                        quantity_per_unit=D("1"),
                        uom="عدد",
                        relation_type=InputRelationType.ALTERNATIVE,
                        alternative_group="metal-vs-glued",
                    )
                )
                session.add(
                    OperationInput(
                        operation_id=polymer_op.id,
                        input_compound_id=list(compounds.values())[0].id,
                        quantity_per_unit=D("0.11"),
                        uom="kg",
                        relation_type=InputRelationType.REQUIRED,
                    )
                )

            glue_key = (f"{product_code}-v{version}", "ST-GLUE")
            if glue_key in route_operations:
                session.add(
                    OperationInput(
                        operation_id=route_operations[glue_key].id,
                        input_compound_id=compounds["CMP-03"].id,
                        quantity_per_unit=D("0.02"),
                        uom="kg",
                        relation_type=InputRelationType.REQUIRED,
                    )
                )

    ctx.update({"stages": stages, "routes": routes, "route_operations": route_operations})
    session.flush()


# --------------------------------------------------------------------------- موجودی
def _seed_inventory(session: Session, ctx: dict) -> None:
    today: date = ctx["today"]
    rng: random.Random = ctx["rng"]
    products: dict[str, Product] = ctx["products"]
    lines: dict[str, ProductionLine] = ctx["lines"]

    locations: dict[str, InventoryLocation] = {}
    for code, name, location_type, sequence, line_code, capacity, uom, hold in _LOCATIONS:
        location = InventoryLocation(
            code=code,
            name=name,
            sequence=sequence,
            location_type=location_type,
            line_id=lines[line_code].id if line_code else None,
            capacity_quantity=D(capacity),
            uom=uom,
            is_quality_hold=hold,
            is_demo=True,
        )
        session.add(location)
        locations[code] = location
    session.flush()

    # (محل، نوع قلم، محصول، فیزیکی، رزرو، قرنطینه، در راه)
    balance_rows = [
        ("WIP-METAL", ItemType.METAL_PART, "SF-2201", "28600", "3200", "400", "0"),
        ("WIP-METAL", ItemType.METAL_PART, "SF-2202", "9400", "1100", "0", "0"),
        ("WIP-PREP", ItemType.SEMI_FINISHED, "SF-2301", "19400", "1800", "0", "900"),
        ("WIP-PREP", ItemType.SEMI_FINISHED, "SF-2302", "7600", "900", "300", "0"),
        ("WIP-GLUE", ItemType.SEMI_FINISHED, "SF-2302", "11200", "1500", "600", "0"),
        ("WIP-FINISH", ItemType.SEMI_FINISHED, "SF-2301", "8300", "700", "0", "0"),
        ("LINE-METAL", ItemType.METAL_PART, "SF-2201", "1400", "300", "0", "0"),
        ("LINE-POLYMER", ItemType.SEMI_FINISHED, "SF-2301", "2600", "800", "0", "0"),
        ("FG-WH", ItemType.PRODUCT, "FG-1101", "6400", "4200", "0", "0"),
        ("FG-WH", ItemType.PRODUCT, "FG-1102", "5100", "2600", "0", "0"),
        ("FG-WH", ItemType.PRODUCT, "FG-1140", "2200", "1800", "0", "0"),
        ("FG-WH", ItemType.PRODUCT, "FG-1203", "3300", "1200", "0", "0"),
        ("FG-WH", ItemType.PRODUCT, "FG-1310", "900", "400", "0", "0"),
        ("FG-WH", ItemType.PRODUCT, "FG-1402", "150", "100", "0", "0"),
        ("SHIP", ItemType.PRODUCT, "FG-1101", "1200", "0", "0", "1200"),
        ("QC-HOLD", ItemType.PRODUCT, "FG-1402", "320", "0", "320", "0"),
        ("RAW-METAL", ItemType.RAW_MATERIAL, "RM-ST12", "18400", "2400", "0", "0"),
    ]
    # موجودی کامپاند در انبار مواد اولیه (قلم از نوع compound)
    session.add(
        InventoryBalance(
            location_id=locations["RAW-METAL"].id,
            item_type=ItemType.COMPOUND,
            compound_id=ctx["compounds"]["CMP-01"].id,
            physical_quantity=D("8200"),
            reserved_quantity=D("1200"),
            last_movement_at=_dt(_shift_day(today, -2), 9, 30),
        )
    )

    for index, (location_code, item_type, product_code, physical, reserved, hold, transit) in enumerate(
        balance_rows
    ):
        session.add(
            InventoryBalance(
                location_id=locations[location_code].id,
                item_type=item_type,
                product_id=products[product_code].id,
                physical_quantity=D(physical),
                reserved_quantity=D(reserved),
                quality_hold_quantity=D(hold),
                in_transit_quantity=D(transit),
                last_movement_at=_dt(_shift_day(today, -rng.randint(0, 3)), 10, 15),
            )
        )

    transaction_rows = [
        (TransactionType.RECEIPT, ItemType.RAW_MATERIAL, "RM-ST12", "6000", None, "RAW-METAL", -6),
        (TransactionType.ISSUE, ItemType.RAW_MATERIAL, "RM-ST12", "4200", "RAW-METAL", "LINE-METAL", -5),
        (TransactionType.PRODUCTION, ItemType.METAL_PART, "SF-2201", "6400", "LINE-METAL", "WIP-METAL", -5),
        (TransactionType.TRANSFER, ItemType.METAL_PART, "SF-2201", "5200", "WIP-METAL", "WIP-PREP", -4),
        (TransactionType.CONSUMPTION, ItemType.SEMI_FINISHED, "SF-2301", "4800", "WIP-PREP", None, -3),
        (TransactionType.PRODUCTION, ItemType.PRODUCT, "FG-1101", "4100", None, "FG-WH", -3),
        (TransactionType.SHIPMENT, ItemType.PRODUCT, "FG-1101", "3600", "FG-WH", "SHIP", -2),
        (TransactionType.SCRAP, ItemType.SEMI_FINISHED, "SF-2301", "240", "WIP-PREP", None, -2),
        (TransactionType.QUALITY_HOLD, ItemType.PRODUCT, "FG-1402", "320", "FG-WH", "QC-HOLD", -1),
        (TransactionType.ADJUSTMENT, ItemType.PRODUCT, "FG-1102", "75", None, "FG-WH", 0),
        (TransactionType.RETURN_TO_PRODUCTION, ItemType.SEMI_FINISHED, "SF-2302", "180", "WIP-GLUE", "WIP-PREP", 0),
    ]
    orders_for_tx = ctx.get("orders", {})
    for tx_type, item_type, product_code, quantity, from_code, to_code, offset in transaction_rows:
        session.add(
            InventoryTransaction(
                transaction_type=tx_type,
                item_type=item_type,
                product_id=products[product_code].id,
                quantity=D(quantity),
                from_location_id=locations[from_code].id if from_code else None,
                to_location_id=locations[to_code].id if to_code else None,
                occurred_at=_dt(_shift_day(today, offset), 11, 30),
                order_id=next(iter(orders_for_tx.values())).id if orders_for_tx else None,
                reference=f"SMP-{offset:+d}",
                recorded_by="انباردار نمونه",
            )
        )

    session.add_all(
        [
            MaterialReceipt(
                item_type=ItemType.COMPOUND,
                compound_id=ctx["compounds"]["CMP-01"].id,
                quantity=D("4000"),
                expected_at=_dt(_shift_day(today, -2), 10),
                arrived_at=_dt(_shift_day(today, -2), 11, 20),
                is_confirmed=True,
                location_id=locations["RAW-METAL"].id,
                supplier="پتروشیمی تبریز",
            ),
            MaterialReceipt(
                item_type=ItemType.COMPOUND,
                compound_id=ctx["compounds"]["CMP-02"].id,
                quantity=D("1600"),
                expected_at=_dt(_shift_day(today, 2), 10),
                is_confirmed=False,
                location_id=locations["RAW-METAL"].id,
                supplier="پتروشیمی جم",
                notes="در راه؛ برای پوشش کمبود سفارش ORD-2503",
            ),
            MaterialReceipt(
                item_type=ItemType.RAW_MATERIAL,
                product_id=products["RM-ST12"].id,
                quantity=D("8000"),
                expected_at=_dt(_shift_day(today, -4), 9),
                is_confirmed=False,
                location_id=locations["RAW-METAL"].id,
                supplier="فولاد مبارکه",
                notes="تأخیر تأمین‌کننده؛ پیگیری خرید در جریان است",
            ),
        ]
    )

    session.add_all(
        [
            ImportBatch(
                file_name="orders-farwardin.xlsx",
                sheet_name="سفارشات",
                file_hash="sample-orders-committed",
                row_count=42,
                accepted_count=42,
                rejected_count=0,
                status=ImportStatus.COMMITTED,
                imported_by="کارشناس فروش",
            ),
            ImportBatch(
                file_name="orders-ordibehesht.xlsx",
                sheet_name="سفارشات",
                file_hash="sample-orders-validated",
                row_count=38,
                accepted_count=35,
                rejected_count=3,
                status=ImportStatus.VALIDATED,
                imported_by="کارشناس فروش",
                notes="در انتظار تأیید نهایی",
            ),
            ImportBatch(
                file_name="inventory-count.xlsx",
                sheet_name="شمارش",
                file_hash="sample-inventory-rejected",
                row_count=120,
                accepted_count=0,
                rejected_count=120,
                status=ImportStatus.REJECTED,
                imported_by="انباردار",
                error_report="ردیف ۴: کد قلم ناشناخته\nردیف ۱۹: مقدار منفی",
            ),
            ImportBatch(
                file_name="molds-update.xlsx",
                sheet_name="قالب‌ها",
                file_hash="sample-molds-pending",
                row_count=8,
                accepted_count=0,
                rejected_count=0,
                status=ImportStatus.PENDING,
                imported_by="تعمیرات",
            ),
        ]
    )

    calendar_rows: list[WorkCalendar] = []
    for offset in range(-30, 31):
        day = _shift_day(today, offset)
        is_working = _is_working_day(day)
        note = "تعطیل هفتگی" if not is_working else None
        if offset == 4:
            is_working = False
            note = "تعطیل رسمی (سالگرد)"
        elif offset == -6:
            is_working = False
            note = "تعطیل رسمی"
        calendar_rows.append(
            WorkCalendar(work_date=day, is_working_day=is_working, note=note)
        )
    session.add_all(calendar_rows)

    ctx.update({"locations": locations, "calendar": calendar_rows})
    session.flush()


# --------------------------------------------------------------------------- نیروی انسانی
def _seed_workforce(session: Session, ctx: dict) -> None:
    today: date = ctx["today"]
    rng: random.Random = ctx["rng"]

    shifts: dict[str, ShiftDefinition] = {}
    for code, name, start, end, break_minutes, group, operators, active in _SHIFTS:
        shift = ShiftDefinition(
            code=code,
            name=name,
            start_time=start,
            end_time=end,
            break_minutes=break_minutes,
            working_days="0,1,2,3,4,5,6" if active else "0,1,2,3,4",
            operators_count=operators,
            group_name=group,
            is_active=active,
        )
        session.add(shift)
        shifts[code] = shift
    session.flush()

    active_shifts = [shift for shift in shifts.values() if shift.is_active]
    for offset in range(-14, 15):
        day = _shift_day(today, offset)
        for shift in active_shifts:
            absent = 0
            available = shift.operators_count
            note = None
            if offset % 7 == 3 and shift.code in {"S-NIGHT", "S-12B"}:
                # نمونه کمبود نیرو در شیفت شب
                available = max(shift.operators_count - 2, 0)
                absent = 2
                note = "مرخصی هم‌زمان دو اپراتور"
            elif offset % 5 == 0 and shift.code == "S-MORNING":
                absent = 1
                available = shift.operators_count - 1
                note = "استعلاجی"
            if not _is_working_day(day):
                available = max(available - rng.randint(1, 3), 0)
                absent = shift.operators_count - available
                note = "تعطیل هفتگی و حضور حداقلی"
            session.add(
                OperatorAvailability(
                    work_date=day,
                    shift_id=shift.id,
                    available_count=available,
                    absent_count=absent,
                    note=note,
                )
            )

    ctx["shifts"] = shifts
    session.flush()


# --------------------------------------------------------------------------- تعمیرات
def _seed_maintenance(session: Session, ctx: dict) -> None:
    today: date = ctx["today"]
    machines: dict[str, Machine] = ctx["machines"]
    molds: dict[str, Mold] = ctx["molds"]
    products: dict[str, Product] = ctx["products"]

    session.add_all(
        [
            MaintenanceEvent(
                equipment_type=EquipmentType.MACHINE,
                machine_id=machines["P06"].id,
                kind=MaintenanceKind.UNPLANNED,
                status=MaintenanceStatus.OPEN,
                starts_at=_dt(_shift_day(today, -2), 9),
                estimated_end_at=_dt(_shift_day(today, 2), 17),
                reason="خرابی پمپ هیدرولیک",
                notes="قطعه یدکی سفارش داده شده؛ پرس از سرویس خارج است",
            ),
            MaintenanceEvent(
                equipment_type=EquipmentType.MACHINE,
                machine_id=machines["P04"].id,
                kind=MaintenanceKind.UNPLANNED,
                status=MaintenanceStatus.IN_PROGRESS,
                starts_at=_dt(_shift_day(today, -1), 14, 30),
                estimated_end_at=_dt(today, 20),
                reason="نشتی روغن و تعویض واشر",
            ),
            MaintenanceEvent(
                equipment_type=EquipmentType.MOLD,
                mold_id=molds["MT-103"].id,
                kind=MaintenanceKind.UNPLANNED,
                status=MaintenanceStatus.OPEN,
                starts_at=_dt(_shift_day(today, -3), 8),
                estimated_end_at=_dt(_shift_day(today, 5), 16),
                reason="شکستگی صفحه قالب",
                notes="تنها قالب سازگار محصول FG-1402 است",
            ),
            MaintenanceEvent(
                equipment_type=EquipmentType.MOLD,
                mold_id=molds["MT-104"].id,
                kind=MaintenanceKind.PLANNED,
                status=MaintenanceStatus.IN_PROGRESS,
                starts_at=_dt(_shift_day(today, -1), 7),
                estimated_end_at=_dt(_shift_day(today, 1), 19),
                reason="سرویس دوره‌ای ۵۰ هزار سیکل",
            ),
            MaintenanceEvent(
                equipment_type=EquipmentType.MACHINE,
                machine_id=machines["M-103"].id,
                kind=MaintenanceKind.PLANNED,
                status=MaintenanceStatus.OPEN,
                starts_at=_dt(_shift_day(today, 2), 8),
                estimated_end_at=_dt(_shift_day(today, 2), 16),
                reason="سرویس دوره‌ای گیوتین",
            ),
            MaintenanceEvent(
                equipment_type=EquipmentType.MACHINE,
                machine_id=machines["C-301"].id,
                kind=MaintenanceKind.SHORTAGE,
                status=MaintenanceStatus.DONE,
                starts_at=_dt(_shift_day(today, -5), 9),
                ends_at=_dt(_shift_day(today, -5), 13),
                reason="کمبود ابزار برش",
            ),
            MaintenanceEvent(
                equipment_type=EquipmentType.MOLD,
                mold_id=molds["MT-107"].id,
                kind=MaintenanceKind.PLANNED,
                status=MaintenanceStatus.CANCELLED,
                starts_at=_dt(_shift_day(today, 4), 8),
                estimated_end_at=_dt(_shift_day(today, 4), 12),
                reason="سرویس قالب دسته موتور",
                notes="به دلیل اولویت تولید به هفته آینده منتقل شد",
            ),
        ]
    )

    # ماتریس تعویض: چند قاعده پایه برای پرس‌ها
    setup_rows = [
        ("P01", "FG-1101", "FG-1101", "MT-101", "MT-101", "CMP-01", "CMP-01", SetupType.NONE, "0", True),
        ("P01", "FG-1101", "FG-1505", "MT-101", "MT-107", "CMP-01", "CMP-03", SetupType.FULL, "95", False),
        ("P01", "FG-1505", "FG-1101", "MT-107", "MT-101", "CMP-03", "CMP-01", SetupType.FULL, "95", False),
        ("P02", "FG-1101", "FG-1102", "MT-101", "MT-102", "CMP-01", "CMP-03", SetupType.MOLD_CHANGE, "70", False),
        ("P02", "FG-1102", "FG-1102", "MT-102", "MT-102", "CMP-03", "CMP-03", SetupType.NONE, "0", True),
        ("P02", "FG-1101", "FG-1101", "MT-101", "MT-101", "CMP-01", "CMP-01", SetupType.NONE, "0", True),
        ("P05", "FG-1102", "FG-1203", "MT-102", "MT-104", "CMP-03", "CMP-04", SetupType.FULL, "100", False),
        ("P05", "FG-1203", "FG-1610", "MT-104", "MT-108", "CMP-04", "CMP-06", SetupType.MOLD_CHANGE, "75", False),
        ("P07", "FG-1310", "FG-1310", "MT-105", "MT-105", "CMP-01", "CMP-01", SetupType.COMPOUND_CHANGE, "0", True),
        ("P03", "FG-1140", "FG-1101", "MT-103", "MT-101", "CMP-02", "CMP-01", SetupType.COMPOUND_CHANGE, "35", False),
    ]
    for (
        machine_code,
        from_product,
        to_product,
        from_mold,
        to_mold,
        from_compound,
        to_compound,
        setup_type,
        minutes,
        is_default,
    ) in setup_rows:
        session.add(
            SetupMatrix(
                machine_id=machines[machine_code].id,
                from_product_id=products[from_product].id,
                to_product_id=products[to_product].id,
                from_mold_id=molds[from_mold].id,
                to_mold_id=molds[to_mold].id,
                from_compound_id=ctx["compounds"][from_compound].id,
                to_compound_id=ctx["compounds"][to_compound].id,
                setup_type=setup_type,
                setup_minutes=D(minutes),
                is_default=is_default,
            )
        )

    # تعویض ابزار (TOOL_CHANGE) برای پوشش این نوع تعویض
    session.add(
        SetupMatrix(
            machine_id=machines["F-201"].id,
            setup_type=SetupType.TOOL_CHANGE,
            setup_minutes=D("20"),
            notes="تعویض قالب بسته‌بندی",
        )
    )

    # ماتریس تعویض پیش‌فرض برای پرس‌هایی که قاعده اختصاصی ندارند.
    for machine_code in ("P05", "P07", "P08"):
        session.add(
            SetupMatrix(
                machine_id=machines[machine_code].id,
                setup_type=SetupType.PRODUCT_CHANGE,
                setup_minutes=D("30"),
                is_default=True,
                notes="زمان پیش‌فرض تعویض محصول",
            )
        )

    session.flush()


# --------------------------------------------------------------------------- برنامه‌ریزی
def _seed_planning(session: Session, ctx: dict) -> None:
    today: date = ctx["today"]
    rng: random.Random = ctx["rng"]
    products: dict[str, Product] = ctx["products"]
    compounds: dict[str, Compound] = ctx["compounds"]
    machines: dict[str, Machine] = ctx["machines"]
    molds: dict[str, Mold] = ctx["molds"]
    lines: dict[str, ProductionLine] = ctx["lines"]
    stages: dict[str, ProcessStage] = ctx["stages"]
    route_operations: dict[tuple[str, str], RouteOperation] = ctx["route_operations"]
    capabilities: list[ProductionCapability] = ctx["capabilities"]

    plans: list[ProductionPlan] = []

    def add_plan(
        name: str,
        version: int,
        status: PlanStatus,
        start_offset: int,
        days: int,
        horizon: str = "custom",
        scope_line: str | None = None,
        based_on: ProductionPlan | None = None,
        solver: str = "optimal",
        scheduled: int = 0,
        unscheduled: int = 0,
        setup_minutes: int = 0,
        setup_count: int = 0,
        gap: str = "0.0",
    ) -> ProductionPlan:
        plan = ProductionPlan(
            name=name,
            version=version,
            status=status,
            horizon_type=horizon,
            period_start=_dt(_shift_day(today, start_offset), 6),
            period_end=_dt(_shift_day(today, start_offset + days), 22),
            frozen_until=_dt(today, 6) if status in {PlanStatus.IN_PROGRESS, PlanStatus.RELEASED} else None,
            scope_type="line" if scope_line else "full",
            scope_line_id=lines[scope_line].id if scope_line else None,
            solver_status=solver,
            objective_value=D("18450.75") if solver in {"optimal", "feasible"} else None,
            objective_gap=D(gap) if solver in {"optimal", "feasible"} else None,
            total_setup_minutes=setup_minutes,
            setup_count=setup_count,
            scheduled_count=scheduled,
            unscheduled_count=unscheduled,
            based_on_plan_id=based_on.id if based_on else None,
            approved_at=_dt(_shift_day(today, start_offset - 1), 9)
            if status in {PlanStatus.APPROVED, PlanStatus.RELEASED, PlanStatus.IN_PROGRESS}
            else None,
            approved_by="مدیر تولید" if status in {PlanStatus.APPROVED, PlanStatus.RELEASED} else None,
            is_demo=True,
        )
        session.add(plan)
        session.flush()
        plans.append(plan)
        return plan

    week_plan = add_plan(
        "برنامه تولید هفته جاری",
        1,
        PlanStatus.IN_PROGRESS,
        -2,
        7,
        horizon="weekly",
        solver="feasible",
        scheduled=96,
        unscheduled=4,
        setup_minutes=1240,
        setup_count=18,
        gap="0.012",
    )
    previous_plan = add_plan(
        "برنامه تولید هفته گذشته",
        1,
        PlanStatus.COMPLETED,
        -9,
        7,
        horizon="weekly",
        solver="optimal",
        scheduled=104,
        unscheduled=0,
        setup_minutes=1380,
        setup_count=20,
    )
    add_plan(
        "برنامه تولید هفته جاری",
        2,
        PlanStatus.DRAFT,
        -1,
        7,
        horizon="weekly",
        based_on=week_plan,
        solver="unknown",
        scheduled=88,
        unscheduled=6,
    )
    add_plan(
        "برنامه تولید هفته آینده",
        1,
        PlanStatus.APPROVED,
        5,
        7,
        horizon="weekly",
        solver="optimal",
        scheduled=110,
        unscheduled=0,
        setup_minutes=1105,
        setup_count=16,
    )
    add_plan(
        "برنامه ماهانه تولید",
        1,
        PlanStatus.PLANNED,
        -4,
        30,
        horizon="monthly",
        solver="unknown",
        scheduled=0,
        unscheduled=0,
    )
    add_plan(
        "برنامه ماهانه تولید",
        2,
        PlanStatus.RELEASED,
        -4,
        30,
        horizon="monthly",
        based_on=plans[-1],
        solver="feasible",
        scheduled=310,
        unscheduled=12,
        setup_minutes=4200,
        setup_count=62,
    )
    add_plan(
        "برنامه ماهانه تولید",
        3,
        PlanStatus.PARTIALLY_COMPLETED,
        -12,
        30,
        horizon="monthly",
        based_on=plans[-1],
        solver="feasible",
        scheduled=298,
        unscheduled=9,
    )
    add_plan(
        "برنامه خط پلیمر",
        1,
        PlanStatus.BLOCKED,
        -2,
        7,
        scope_line="POLYMER",
        solver="infeasible",
        scheduled=54,
        unscheduled=11,
        gap=None,
    )
    add_plan(
        "برنامه آزمایشی پرس ۳",
        1,
        PlanStatus.CANCELLED,
        -6,
        3,
        scope_line="POLYMER",
        solver="failed",
        scheduled=12,
        unscheduled=3,
    )

    orders = ctx["orders"]
    orders_by_product: dict[str, list[ProductionOrder]] = {}
    for order in orders.values():
        product_code = next(
            code for code, product in products.items() if product.id == order.product_id
        )
        orders_by_product.setdefault(product_code, []).append(order)

    # سفارش‌های فعال ابتدا، تا برنامه واقع‌گرایانه باشد.
    for order_list in orders_by_product.values():
        order_list.sort(key=lambda item: (item.status is not OrderStatus.ACTIVE, item.due_date or today))

    capabilities_by_machine: dict[str, list[ProductionCapability]] = {}
    for capability in capabilities:
        capabilities_by_machine.setdefault(str(capability.machine_id), []).append(capability)

    plan = week_plan
    ops: list[ScheduledOperation] = []
    now = datetime.now(UTC)
    order_cursor: dict[str, int] = {}

    def next_order(product_code: str) -> ProductionOrder | None:
        candidates = [
            order
            for order in orders_by_product.get(product_code, [])
            if order.status is OrderStatus.ACTIVE
        ]
        if not candidates:
            return None
        index = order_cursor.get(product_code, 0)
        order_cursor[product_code] = index + 1
        return candidates[index % len(candidates)]

    def add_operation(
        day: date,
        start_hour: int,
        duration_minutes: int,
        machine: Machine,
        stage: ProcessStage,
        product_code: str,
        status: OperationStatus,
        mold: Mold | None = None,
        compound: Compound | None = None,
        capability: ProductionCapability | None = None,
        setup_minutes: int = 0,
        route_operation: RouteOperation | None = None,
        quantity_override: int | None = None,
        start_offset_minutes: int = 0,
        notes: str | None = None,
    ) -> ScheduledOperation:
        start_at = _dt(day, start_hour) + timedelta(
            minutes=start_offset_minutes + rng.randint(0, 10)
        )
        end_at = start_at + timedelta(minutes=duration_minutes + setup_minutes)
        capacity = float(machine.capacity_per_hour or 190)
        quantity = quantity_override or int(capacity * duration_minutes / 60)
        produced = 0
        if status is OperationStatus.COMPLETED:
            # تولید واقعی کمی کمتر از برنامه است تا روند برنامه/واقعی اختلاف داشته باشد.
            produced = int(quantity * rng.uniform(0.93, 0.995))
        elif status is OperationStatus.IN_PROGRESS:
            produced = int(quantity * 0.55)
        order = next_order(product_code)
        operation = ScheduledOperation(
            plan_id=plan.id,
            order_id=order.id if order else None,
            product_id=products[product_code].id,
            route_operation_id=route_operation.id if route_operation else None,
            stage_id=stage.id,
            machine_id=machine.id,
            mold_id=mold.id if mold else None,
            compound_id=compound.id if compound else None,
            quantity=D(quantity),
            produced_quantity=D(produced),
            start_at=start_at,
            end_at=end_at,
            setup_minutes=setup_minutes,
            sequence=len(ops) + 1,
            status=status,
            is_locked=day < today,
            notes=notes,
        )
        session.add(operation)
        ops.append(operation)
        return operation

    press_machines = [
        machine
        for code, machine in machines.items()
        if code.startswith("P")
        and machine.machine_type is LineType.PRESS
        and machine.status in USABLE_MACHINE_STATUSES
    ]
    press_machines.sort(key=lambda item: item.code)

    line_stage = {
        "METAL": (lines["METAL"], stages["ST-METAL"]),
        "PREP": (lines["PREP"], stages["ST-PREP"]),
        "GLUE": (lines["GLUE"], stages["ST-GLUE"]),
        "FINISH": (lines["FINISH"], stages["ST-FINISH"]),
        "CNC": (lines["CNC"], stages["ST-CNC"]),
        "MACHINING": (lines["MACHINING"], stages["ST-MACHINE"]),
    }

    line_products = {
        "METAL": ["FG-1101", "FG-1102", "FG-1505"],
        "PREP": ["FG-1101", "FG-1310", "FG-1505"],
        "GLUE": ["FG-1101", "FG-1102"],
        "FINISH": ["FG-1101", "FG-1102", "FG-1203"],
        "CNC": ["FG-1140"],
        "MACHINING": ["FG-1402"],
    }

    day_offsets = list(range(-8, 6))
    for day_offset in day_offsets:
        day = _shift_day(today, day_offset)
        if not _is_working_day(day):
            continue

        def status_for(start_at: datetime, duration: int) -> OperationStatus:
            if day < today:
                return OperationStatus.COMPLETED
            if day == today:
                if start_at + timedelta(minutes=duration) <= now:
                    return OperationStatus.COMPLETED
                return OperationStatus.IN_PROGRESS if start_at <= now else OperationStatus.PLANNED
            return OperationStatus.RELEASED if day_offset <= 1 else OperationStatus.PLANNED

        # عملیات پرس‌ها در سه شیفت کاری، دو عملیات در هر شیفت
        for shift_hour in (6, 14, 22):
            for index, machine in enumerate(press_machines):
                machine_caps = capabilities_by_machine.get(str(machine.id), [])
                if not machine_caps:
                    continue
                capability = machine_caps[(day_offset + index + shift_hour) % len(machine_caps)]
                product_code = next(
                    code for code, product in products.items() if product.id == capability.product_id
                )
                mold = next(mold for mold in molds.values() if mold.id == capability.mold_id)
                compound = next(
                    compound
                    for compound in compounds.values()
                    if compound.id == capability.compound_id
                )
                route_version = 2 if product_code == "FG-1101" else 1
                for slot in range(2):
                    duration = rng.choice([150, 165, 180])
                    offset = slot * (duration + 15)
                    start_estimate = _dt(day, shift_hour) + timedelta(minutes=offset)
                    setup = 0
                    if slot == 0 and shift_hour == 6 and index > 0:
                        setup = rng.choice([25, 45, 70])
                    add_operation(
                        day=day,
                        start_hour=shift_hour,
                        duration_minutes=duration,
                        machine=machine,
                        stage=stages["ST-POLYMER"],
                        product_code=product_code,
                        status=status_for(start_estimate, duration),
                        mold=mold,
                        compound=compound,
                        capability=capability,
                        setup_minutes=setup,
                        route_operation=route_operations.get(
                            (f"{product_code}-v{route_version}", "ST-POLYMER")
                        ),
                        start_offset_minutes=offset,
                    )

        # هر خط میانی و پایانی: دو شیفت در روز
        for line_code, (line, stage) in line_stage.items():
            candidates = [
                machine
                for machine in machines.values()
                if machine.line_id == line.id and machine.status in USABLE_MACHINE_STATUSES
            ]
            if not candidates:
                continue
            machine = candidates[day_offset % len(candidates)]
            product_code = line_products[line_code][day_offset % len(line_products[line_code])]
            route_version = 2 if product_code == "FG-1101" else 1
            for shift_hour in (6, 14):
                duration = rng.choice([300, 330, 360])
                start_estimate = _dt(day, shift_hour)
                add_operation(
                    day=day,
                    start_hour=shift_hour,
                    duration_minutes=duration,
                    machine=machine,
                    stage=stage,
                    product_code=product_code,
                    status=status_for(start_estimate, duration),
                    route_operation=route_operations.get(
                        (f"{product_code}-v{route_version}", stage.code)
                    ),
                )

    # چند عملیات با حالت‌های خاص تا همه وضعیت‌ها پوشش داده شود.
    add_operation(
        day=_shift_day(today, 1),
        start_hour=6,
        duration_minutes=240,
        machine=machines["P03"],
        stage=stages["ST-POLYMER"],
        product_code="FG-1402",
        status=OperationStatus.BLOCKED,
        mold=molds["MT-106"],
        compound=compounds["CMP-05"],
        notes="قالب MT-106 غیرفعال و پرس P06 خراب است",
    )
    add_operation(
        day=_shift_day(today, 2),
        start_hour=14,
        duration_minutes=180,
        machine=machines["P05"],
        stage=stages["ST-POLYMER"],
        product_code="FG-1203",
        status=OperationStatus.PAUSED,
        mold=molds["MT-104"],
        compound=compounds["CMP-04"],
        notes="توقف به دلیل سرویس قالب",
    )
    add_operation(
        day=_shift_day(today, 3),
        start_hour=6,
        duration_minutes=180,
        machine=machines["P07"],
        stage=stages["ST-POLYMER"],
        product_code="FG-1310",
        status=OperationStatus.CANCELLED,
        mold=molds["MT-105"],
        compound=compounds["CMP-01"],
        notes="سفارش مشتری لغو شد",
    )

    # پوشش قطعی دو حالت وابسته به زمان: «ابلاغ‌شده» و «در حال اجرا».
    # این دو عملیات عمداً مستقل از ساعت اجرای اسکریپت ساخته می‌شوند تا داده نمونه
    # در هر ساعت شبانه‌روز همه وضعیت‌های عملیات را داشته باشد.
    released_day = _shift_day(today, 1)
    while not _is_working_day(released_day):
        released_day = _shift_day(released_day, 1)

    add_operation(
        day=released_day,
        start_hour=6,
        duration_minutes=180,
        machine=machines["P01"],
        stage=stages["ST-POLYMER"],
        product_code="FG-1101",
        status=OperationStatus.RELEASED,
        mold=molds["MT-101"],
        compound=compounds["CMP-01"],
        notes="برنامه ابلاغ‌شده روز کاری بعد",
    )
    add_operation(
        day=today,
        start_hour=max(now.hour - 1, 0),
        duration_minutes=240,
        machine=machines["P02"],
        stage=stages["ST-POLYMER"],
        product_code="FG-1102",
        status=OperationStatus.IN_PROGRESS,
        mold=molds["MT-102"],
        compound=compounds["CMP-03"],
        notes="در حال اجرا در شیفت جاری",
    )

    session.flush()

    # رویداد تعویض برای عملیات‌های دارای زمان تنظیم
    setup_events = 0
    for operation in ops:
        if operation.setup_minutes and setup_events < 14:
            setup_events += 1
            session.add(
                SetupEvent(
                    plan_id=plan.id,
                    machine_id=operation.machine_id,
                    scheduled_operation_id=operation.id,
                    to_product_id=operation.product_id,
                    to_mold_id=operation.mold_id,
                    setup_type=SetupType.MOLD_CHANGE.value
                    if operation.setup_minutes >= 60
                    else SetupType.PRODUCT_CHANGE.value,
                    minutes=operation.setup_minutes,
                    starts_at=operation.start_at - timedelta(minutes=operation.setup_minutes),
                    ends_at=operation.start_at,
                )
            )

    session.add_all(
        [
            PlanningJob(
                plan_id=week_plan.id,
                status=PlanningJobStatus.OPTIMAL,
                requested_by="برنامه‌ریز تولید",
                started_at=_dt(_shift_day(today, -2), 7),
                finished_at=_dt(_shift_day(today, -2), 7, 3),
                duration_seconds=D("184.50"),
                solver_status="OPTIMAL",
                objective_value=D("18450.75"),
                objective_gap=D("0.000"),
                scheduled_count=96,
                unscheduled_count=4,
                time_limit_seconds=180,
                message="برنامه با کمترین زمان تعویض ساخته شد",
            ),
            PlanningJob(
                plan_id=week_plan.id,
                status=PlanningJobStatus.FEASIBLE,
                requested_by="برنامه‌ریز تولید",
                started_at=_dt(_shift_day(today, -1), 9),
                finished_at=_dt(_shift_day(today, -1), 9, 4),
                duration_seconds=D("241.20"),
                solver_status="FEASIBLE",
                objective_value=D("19120.00"),
                objective_gap=D("0.012"),
                scheduled_count=92,
                unscheduled_count=8,
                time_limit_seconds=180,
                message="به سقف زمانی رسید؛ جواب شدنی برگردانده شد",
            ),
            PlanningJob(
                plan_id=plans[7].id,
                status=PlanningJobStatus.INFEASIBLE,
                requested_by="برنامه‌ریز تولید",
                started_at=_dt(_shift_day(today, -2), 11),
                finished_at=_dt(_shift_day(today, -2), 11, 2),
                duration_seconds=D("118.00"),
                solver_status="INFEASIBLE",
                scheduled_count=54,
                unscheduled_count=11,
                time_limit_seconds=120,
                message="ظرفیت پرس‌های فعال برای پوشش سفارش‌های معوق کافی نیست",
                diagnostics='{"conflicts": ["P06", "MT-103"], "shortage_hours": 42}',
            ),
            PlanningJob(
                plan_id=plans[8].id,
                status=PlanningJobStatus.FAILED,
                requested_by="کاربر آزمایشی",
                started_at=_dt(_shift_day(today, -6), 10),
                finished_at=_dt(_shift_day(today, -6), 10, 1),
                duration_seconds=D("12.40"),
                solver_status="ERROR",
                message="پارامترهای ورودی نامعتبر بود",
            ),
            PlanningJob(
                status=PlanningJobStatus.RUNNING,
                requested_by="برنامه‌ریز تولید",
                started_at=now - timedelta(minutes=2),
                time_limit_seconds=300,
                message="در حال ساخت برنامه هفته آینده",
            ),
            PlanningJob(
                plan_id=previous_plan.id,
                status=PlanningJobStatus.CANCELLED,
                requested_by="برنامه‌ریز تولید",
                started_at=_dt(_shift_day(today, -3), 8),
                finished_at=_dt(_shift_day(today, -3), 8, 1),
                message="کاربر اجرای مجدد را لغو کرد",
            ),
            PlanningJob(
                status=PlanningJobStatus.PENDING,
                requested_by="مدیر تولید",
                time_limit_seconds=240,
                message="در انتظار اجرا در صف Celery",
            ),
            PlanningJob(
                status=PlanningJobStatus.UNKNOWN,
                requested_by="برنامه‌ریز تولید",
                time_limit_seconds=180,
                message="نتیجه حل‌گر نامشخص است؛ نیاز به بازبینی دارد",
            ),
        ]
    )

    ctx.update({"plans": plans, "plan": plan, "ops": ops})
    session.flush()


# --------------------------------------------------------------------------- اجرا و کیفیت
def _seed_execution(session: Session, ctx: dict) -> None:
    rng: random.Random = ctx["rng"]
    ops: list[ScheduledOperation] = ctx["ops"]
    plans: list[ProductionPlan] = ctx["plans"]
    shifts = ctx["shifts"]
    locations = ctx["locations"]
    products: dict[str, Product] = ctx["products"]

    now = datetime.now(UTC)
    actuals: list[ProductionActual] = []
    downtime_reasons = [None, None, None, "تعویض قالب", "کمبود کامپاند", "قطعی برق"]

    for index, operation in enumerate(ops):
        if operation.status not in {OperationStatus.COMPLETED, OperationStatus.IN_PROGRESS}:
            continue
        if operation.start_at > now:
            continue
        good = float(operation.produced_quantity or 0)
        if good <= 0:
            continue
        scrap = round(good * rng.uniform(0.012, 0.045))
        ended_at = operation.end_at if operation.status is OperationStatus.COMPLETED else now
        product = next(
            product for product in products.values() if product.id == operation.product_id
        )
        uses_compound = operation.compound_id is not None
        actual = ProductionActual(
            scheduled_operation_id=operation.id,
            order_id=operation.order_id,
            product_id=operation.product_id,
            machine_id=operation.machine_id,
            mold_id=operation.mold_id,
            started_at=operation.start_at + timedelta(minutes=operation.setup_minutes),
            ended_at=ended_at,
            good_quantity=D(str(good)),
            scrap_quantity=D(scrap),
            compound_used_quantity=D(str(round(good * 0.11, 3))) if uses_compound else D("0"),
            material_used_quantity=D(str(round(good * 1.02, 3))),
            operator_name=OPERATOR_NAMES[index % len(OPERATOR_NAMES)],
            shift_id=shifts[
                "S-MORNING"
                if operation.start_at.hour < 14
                else "S-EVENING"
                if operation.start_at.hour < 22
                else "S-NIGHT"
            ].id,
            downtime_reason=downtime_reasons[(index + operation.start_at.hour) % len(downtime_reasons)],
            recorded_by="سرشیفت",
            notes=f"ثبت نمونه برای {product.code}",
        )
        session.add(actual)
        actuals.append(actual)
    session.flush()

    # ضایعات با دلیل‌های مختلف
    scrap_reasons = [
        "پلیسه اضافه (فلاش)",
        "حباب هوا در قطعه",
        "عدم تطابق ابعادی",
        "ایراد سطحی قالب",
        "ضایعات راه‌اندازی",
    ]
    for index, actual in enumerate(actuals[:14]):
        session.add(
            ScrapRecord(
                production_actual_id=actual.id,
                product_id=actual.product_id,
                stage_id=ops[index].stage_id if index < len(ops) else None,
                quantity=actual.scrap_quantity if actual.scrap_quantity > 0 else D("3"),
                reason=scrap_reasons[index % len(scrap_reasons)],
                shift_id=actual.shift_id,
                notes="ثبت نمونه ضایعات",
            )
        )

    # بازرسی کیفیت با حالت‌های تأیید، رد و دوباره‌کاری
    inspection_rows = [
        (0, "accepted", True, False),
        (2, "rejected", True, True),
        (4, "accepted", True, False),
        (6, "rejected", False, False),
        (8, "accepted", True, False),
        (10, "rejected", True, False),
        (12, "accepted", True, True),
        (14, "accepted", True, False),
    ]
    for actual_index, result, rework_possible, rework_done in inspection_rows:
        if actual_index >= len(actuals):
            continue
        actual = actuals[actual_index]
        inspected = float(actual.good_quantity) + float(actual.scrap_quantity)
        rejected = float(actual.scrap_quantity)
        approved = max(inspected - rejected, 0)
        session.add(
            QualityInspection(
                production_actual_id=actual.id,
                product_id=actual.product_id,
                inspected_at=actual.ended_at or actual.started_at,
                inspected_quantity=D(str(inspected)),
                approved_quantity=D(str(round(approved, 3))),
                rejected_quantity=D(str(round(rejected, 3))),
                reject_reason=None if result == "accepted" else scrap_reasons[actual_index % len(scrap_reasons)],
                rework_possible=rework_possible,
                rework_done=rework_done,
                hold_location_id=locations["QC-HOLD"].id if result == "rejected" else None,
                inspected_by="کارشناس کیفیت",
                notes="نمونه بازرسی ورودی/خروجی",
            )
        )

    # گردش موجودی ناشی از تولید واقعی
    for actual in actuals[:10]:
        session.add(
            InventoryTransaction(
                transaction_type=TransactionType.PRODUCTION,
                item_type=ItemType.PRODUCT,
                product_id=actual.product_id,
                quantity=actual.good_quantity,
                to_location_id=locations["FG-WH"].id,
                occurred_at=actual.ended_at or actual.started_at,
                plan_id=plans[0].id,
                order_id=actual.order_id,
                reference=f"PRD-{str(actual.id)[:8]}",
                recorded_by="سرشیفت",
            )
        )

    ctx["actuals"] = actuals
    session.flush()


# --------------------------------------------------------------------------- سیستم
def _seed_system(session: Session, ctx: dict) -> None:
    today: date = ctx["today"]

    users = [
        ("admin", "مدیر سیستم", UserRole.ADMIN),
        ("manager", "مدیر تولید", UserRole.PRODUCTION_MANAGER),
        ("planner", "برنامه‌ریز تولید", UserRole.PRODUCTION_PLANNER),
        ("warehouse", "انباردار", UserRole.WAREHOUSE_OPERATOR),
        ("maintenance", "کارشناس تعمیرات", UserRole.MAINTENANCE_OPERATOR),
        ("quality", "کارشناس کیفیت", UserRole.QUALITY_CONTROL),
        ("operator", "اپراتور تولید", UserRole.PRODUCTION_OPERATOR),
        ("viewer", "کاربر گزارش‌گیر", UserRole.READ_ONLY),
    ]
    for username, full_name, role in users:
        session.add(
            User(
                username=username,
                full_name=full_name,
                role=role,
                is_active=username != "viewer",
                last_login_at=_dt(today, 7, 45) if role is UserRole.PRODUCTION_PLANNER else None,
            )
        )

    settings_rows = [
        ("timezone", "Asia/Tehran", "general", "منطقه زمانی نمایش"),
        ("working_days", [0, 1, 2, 3, 4, 6], "planning", "روزهای کاری هفته (0=دوشنبه)"),
        ("shift_hours", 8, "planning", "طول شیفت پایه"),
        ("planning_horizon_days", 28, "planning", "افق پیش‌فرض برنامه‌ریزی"),
        ("frozen_horizon_hours", 24, "planning", "بازه قفل‌شده برنامه"),
        ("solver_time_limit_seconds", 180, "planning", "سقف زمان حل‌گر"),
        ("oee_target", 70, "kpi", "هدف OEE"),
        ("scrap_target_percent", 2, "kpi", "هدف نرخ ضایعات"),
        ("safety_stock_days", 3, "inventory", "موجودی ایمنی بر حسب روز"),
        ("week_start", "saturday", "general", "اول هفته کاری"),
    ]
    for key, value, group, description in settings_rows:
        session.add(
            AppSetting(
                key=key,
                value=value,
                group=group,
                description=description,
                updated_by="admin",
            )
        )

    audit_rows = [
        ("ProductionOrder", "update", "planner", {"field": "due_date"}, -2),
        ("ProductionPlan", "approve", "manager", {"version": 1}, -2),
        ("ScheduledOperation", "reschedule", "planner", {"count": 12}, -1),
        ("InventoryBalance", "adjust", "warehouse", {"product": "FG-1102", "delta": 75}, 0),
        ("MaintenanceEvent", "create", "maintenance", {"machine": "P06"}, -2),
        ("QualityInspection", "reject", "quality", {"rework_possible": True}, -1),
    ]
    for entity, action, actor, payload, offset in audit_rows:
        session.add(
            AuditLog(
                entity=entity,
                action=action,
                payload=payload,
                actor=actor,
                actor_role=actor,
                occurred_at=_dt(_shift_day(today, offset), 10, 20),
                note="رویداد نمونه",
            )
        )

    session.flush()


# --------------------------------------------------------------------------- سفارش‌ها
def _seed_orders(session: Session, ctx: dict) -> None:
    today: date = ctx["today"]
    products: dict[str, Product] = ctx["products"]
    orders: dict[str, ProductionOrder] = {}

    for order_code, product_code, quantity, priority, status, customer, due_offset, month_offset in _ORDERS:
        due = _shift_day(today, due_offset)
        month_anchor = _shift_day(today, month_offset * 30)
        order = ProductionOrder(
            order_code=order_code,
            product_id=products[product_code].id,
            quantity=D(quantity),
            order_month=date(month_anchor.year, month_anchor.month, 1),
            order_date=_shift_day(due, -25),
            due_date=due,
            priority=priority,
            status=status,
            customer=customer,
            is_demo=True,
            notes="داده نمونه" if status is not OrderStatus.ACTIVE else None,
        )
        session.add(order)
        orders[order_code] = order
    session.flush()

    # سفارش چندقلمی برای پوشش ProductionOrderItem
    multi = orders["ORD-2509"]
    for product_code, quantity in (("FG-1101", 60000), ("FG-1102", 30000), ("FG-1140", 20000)):
        session.add(
            ProductionOrderItem(
                order_id=multi.id,
                product_id=products[product_code].id,
                quantity=D(quantity),
                due_date=multi.due_date,
                notes="ردیف سفارش چندقلمی",
            )
        )

    change_rows = [
        ("ORD-2501", "quantity", "40000", "42000", "planner", "افزایش سفارش مشتری"),
        ("ORD-2501", "due_date", "-", str(orders["ORD-2501"].due_date), "planner", "تمدید مهلت"),
        ("ORD-2503", "priority", "normal", "normal", "manager", "بازبینی اولویت"),
        ("ORD-2506", "due_date", "-", str(orders["ORD-2506"].due_date), "planner", "تغییر مهلت"),
        ("ORD-2497", "status", "active", "cancelled", "manager", "لغو توسط مشتری"),
        ("ORD-2509", "quantity", "20000", "22000", "planner", "افزایش سفارش"),
    ]
    for order_code, field_name, old_value, new_value, actor, note in change_rows:
        session.add(
            OrderChangeLog(
                order_id=orders[order_code].id,
                field_name=field_name,
                old_value=old_value,
                new_value=new_value,
                changed_by=actor,
                note=note,
            )
        )

    ctx["orders"] = orders
    session.flush()


# --------------------------------------------------------------------------- اجرا
def seed() -> dict[str, int]:
    """پاک‌سازی و درج کامل داده نمونه؛ خروجی: تعداد ردیف هر جدول."""
    today = datetime.now(UTC).date()
    rng = random.Random(f"pps-sample-{today.isoformat()}")

    real = count_real_rows()
    if real:
        raise RuntimeError(
            f"در پایگاه داده {real} رکورد واقعی ثبت شده است؛ داده نمونه با داده واقعی مخلوط نمی‌شود. "
            "برای بارگذاری نمونه، ابتدا داده واقعی را از همان صفحه‌ها حذف کنید."
        )

    removed = purge(force=True)
    if removed:
        print(f"داده قبلی پاک شد ({removed} ردیف).")

    ctx: dict = {"today": today, "rng": rng}

    with SessionLocal() as session:
        _seed_catalog(session, ctx)
        _seed_routing(session, ctx)
        _seed_orders(session, ctx)
        _seed_inventory(session, ctx)
        _seed_workforce(session, ctx)
        _seed_maintenance(session, ctx)
        _seed_planning(session, ctx)
        _seed_execution(session, ctx)
        _seed_system(session, ctx)
        session.commit()
        counts = _count_rows(session)

    return counts


def _print_counts(counts: dict[str, int]) -> None:
    width = max(len(name) for name in counts)
    print("\nجدول".ljust(width + 2) + "تعداد ردیف")
    print("-" * (width + 14))
    for name, count in counts.items():
        print(f"{name.ljust(width)}  {count:>6}")
    print("-" * (width + 14))
    print(f"{'جمع'.ljust(width)}  {sum(counts.values()):>6}")


def main() -> None:
    parser = argparse.ArgumentParser(description="مدیریت داده نمونه سامانه برنامه‌ریزی تولید")
    parser.add_argument("--purge", action="store_true", help="حذف کامل داده نمونه")
    parser.add_argument("--check", action="store_true", help="نمایش تعداد ردیف هر جدول")
    parser.add_argument(
        "--force",
        action="store_true",
        help="اجرا حتی وقتی SAMPLE_DATA غیرفعال است (هرگز در production)",
    )
    args = parser.parse_args()

    if settings.is_production:
        raise SystemExit(
            "اجرای اسکریپت داده نمونه در محیط production ممنوع است. "
            "برای نمایش، APP_ENV را development بگذارید."
        )
    if not (settings.sample_data or settings.demo_mode or args.force):
        raise SystemExit(
            "SAMPLE_DATA غیرفعال است. برای درج داده نمونه SAMPLE_DATA=true کنید یا --force بدهید."
        )

    if args.check:
        with SessionLocal() as session:
            _print_counts(_count_rows(session))
        return

    if args.purge:
        try:
            removed = purge(force=args.force)
        except RuntimeError as error:
            raise SystemExit(str(error)) from error
        print(f"داده نمونه حذف شد ({removed} ردیف).")
        return

    counts = seed()
    print("داده نمونه با موفقیت درج شد.")
    _print_counts(counts)
    print("\nبرای دیدن داشبورد با این داده‌ها: DEMO_MODE=false")


if __name__ == "__main__":
    main()
