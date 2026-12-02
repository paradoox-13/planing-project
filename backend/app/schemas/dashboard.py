from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["critical", "warning", "info", "success"]
Trend = Literal["up", "down", "flat"]
Tone = Literal["positive", "negative", "neutral", "warning"]


class Kpi(BaseModel):
    key: str
    label: str
    value: float
    unit: str | None = None
    target: float | None = None
    delta_percent: float | None = None
    trend: Trend = "flat"
    tone: Tone = "neutral"
    hint: str | None = None


class Series(BaseModel):
    key: str
    label: str
    values: list[float]


class TimeSeries(BaseModel):
    categories: list[str]
    series: list[Series]


class LineProduction(BaseModel):
    line_code: str
    line_name: str
    planned: float
    actual: float
    utilization_percent: float


class ProductMix(BaseModel):
    product_code: str
    product_name: str
    quantity: float
    share_percent: float


class MachineUtilization(BaseModel):
    machine_code: str
    machine_name: str
    status: str
    utilization_percent: float
    production_quantity: float
    setup_count: int
    downtime_hours: float


class UtilizationHeatmap(BaseModel):
    x_labels: list[str]
    y_labels: list[str]
    # [x_index, y_index, value]
    data: list[list[int | float]]


class InventoryRow(BaseModel):
    location_code: str
    location_name: str
    item_label: str
    quantity: float
    capacity: float | None = None
    available: float
    reserved: float
    in_transit: float
    uom: str = "عدد"


class MaterialRow(BaseModel):
    code: str
    name: str
    on_hand: float
    min_stock: float
    uom: str
    shortage: float
    days_of_cover: float | None = None


class OrderRow(BaseModel):
    order_code: str
    product_code: str
    product_name: str
    quantity: float
    produced: float
    remaining: float
    due_date: date | None = None
    priority: str
    status: str
    delay_days: int = 0


class AlertItem(BaseModel):
    severity: Severity
    code: str
    title: str
    message: str
    entity_label: str | None = None
    occurred_at: datetime | None = None


class CapacitySummary(BaseModel):
    nominal_hours: float
    available_hours: float
    reserved_hours: float
    free_hours: float
    utilization_percent: float


class OeeBreakdown(BaseModel):
    availability: float
    performance: float
    quality: float
    oee: float


class MachineSummary(BaseModel):
    total: int = 0
    available: int = 0
    running: int = 0
    broken: int = 0
    repairing: int = 0
    reserved: int = 0


class Period(BaseModel):
    """بازه گزارش. تاریخ‌ها میلادی ذخیره/ارسال می‌شوند و Frontend آن‌ها را شمسی نمایش می‌دهد."""

    start: date
    end: date


class DashboardOverview(BaseModel):
    # demo: داده آزمایشی در حافظه، sample: داده نمونه دیتابیس، live: داده واقعی
    data_source: Literal["demo", "sample", "live"] = "live"
    is_demo: bool
    generated_at: datetime
    period: Period
    applied_filters: dict[str, str | None] = Field(default_factory=dict)
    kpis: list[Kpi]
    production_trend: TimeSeries
    line_production: list[LineProduction]
    product_mix: list[ProductMix]
    machine_utilization: list[MachineUtilization]
    utilization_heatmap: UtilizationHeatmap
    inventory: list[InventoryRow]
    materials: list[MaterialRow]
    orders: list[OrderRow]
    alerts: list[AlertItem]
    capacity: CapacitySummary
    oee: OeeBreakdown
    machines: MachineSummary


class FilterOption(BaseModel):
    value: str
    label: str


class FilterOptions(BaseModel):
    lines: list[FilterOption]
    machines: list[FilterOption]
    shifts: list[FilterOption]


class HealthResponse(BaseModel):
    status: str
    app_name: str
    app_env: str
    demo_mode: bool
    version: str
