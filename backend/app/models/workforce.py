from datetime import date, time
from uuid import UUID

from sqlalchemy import (
    Date,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import (
    AuditUserMixin,
    Base,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)
from app.models.catalog import ProductionLine


class ShiftDefinition(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, SoftDeleteMixin, Base):
    """الگوی شیفت (۸ ساعته یا ۱۲ ساعته). الگوها قابل تعریف و تغییر هستند."""

    __tablename__ = "shift_definitions"

    # شیفت میتواند مخصوص یک خط باشد؛ خالی بودن یعنی شیفت مشترک کارخانه.
    line_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_lines.id", ondelete="SET NULL"), index=True
    )
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    break_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # روزهای کاری به‌صورت لیست 0=دوشنبه..6=یکشنبه
    working_days: Mapped[str] = mapped_column(String(32), default="0,1,2,3,4,5,6", nullable=False)
    operators_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    group_name: Mapped[str | None] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    line: Mapped["ProductionLine | None"] = relationship()


class OperatorAvailability(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """ظرفیت نیروی انسانی در هر تاریخ و شیفت."""

    __tablename__ = "operator_availability"

    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    shift_id: Mapped[UUID] = mapped_column(
        ForeignKey("shift_definitions.id", ondelete="CASCADE"), index=True
    )
    available_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    absent_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)

    shift: Mapped[ShiftDefinition] = relationship()

    __table_args__ = (UniqueConstraint("work_date", "shift_id", name="uq_availability_date_shift"),)
