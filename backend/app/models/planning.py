from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import (
    AuditUserMixin,
    Base,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    enum_column,
)
from app.models.enums import OperationStatus, PlanStatus, PlanningJobStatus


class ProductionPlan(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, Base):
    """نسخه برنامه تولید. هر اصلاح، نسخه جدید می‌سازد و نسخه قبلی حفظ می‌شود."""

    __tablename__ = "production_plans"

    name: Mapped[str] = mapped_column(String(255))
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[PlanStatus] = mapped_column(
        enum_column(PlanStatus), default=PlanStatus.DRAFT, nullable=False, index=True
    )
    horizon_type: Mapped[str] = mapped_column(String(32), default="custom", nullable=False)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # محدوده ثابت برنامه (Frozen Horizon): تا این لحظه تغییر خودکار مجاز نیست.
    frozen_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    scope_type: Mapped[str] = mapped_column(String(32), default="full", nullable=False)
    scope_line_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_lines.id", ondelete="SET NULL")
    )

    solver_status: Mapped[str | None] = mapped_column(String(32))
    objective_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    objective_gap: Mapped[Decimal | None] = mapped_column(Numeric(8, 6))
    total_setup_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    setup_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    scheduled_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unscheduled_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    based_on_plan_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_plans.id", ondelete="SET NULL")
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(String(128))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text)

    operations: Mapped[list["ScheduledOperation"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("period_end > period_start", name="plan_period_ordered"),
        UniqueConstraint("name", "version", name="uq_plan_name_version"),
    )


class ScheduledOperation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "scheduled_operations"

    plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("production_plans.id", ondelete="CASCADE"), index=True
    )
    order_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_orders.id", ondelete="SET NULL"), index=True
    )
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    route_operation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("route_operations.id", ondelete="SET NULL")
    )
    stage_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("process_stages.id", ondelete="SET NULL"), index=True
    )
    machine_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("machines.id", ondelete="RESTRICT"), index=True
    )
    mold_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("molds.id", ondelete="RESTRICT"), index=True
    )
    compound_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("compounds.id", ondelete="RESTRICT")
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    produced_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=0, nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    setup_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[OperationStatus] = mapped_column(
        enum_column(OperationStatus), default=OperationStatus.PLANNED, nullable=False, index=True
    )
    # عملیات انجام‌شده یا در حال اجرا نباید خودکار جابه‌جا شود.
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    plan: Mapped[ProductionPlan] = relationship(back_populates="operations")

    __table_args__ = (
        CheckConstraint("end_at > start_at", name="scheduled_op_time_ordered"),
        CheckConstraint("quantity > 0", name="scheduled_op_quantity_positive"),
    )


class SetupEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """رویداد تعویض قالب/کامپاند/تنظیمات؛ جدا از زمان تولید محاسبه می‌شود."""

    __tablename__ = "setup_events"

    plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("production_plans.id", ondelete="CASCADE"), index=True
    )
    machine_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("machines.id", ondelete="RESTRICT"), index=True
    )
    scheduled_operation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("scheduled_operations.id", ondelete="CASCADE")
    )
    from_product_id: Mapped[UUID | None] = mapped_column(ForeignKey("products.id"))
    to_product_id: Mapped[UUID | None] = mapped_column(ForeignKey("products.id"))
    from_mold_id: Mapped[UUID | None] = mapped_column(ForeignKey("molds.id"))
    to_mold_id: Mapped[UUID | None] = mapped_column(ForeignKey("molds.id"))
    setup_type: Mapped[str] = mapped_column(String(32), default="product_change", nullable=False)
    minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PlanningJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Job برنامه‌ریزی (Celery). وضعیت حل‌گر و Gap اینجا ذخیره می‌شود."""

    __tablename__ = "planning_jobs"

    plan_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_plans.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[PlanningJobStatus] = mapped_column(
        enum_column(PlanningJobStatus),
        default=PlanningJobStatus.PENDING,
        nullable=False,
        index=True,
    )
    requested_by: Mapped[str | None] = mapped_column(String(128))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_seconds: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    solver_status: Mapped[str | None] = mapped_column(String(32))
    objective_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    objective_gap: Mapped[Decimal | None] = mapped_column(Numeric(8, 6))
    scheduled_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unscheduled_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    time_limit_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    message: Mapped[str | None] = mapped_column(Text)
    diagnostics: Mapped[str | None] = mapped_column(Text)
