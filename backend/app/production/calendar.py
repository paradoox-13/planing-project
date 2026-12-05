"""تقویم کاری مشترک برای محاسبه ظرفیت و زمان‌بندی.

یک «بلوک کاری» بازه پیوسته‌ای است که در آن تولید مجاز است: یک شیفت در یک روز
کاری، منهای زمان استراحت. هیچ عدد ثابتی در این ماژول وجود ندارد؛ طول شیفت،
روزهای کاری و تعطیلات همه از دیتابیس می‌آیند.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Iterable, Sequence

UTC = timezone.utc
MINUTES_PER_DAY = 1440


def as_utc(value: datetime) -> datetime:
    """تاریخ‌های ذخیره‌شده در SQLite بدون tz هستند؛ همه با UTC یکسان می‌شوند."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


@dataclass(frozen=True)
class WorkingBlock:
    start: datetime
    end: datetime

    @property
    def minutes(self) -> float:
        return (self.end - self.start).total_seconds() / 60


@dataclass(frozen=True)
class ShiftPattern:
    """اطلاعات لازم از یک شیفت برای ساخت بلوک‌های کاری."""

    start_time: object
    end_time: object
    break_minutes: int
    working_days: str


def _weekdays(value: str) -> set[int]:
    days: set[int] = set()
    for part in value.split(","):
        part = part.strip()
        if part.isdigit() and 0 <= int(part) <= 6:
            days.add(int(part))
    return days


def build_blocks(
    shifts: Sequence[ShiftPattern],
    working_days: dict[date, bool],
    start_date: date,
    end_date: date,
) -> list[WorkingBlock]:
    """بلوک‌های کاری بازه را می‌سازد.

    ``working_days`` از تقویم کاری کارخانه می‌آید؛ روزی که در تقویم نیست،
    بر اساس عرف کارخانه (جمعه تعطیل) تصمیم گرفته می‌شود.
    """
    blocks: list[WorkingBlock] = []
    current = start_date
    while current <= end_date:
        is_working = working_days.get(current)
        if is_working is None:
            is_working = current.weekday() != 4
        if is_working:
            for shift in shifts:
                allowed = _weekdays(shift.working_days)
                if allowed and current.weekday() not in allowed:
                    continue
                start = datetime(
                    current.year,
                    current.month,
                    current.day,
                    shift.start_time.hour,  # type: ignore[attr-defined]
                    shift.start_time.minute,  # type: ignore[attr-defined]
                    tzinfo=UTC,
                )
                end = datetime(
                    current.year,
                    current.month,
                    current.day,
                    shift.end_time.hour,  # type: ignore[attr-defined]
                    shift.end_time.minute,  # type: ignore[attr-defined]
                    tzinfo=UTC,
                )
                if end <= start:
                    end += timedelta(days=1)
                minutes = (end - start).total_seconds() / 60 - shift.break_minutes
                if minutes > 0:
                    blocks.append(
                        WorkingBlock(start=start, end=start + timedelta(minutes=minutes))
                    )
        current += timedelta(days=1)
    blocks.sort(key=lambda block: block.start)
    return merge_blocks(blocks)


def merge_blocks(blocks: Iterable[WorkingBlock]) -> list[WorkingBlock]:
    """بازه‌های هم‌پوشان را یکی می‌کند.

    وقتی چند شیفت روی یک بازه هم‌پوشانی دارند (مثلاً شیفت ۸ ساعته و ۱۲ ساعته فعال‌اند)،
    زمان کاری همان اجتماع آن‌هاست؛ جمع‌کردن طول بلوک‌ها ظرفیت را چند بار حساب می‌کرد.
    """
    merged: list[WorkingBlock] = []
    for block in sorted(blocks, key=lambda item: item.start):
        if merged and block.start <= merged[-1].end:
            if block.end > merged[-1].end:
                merged[-1] = WorkingBlock(start=merged[-1].start, end=block.end)
            continue
        merged.append(block)
    return merged


def working_days_in_blocks(blocks: Iterable[WorkingBlock]) -> int:
    return len({block.start.date() for block in blocks})


class WorkingCalendar:
    """تخصیص زمان تولید در بلوک‌های کاری."""

    def __init__(self, blocks: Sequence[WorkingBlock], limit: datetime | None = None) -> None:
        self.blocks = list(blocks)
        self.limit = limit

    def allocate(self, earliest: datetime, minutes: float) -> tuple[datetime, datetime] | None:
        """اولین بازه‌ای که ``minutes`` دقیقه کار در آن جا می‌شود را برمی‌گرداند.

        عملیات می‌تواند روی چند بلوک (مثلاً چند شیفت یا چند روز) ادامه پیدا کند؛
        بازه بازگشتی از شروع کار تا پایان آخرین بلوک مصرف‌شده است.
        """
        if minutes <= 0:
            return earliest, earliest
        remaining = float(minutes)
        start_at: datetime | None = None
        cursor = earliest
        for block in self.blocks:
            if block.end <= cursor:
                continue
            if self.limit is not None and block.start >= self.limit:
                break
            block_start = max(block.start, cursor)
            block_end = block.end
            if self.limit is not None:
                block_end = min(block_end, self.limit)
            if block_end <= block_start:
                continue
            available = (block_end - block_start).total_seconds() / 60
            if available <= 0:
                continue
            consume = min(available, remaining)
            if start_at is None:
                start_at = block_start
            remaining -= consume
            if remaining <= 1e-9:
                return start_at, block_start + timedelta(minutes=consume)
            cursor = block_end
        return None

    def available_minutes(self, start: datetime | None = None, end: datetime | None = None) -> float:
        total = 0.0
        for block in self.blocks:
            block_start = max(block.start, start) if start else block.start
            block_end = min(block.end, end) if end else block.end
            if end is not None and self.limit is not None:
                block_end = min(block_end, self.limit)
            if block_end > block_start:
                total += (block_end - block_start).total_seconds() / 60
        return total


def overlap_minutes(
    start: datetime, end: datetime, other_start: datetime, other_end: datetime
) -> float:
    latest_start = max(start, other_start)
    earliest_end = min(end, other_end)
    if earliest_end <= latest_start:
        return 0.0
    return (earliest_end - latest_start).total_seconds() / 60


def working_days_between(start: datetime, end: datetime) -> int:
    return max(int(math.floor((end - start).total_seconds() / 86400)) + 1, 0)
