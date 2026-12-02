from decimal import Decimal

import pytest

from app.production.capacity import (
    compound_quantity,
    cycles_per_hour,
    gross_parts_per_hour,
    max_output_from_required_inputs,
    overrun_quantity,
    planned_minutes,
    production_minutes,
    required_cycles,
)

D = Decimal


def test_cycles_per_hour():
    assert cycles_per_hour(D(36)) == D(100)
    assert cycles_per_hour(D(45)) == D(80)


def test_gross_parts_per_hour_uses_cavities():
    assert gross_parts_per_hour(cavities=8, cycle_time_seconds=D(36)) == D(800)
    with pytest.raises(ValueError):
        gross_parts_per_hour(cavities=0, cycle_time_seconds=D(36))


def test_required_cycles_rounds_up_for_multi_cavity_mold():
    # سفارش ۱۰۵ عدد با قالب ۸ حفره: ۱۴ سیکل لازم است (۱۱۲ عدد ناخالص)
    cycles = required_cycles(target_good_quantity=D(105), cavities=8, expected_yield=D(1))
    assert cycles == 14
    assert overrun_quantity(cycles=cycles, cavities=8, quantity=D(105)) == D(7)


def test_required_cycles_accounts_for_yield():
    cycles = required_cycles(target_good_quantity=D(1000), cavities=4, expected_yield=D(0.95))
    assert cycles == 264


def test_production_and_planned_minutes():
    minutes = production_minutes(cycles=100, cycle_time_seconds=D(36))
    assert minutes == D(60)
    slower = production_minutes(
        cycles=100, cycle_time_seconds=D(36), performance_factor=D("0.8")
    )
    assert slower == D(75)
    total = planned_minutes(
        cycles=100,
        cycle_time_seconds=D(36),
        performance_factor=D("0.8"),
        setup_minutes=D(45),
    )
    assert total == D(120)


def test_compound_consumption_bases_and_scrap():
    assert compound_quantity(D(1000), D("0.05")) == D("50")
    assert compound_quantity(D(1000), D("0.05"), scrap_rate=D("0.02")) == D("51")
    assert compound_quantity(
        D(800), D(2), cavities=8, consumption_base="per_cycle"
    ) == D(200)
    with pytest.raises(ValueError):
        compound_quantity(D(10), D(1), consumption_base="unknown")


def test_max_output_is_limited_by_smallest_required_input():
    # دو قطعه فلزی با نسبت یک به یک: خروجی = کمترین موجودی
    assert max_output_from_required_inputs([(D(150), D(1)), (D(80), D(1))]) == D(80)
    # نسبت مصرف متفاوت
    assert max_output_from_required_inputs([(D(150), D(2)), (D(80), D(1))]) == D(75)
    # سه ورودی الزامی
    assert max_output_from_required_inputs(
        [(D(100), D(1)), (D(90), D(1)), (D(30), D(1))]
    ) == D(30)


def test_max_output_does_not_add_alternative_inputs():
    # ورودی جایگزین نباید با الزامی جمع شود؛ این تابع فقط الزامی‌ها را می‌بیند.
    assert max_output_from_required_inputs([(D(100), D(1))]) == D(100)
    assert max_output_from_required_inputs([]) == D(0)
    with pytest.raises(ValueError):
        max_output_from_required_inputs([(D(100), D(0))])
