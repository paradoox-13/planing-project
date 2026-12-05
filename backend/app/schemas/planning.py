"""قراردادهای ورودی برنامه‌ریزی، اجرای تولید و گزارش‌ها (فاز ۵ تا ۷)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.base_data import InModel


# --------------------------------------------------------------- برنامه‌ریزی
class PlanGenerateRequest(InModel):
    period_start: date
    period_end: date
    name: str | None = Field(default=None, max_length=255)
    horizon_type: Literal["weekly", "monthly", "custom"] = "custom"
    scope_line_id: UUID | None = None
    order_ids: list[UUID] | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def _period_ordered(self) -> "PlanGenerateRequest":
        if self.period_end < self.period_start:
            raise ValueError("پایان بازه برنامه‌ریزی نمی‌تواند پیش از شروع آن باشد.")
        if (self.period_end - self.period_start).days > 366:
            raise ValueError("بازه برنامه‌ریزی حداکثر یک سال است.")
        return self


class PlanActionRequest(InModel):
    actor: str | None = Field(default=None, max_length=128)


class ReplanRequest(InModel):
    name: str | None = Field(default=None, max_length=255)
    notes: str | None = None


class OperationMoveRequest(InModel):
    """جابه‌جایی دستی یک عملیات برنامه‌ریزی‌شده؛ مدت عملیات حفظ می‌شود."""

    start_at: datetime


# --------------------------------------------------------------- اجرای تولید
class ActualCreate(InModel):
    scheduled_operation_id: UUID | None = None
    order_id: UUID | None = None
    product_id: UUID
    machine_id: UUID | None = None
    mold_id: UUID | None = None
    started_at: datetime
    ended_at: datetime | None = None
    good_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    scrap_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    compound_used_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    material_used_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    operator_name: str | None = Field(default=None, max_length=128)
    shift_id: UUID | None = None
    downtime_reason: str | None = Field(default=None, max_length=255)
    produced_to_location_id: UUID | None = None
    compound_from_location_id: UUID | None = None
    scrap_reason: str | None = Field(default=None, max_length=255)
    recorded_by: str | None = Field(default=None, max_length=128)
    notes: str | None = None

    @model_validator(mode="after")
    def _validate(self) -> "ActualCreate":
        if self.good_quantity <= 0 and self.scrap_quantity <= 0:
            raise ValueError("حداقل یکی از مقدار سالم یا ضایعات باید بیشتر از صفر باشد.")
        if self.ended_at is not None and self.ended_at <= self.started_at:
            raise ValueError("زمان پایان ثبت تولید باید پس از شروع آن باشد.")
        if self.compound_used_quantity > 0 and self.compound_from_location_id is None:
            raise ValueError("برای کسر کامپاند مصرفی، محل انبار کامپاند لازم است.")
        return self


class InspectionCreate(InModel):
    production_actual_id: UUID | None = None
    product_id: UUID
    inspected_at: datetime
    inspected_quantity: Decimal = Field(gt=0)
    approved_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    rejected_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    reject_reason: str | None = Field(default=None, max_length=255)
    rework_possible: bool = False
    inspected_by: str | None = Field(default=None, max_length=128)
    notes: str | None = None

    @model_validator(mode="after")
    def _quantities(self) -> "InspectionCreate":
        if self.approved_quantity + self.rejected_quantity > self.inspected_quantity:
            raise ValueError("جمع تأییدشده و رد‌شده نمی‌تواند از مقدار بازرسی بیشتر باشد.")
        return self


class OperationStatusUpdate(InModel):
    status: Literal[
        "planned", "released", "in_progress", "paused", "completed", "blocked", "cancelled"
    ]
    notes: str | None = None
