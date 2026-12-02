from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ProductionActual(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """ثبت عملکرد واقعی تولید. یک عملیات برنامه‌ریزی‌شده می‌تواند چند ثبت داشته باشد."""

    __tablename__ = "production_actuals"

    scheduled_operation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("scheduled_operations.id", ondelete="SET NULL"), index=True
    )
    order_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_orders.id", ondelete="SET NULL"), index=True
    )
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    machine_id: Mapped[UUID | None] = mapped_column(ForeignKey("machines.id"), index=True)
    mold_id: Mapped[UUID | None] = mapped_column(ForeignKey("molds.id"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    good_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=0, nullable=False)
    scrap_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=0, nullable=False)
    compound_used_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), default=0, nullable=False
    )
    material_used_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), default=0, nullable=False
    )
    operator_name: Mapped[str | None] = mapped_column(String(128))
    shift_id: Mapped[UUID | None] = mapped_column(ForeignKey("shift_definitions.id"))
    downtime_reason: Mapped[str | None] = mapped_column(String(255))
    recorded_by: Mapped[str | None] = mapped_column(String(128))
    notes: Mapped[str | None] = mapped_column(Text)

    scrap_records: Mapped[list["ScrapRecord"]] = relationship(
        back_populates="actual", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("good_quantity >= 0", name="actual_good_non_negative"),
        CheckConstraint("scrap_quantity >= 0", name="actual_scrap_non_negative"),
    )


class ScrapRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "scrap_records"

    production_actual_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_actuals.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[UUID | None] = mapped_column(ForeignKey("products.id"), index=True)
    stage_id: Mapped[UUID | None] = mapped_column(ForeignKey("process_stages.id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255))
    shift_id: Mapped[UUID | None] = mapped_column(ForeignKey("shift_definitions.id"))
    notes: Mapped[str | None] = mapped_column(Text)

    actual: Mapped[ProductionActual | None] = relationship(back_populates="scrap_records")

    __table_args__ = (CheckConstraint("quantity > 0", name="scrap_quantity_positive"),)


class QualityInspection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "quality_inspections"

    production_actual_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_actuals.id", ondelete="SET NULL"), index=True
    )
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    inspected_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    approved_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=0, nullable=False)
    rejected_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=0, nullable=False)
    reject_reason: Mapped[str | None] = mapped_column(String(255))
    rework_possible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rework_done: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hold_location_id: Mapped[UUID | None] = mapped_column(ForeignKey("inventory_locations.id"))
    inspected_by: Mapped[str | None] = mapped_column(String(128))
    notes: Mapped[str | None] = mapped_column(Text)
