"""فرمول‌های محاسبه ظرفیت تولید و مواد.

هیچ واحد یا ضریبی در این توابع ثابت نیست؛ همه به‌عنوان پارامتر ورودی داده می‌شوند.
"""

import math
from collections.abc import Iterable
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

SECONDS_PER_HOUR = Decimal(3600)


def cycles_per_hour(cycle_time_seconds: Decimal) -> Decimal:
    """تعداد سیکل در ساعت بر اساس زمان سیکل (ثانیه)."""
    if cycle_time_seconds <= 0:
        raise ValueError("زمان سیکل باید بزرگ‌تر از صفر باشد")
    return SECONDS_PER_HOUR / cycle_time_seconds


def gross_parts_per_hour(cavities: int, cycle_time_seconds: Decimal) -> Decimal:
    """تولید ناخالص در ساعت = تعداد حفره × سیکل در ساعت."""
    if cavities <= 0:
        raise ValueError("تعداد حفره قالب باید بزرگ‌تر از صفر باشد")
    return Decimal(cavities) * cycles_per_hour(cycle_time_seconds)


def required_cycles(
    target_good_quantity: Decimal, cavities: int, expected_yield: Decimal
) -> int:
    """تعداد سیکل لازم. همیشه به بالا گرد می‌شود چون سیکل ناقص معنا ندارد."""
    if cavities <= 0:
        raise ValueError("تعداد حفره قالب باید بزرگ‌تر از صفر باشد")
    if not (Decimal(0) < expected_yield <= Decimal(1)):
        raise ValueError("نرخ بازدهی باید در بازه (0, 1] باشد")
    if target_good_quantity <= 0:
        return 0
    effective_per_cycle = Decimal(cavities) * expected_yield
    raw = target_good_quantity / effective_per_cycle
    return int(raw.to_integral_value(rounding=ROUND_CEILING))


def production_minutes(
    cycles: int, cycle_time_seconds: Decimal, performance_factor: Decimal = Decimal(1)
) -> Decimal:
    """زمان تولید (دقیقه). ضریب عملکرد، توقف‌های جزئی و سیکل واقعی را لحاظ می‌کند."""
    if cycles < 0:
        raise ValueError("تعداد سیکل نمی‌تواند منفی باشد")
    if not (Decimal(0) < performance_factor <= Decimal(1)):
        raise ValueError("ضریب عملکرد باید در بازه (0, 1] باشد")
    total_seconds = Decimal(cycles) * cycle_time_seconds / performance_factor
    return total_seconds / Decimal(60)


def planned_minutes(
    cycles: int,
    cycle_time_seconds: Decimal,
    performance_factor: Decimal = Decimal(1),
    setup_minutes: Decimal = Decimal(0),
) -> Decimal:
    """زمان اشغال منبع = زمان تولید + زمان تعویض و تنظیمات."""
    return production_minutes(cycles, cycle_time_seconds, performance_factor) + max(
        setup_minutes, Decimal(0)
    )


def compound_quantity(
    quantity: Decimal,
    consumption_per_unit: Decimal,
    cavities: int = 1,
    scrap_rate: Decimal = Decimal(0),
    consumption_base: str = "per_part",
) -> Decimal:
    """مصرف کامپاند برای یک مقدار تولید.

    consumption_base:
      - per_part: مصرف به ازای هر قطعه
      - per_cycle: مصرف به ازای هر سیکل
      - per_batch: مصرف به ازای هر بچ
    """
    if quantity <= 0:
        return Decimal(0)
    if consumption_per_unit < 0:
        raise ValueError("مقدار مصرف نمی‌تواند منفی باشد")
    if not (Decimal(0) <= scrap_rate < Decimal(1)):
        raise ValueError("نرخ ضایعات باید در بازه [0, 1) باشد")

    if consumption_base == "per_part":
        needed = quantity * consumption_per_unit
    elif consumption_base == "per_cycle":
        if cavities <= 0:
            raise ValueError("تعداد حفره برای مبنای per_cycle الزامی است")
        cycles = quantity / Decimal(cavities)
        needed = cycles * consumption_per_unit
    elif consumption_base == "per_batch":
        needed = consumption_per_unit
    else:
        raise ValueError(f"مبنای مصرف نامعتبر است: {consumption_base}")

    return needed * (Decimal(1) + scrap_rate)


def max_output_from_required_inputs(
    requirements: Iterable[tuple[Decimal, Decimal]], round_down: bool = True
) -> Decimal:
    """حداکثر تولید ممکن بر اساس ورودی‌های الزامی.

    Maximum Output = MIN(Available / RequiredPerUnit)

    ورودی‌های جایگزین نباید در این محاسبه با الزامی‌ها جمع شوند؛ آن‌ها جداگانه مدیریت می‌شوند.
    """
    ratios: list[Decimal] = []
    for available, per_unit in requirements:
        if per_unit <= 0:
            raise ValueError("مقدار مصرف هر واحد باید بزرگ‌تر از صفر باشد")
        ratios.append(max(available, Decimal(0)) / per_unit)

    if not ratios:
        return Decimal(0)

    result = min(ratios)
    if round_down:
        return result.to_integral_value(rounding=ROUND_FLOOR)
    return result


def setup_aware_order_quantity(quantity: Decimal, cavities: int, max_overrun_percent: Decimal) -> int:
    """تعداد قطعه‌ای که واقعاً با سیکل کامل تولید می‌شود و سقف مازاد مجاز را رعایت می‌کند."""
    if cavities <= 0:
        raise ValueError("تعداد حفره قالب باید بزرگ‌تر از صفر باشد")
    needed = int(math.ceil(float(quantity) / cavities))
    return needed


def overrun_quantity(cycles: int, cavities: int, quantity: Decimal) -> Decimal:
    """مقدار مازاد تولید در سیکل کامل قالب چندحفره‌ای."""
    return max(Decimal(cycles * cavities) - quantity, Decimal(0))
