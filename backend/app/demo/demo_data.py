"""داده آزمایشی داشبورد.

این داده‌ها هیچ ارتباطی با داده واقعی کارخانه ندارند و همیشه با پرچم is_demo=true
برگردانده می‌شوند. برای پاک‌سازی کامل، DEMO_MODE را غیرفعال کنید.
"""

import random
from datetime import date, datetime, time, timedelta, timezone

from app.schemas.dashboard import (
    AlertItem,
    CapacitySummary,
    DashboardOverview,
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

DEMO_LINES = [
    ("METAL", "خط فلز", 26000),
    ("PREP", "خط آماده‌سازی", 21000),
    ("GLUE", "خط چسب", 17500),
    ("POLYMER", "خط پلیمر", 15200),
    ("FINISH", "خط تکمیل", 13800),
]

DEMO_PRESSES = [
    ("P01", "پرس ۱", "running"),
    ("P02", "پرس ۲", "running"),
    ("P03", "پرس ۳", "ready"),
    ("P04", "پرس ۴", "repairing"),
    ("P05", "پرس ۵", "running"),
    ("P06", "پرس ۶", "broken"),
    ("P07", "پرس ۷", "running"),
    ("P08", "پرس ۸", "ready"),
]

DEMO_PRODUCTS = [
    ("FG-1101", "بوش طبق خودرو", 18400),
    ("FG-1102", "واشر درب موتور", 15200),
    ("FG-1140", "بوش کمک‌فنر", 12800),
    ("FG-1203", "لاستیک پایدارکننده", 9600),
    ("FG-1310", "درپوش گردگیر", 7400),
    ("FG-1402", "بوش متعادل‌کننده", 5200),
]

DEMO_LOCATIONS = [
    ("RAW-METAL", "انبار مواد اولیه فلزی", 41200),
    ("WIP-METAL", "انبار میانی فلز", 28600),
    ("WIP-PREP", "انبار میانی آماده‌سازی", 19400),
    ("WIP-GLUE", "انبار میانی چسب", 11200),
    ("WIP-QC", "انبار میانی تکمیل", 8300),
    ("FG-WH", "انبار محصول", 14600),
]

DEMO_COMPOUNDS = [
    ("CMP-01", "کامپاند EPDM 70", 12400, 6000, "kg"),
    ("CMP-02", "کامپاند NBR 60", 3100, 4000, "kg"),
    ("CMP-03", "کامپاند NR/SBR", 8600, 3500, "kg"),
    ("CMP-04", "کامپاند CR ضدآب", 1750, 2000, "kg"),
    ("CMP-05", "کامپاند سیلیکون", 640, 800, "kg"),
]

_DEMO_ORDERS = [
    ("ORD-2401", "FG-1101", "بوش طبق خودرو", 42000, 33600, "urgent", "active", 6),
    ("ORD-2402", "FG-1102", "واشر درب موتور", 35000, 28900, "important", "active", 4),
    ("ORD-2403", "FG-1140", "بوش کمک‌فنر", 28000, 31200, "normal", "active", 2),
    ("ORD-2404", "FG-1203", "لاستیک پایدارکننده", 24000, 15800, "important", "active", 3),
    ("ORD-2405", "FG-1310", "درپوش گردگیر", 18000, 15600, "normal", "active", 5),
    ("ORD-2406", "FG-1402", "بوش متعادل‌کننده", 12000, 4900, "urgent", "active", 1),
    ("ORD-2400", "FG-1101", "بوش طبق خودرو", 30000, 30000, "normal", "completed", 0),
    ("ORD-2410", "FG-1102", "واشر درب موتور", 9000, 2100, "important", "active", 9),
]

_DEMO_ALERTS = [
    (
        "critical",
        "MOLD_BROKEN",
        "قالب MT-204 خراب است",
        "تمام قالب‌های سازگار با محصول FG-1402 در وضعیت تعمیر هستند؛ تولید این سفارش تا آماده‌سازی قالب آغاز نمی‌شود.",
        "FG-1402",
    ),
    (
        "critical",
        "MATERIAL_SHORTAGE",
        "کمبود کامپاند NBR 60",
        "موجودی ۳٫۱ تن در برابر حداقل ۴ تن؛ برای پوشش برنامه هفته آینده ۱٫۶ تن کمبود وجود دارد.",
        "CMP-02",
    ),
    (
        "warning",
        "PRESS_DOWN",
        "پرس ۶ از سرویس خارج است",
        "ظرفیت پرس‌های فعال از ۸ به ۶ کاهش یافته و زمان تحویل سفارش ORD-2404 یک روز عقب افتاده است.",
        "P06",
    ),
    (
        "warning",
        "WIP_CAPACITY",
        "ظرفیت انبار میانی آماده‌سازی نزدیک به حد اشباع",
        "۷۴٪ ظرفیت انبار میانی آماده‌سازی پر است؛ ادامه تولید خط چسب نیازمند تخلیه است.",
        "WIP-PREP",
    ),
    (
        "warning",
        "OPERATOR_SHORTAGE",
        "کمبود اپراتور در شیفت شب",
        "برای شیفت شب ۹ پرس برنامه‌ریزی شده اما فقط ۷ اپراتور در دسترس است.",
        "SHIFT-NIGHT",
    ),
    (
        "info",
        "DELAY_RISK",
        "ریسک تأخیر سفارش ORD-2410",
        "با روند فعلی، تحویل سفارش ۲ روز دیرتر از موعد انجام می‌شود.",
        "ORD-2410",
    ),
]

DEMO_SHIFTS = [
    ("morning", "شیفت صبح"),
    ("evening", "شیفت عصر"),
    ("night", "شیفت شب"),
    ("12h-a", "شیفت ۱۲ ساعته اول"),
    ("12h-b", "شیفت ۱۲ ساعته دوم"),
]

def _round(value: float, digits: int = 0) -> float:
    return round(value, digits)


def build_demo_overview(
    period_start: date,
    period_end: date,
    line_code: str | None = None,
    machine_code: str | None = None,
    shift: str | None = None,
) -> DashboardOverview:
    """ساخت خروجی داشبورد آزمایشی. خروجی برای هر بازه زمانی پایدار (deterministic) است."""
    rng = random.Random(f"pps-demo-{period_start.isoformat()}-{period_end.isoformat()}")
    days = max((period_end - period_start).days + 1, 1)

    # --- روند تولید: برنامه در برابر واقعی ---
    categories: list[str] = []
    planned_values: list[float] = []
    actual_values: list[float] = []
    for offset in range(min(days, 14)):
        day = period_start + timedelta(days=offset)
        categories.append(day.isoformat())
        base = 17200 + rng.randint(-900, 1200)
        planned_values.append(float(base))
        actual_values.append(float(round(base * rng.uniform(0.86, 1.02))))

    planned_total = sum(planned_values)
    actual_total = sum(actual_values)
    achievement = (actual_total / planned_total * 100) if planned_total else 0.0

    # --- خطوط ---
    lines: list[LineProduction] = []
    for code, name, capacity in DEMO_LINES:
        if line_code and code != line_code:
            continue
        planned = float(capacity * days * 0.92)
        actual = float(planned * rng.uniform(0.82, 1.0))
        lines.append(
            LineProduction(
                line_code=code,
                line_name=name,
                planned=_round(planned),
                actual=_round(actual),
                utilization_percent=_round(actual / (capacity * days) * 100, 1),
            )
        )

    # --- سهم محصولات ---
    product_total = sum(item[2] for item in DEMO_PRODUCTS)
    product_mix = [
        ProductMix(
            product_code=code,
            product_name=name,
            quantity=float(quantity),
            share_percent=_round(quantity / product_total * 100, 1),
        )
        for code, name, quantity in DEMO_PRODUCTS
    ]

    # --- بهره‌برداری پرس‌ها ---
    machine_rows: list[MachineUtilization] = []
    for code, name, status in DEMO_PRESSES:
        if machine_code and code != machine_code:
            continue
        if status in {"ready", "running"}:
            utilization = rng.uniform(58, 92)
            production = utilization * 190
        else:
            utilization = 0.0
            production = 0.0
        machine_rows.append(
            MachineUtilization(
                machine_code=code,
                machine_name=name,
                status=status,
                utilization_percent=_round(utilization, 1),
                production_quantity=_round(production),
                setup_count=rng.randint(1, 5) if status in {"ready", "running"} else 0,
                downtime_hours=_round(rng.uniform(0, 3), 1) if status == "running" else 12.0,
            )
        )

    # --- Heatmap بهره‌برداری در ساعات شیفت ---
    x_labels = [f"{hour:02d}" for hour in range(7, 20)]
    y_labels = [name for _, name, _ in DEMO_PRESSES if not machine_code or _ == machine_code]
    heatmap_data: list[list[int | float]] = []
    for y_index, y_label in enumerate(y_labels):
        status = next(
            (status for code, name, status in DEMO_PRESSES if name == y_label), "ready"
        )
        for x_index in range(len(x_labels)):
            if status in {"broken", "repairing"}:
                value = 0
            else:
                value = rng.randint(40, 100) if 2 <= x_index <= 10 else rng.randint(5, 35)
            heatmap_data.append([x_index, y_index, value])

    # --- موجودی ---
    inventory = [
        InventoryRow(
            location_code=code,
            location_name=name,
            item_label="قطعات نیمه‌ساخته",
            quantity=float(quantity),
            capacity=float(round(quantity * 1.35)),
            available=float(round(quantity * 0.72)),
            reserved=float(round(quantity * 0.18)),
            in_transit=float(round(quantity * 0.06)),
            uom="عدد",
        )
        for code, name, quantity in DEMO_LOCATIONS
    ]

    # --- مواد اولیه ---
    materials = [
        MaterialRow(
            code=code,
            name=name,
            on_hand=float(on_hand),
            min_stock=float(min_stock),
            uom=uom,
            shortage=float(max(min_stock - on_hand, 0)),
            days_of_cover=_round(on_hand / max(min_stock / 20, 1), 1),
        )
        for code, name, on_hand, min_stock, uom in DEMO_COMPOUNDS
    ]

    # --- سفارشات ---
    orders: list[OrderRow] = []
    for order_code, product_code, product_name, quantity, produced, priority, status, delay in _DEMO_ORDERS:
        orders.append(
            OrderRow(
                order_code=order_code,
                product_code=product_code,
                product_name=product_name,
                quantity=float(quantity),
                produced=float(produced),
                remaining=float(max(quantity - produced, 0)),
                due_date=period_end + timedelta(days=rng.randint(-3, 12)),
                priority=priority,
                status=status,
                delay_days=delay,
            )
        )

    alerts = [
        AlertItem(
            severity=severity,
            code=code,
            title=title,
            message=message,
            entity_label=entity,
            occurred_at=datetime.combine(period_end, time(9, 30), tzinfo=timezone.utc)
            - timedelta(hours=index * 3),
        )
        for index, (severity, code, title, message, entity) in enumerate(_DEMO_ALERTS)
    ]

    shortage_count = sum(1 for material in materials if material.shortage > 0)
    machines_summary = MachineSummary(
        total=len(DEMO_PRESSES),
        available=sum(1 for _, _, status in DEMO_PRESSES if status in {"ready", "running"}),
        running=sum(1 for _, _, status in DEMO_PRESSES if status == "running"),
        broken=sum(1 for _, _, status in DEMO_PRESSES if status == "broken"),
        repairing=sum(1 for _, _, status in DEMO_PRESSES if status == "repairing"),
        reserved=sum(1 for _, _, status in DEMO_PRESSES if status == "reserved"),
    )

    shift_hours_total = machines_summary.total * 12 * days
    reserved_hours = sum(machine.utilization_percent / 100 * 12 * days for machine in machine_rows)
    capacity = CapacitySummary(
        nominal_hours=_round(shift_hours_total),
        available_hours=_round(machines_summary.available * 12 * days),
        reserved_hours=_round(reserved_hours),
        free_hours=_round(max(machines_summary.available * 12 * days - reserved_hours, 0)),
        utilization_percent=_round(
            reserved_hours / max(machines_summary.available * 12 * days, 1) * 100, 1
        ),
    )

    availability = _round(rng.uniform(84, 91), 1)
    performance = _round(rng.uniform(76, 84), 1)
    quality = _round(rng.uniform(94, 97.5), 1)
    oee = OeeBreakdown(
        availability=availability,
        performance=performance,
        quality=quality,
        oee=_round(availability * performance * quality / 10000, 1),
    )

    kpis = [
        Kpi(
            key="production_today",
            label="تولید امروز",
            value=float(actual_values[-1]) if actual_values else 0.0,
            unit="عدد",
            target=float(planned_values[-1]) if planned_values else None,
            delta_percent=_round(rng.uniform(-4.5, 6.5), 1),
            trend="up",
            tone="positive",
        ),
        Kpi(
            key="production_achievement",
            label="تحقق برنامه تولید",
            value=_round(achievement, 1),
            unit="%",
            target=100.0,
            delta_percent=_round(achievement - 100, 1),
            trend="down" if achievement < 100 else "up",
            tone="negative" if achievement < 95 else "positive",
        ),
        Kpi(
            key="monthly_production",
            label="تولید ماهانه",
            value=412600.0,
            unit="عدد",
            target=480000.0,
            delta_percent=4.2,
            trend="up",
            tone="positive",
        ),
        Kpi(
            key="open_orders",
            label="سفارشات باز",
            value=float(sum(1 for order in orders if order.status == "active")),
            unit="سفارش",
            trend="flat",
            tone="neutral",
        ),
        Kpi(
            key="overdue_orders",
            label="سفارشات معوق",
            value=float(sum(1 for order in orders if order.delay_days > 0 and order.remaining > 0)),
            unit="سفارش",
            delta_percent=12.5,
            trend="up",
            tone="negative",
        ),
        Kpi(
            key="capacity_utilization",
            label="بهره‌برداری ظرفیت",
            value=capacity.utilization_percent,
            unit="%",
            target=85.0,
            delta_percent=2.1,
            trend="up",
            tone="warning" if capacity.utilization_percent < 85 else "positive",
        ),
        Kpi(key="oee", label="OEE", value=oee.oee, unit="%", target=70.0, trend="down", tone="warning"),
        Kpi(
            key="scrap_rate",
            label="نرخ ضایعات",
            value=3.1,
            unit="%",
            target=2.0,
            delta_percent=-0.4,
            trend="down",
            tone="warning",
        ),
        Kpi(
            key="available_machines",
            label="پرس آماده به کار",
            value=float(machines_summary.available),
            unit="دستگاه",
            target=float(machines_summary.total),
            trend="flat",
            tone="neutral",
        ),
        Kpi(
            key="downtime_hours",
            label="توقف تجهیزات",
            value=float(round(sum(machine.downtime_hours for machine in machine_rows), 1)),
            unit="ساعت",
            trend="up",
            tone="negative",
        ),
        Kpi(
            key="wip_inventory",
            label="موجودی در جریان تولید",
            value=float(sum(row.quantity for row in inventory if row.location_code.startswith("WIP"))),
            unit="عدد",
            trend="flat",
            tone="neutral",
        ),
        Kpi(
            key="material_shortages",
            label="کمبود مواد",
            value=float(shortage_count),
            unit="قلم",
            trend="up",
            tone="negative" if shortage_count else "positive",
        ),
    ]

    applied_filters = {
        "line_code": line_code,
        "machine_code": machine_code,
        "shift": shift,
    }
    return DashboardOverview(
        data_source="demo",
        is_demo=True,
        generated_at=datetime.now(timezone.utc),
        period=Period(start=period_start, end=period_end),
        applied_filters=applied_filters,
        kpis=kpis,
        production_trend=TimeSeries(
            categories=categories,
            series=[
                Series(key="planned", label="برنامه تولید", values=planned_values),
                Series(key="actual", label="تولید واقعی", values=actual_values),
            ],
        ),
        line_production=lines,
        product_mix=product_mix,
        machine_utilization=machine_rows,
        utilization_heatmap=UtilizationHeatmap(
            x_labels=x_labels, y_labels=y_labels, data=heatmap_data
        ),
        inventory=inventory,
        materials=materials,
        orders=orders,
        alerts=alerts,
        capacity=capacity,
        oee=oee,
        machines=machines_summary,
    )
