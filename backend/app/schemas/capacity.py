"""ورودی‌های شبیه‌سازی سناریو و توزیع سفارش بین خطوط."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ScenarioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: date
    end: date
    line_id: UUID | None = None
    extra_shift_hours_per_day: float = Field(default=0, ge=0, le=24)
    headcount_factor: float = Field(default=1, gt=0, le=5)
    downtime_factor: float = Field(default=1, ge=0, le=1)
    efficiency_factor: float = Field(default=1, ge=0.1, le=3)


class BalanceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: date
    end: date
    line_id: UUID | None = None
    time_limit_seconds: int = Field(default=10, ge=1, le=120)
