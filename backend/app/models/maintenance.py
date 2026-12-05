from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import (
    Base,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    enum_column,
)
from app.models.enums import EquipmentType, MaintenanceKind, MaintenanceStatus, SetupType


class MaintenanceEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "maintenance_events"

    equipment_type: Mapped[EquipmentType] = mapped_column(
        enum_column(EquipmentType), nullable=False, index=True
    )
    machine_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("machines.id", ondelete="CASCADE"), index=True
    )
    mold_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("molds.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[MaintenanceKind] = mapped_column(
        enum_column(MaintenanceKind), default=MaintenanceKind.UNPLANNED, nullable=False
    )
    status: Mapped[MaintenanceStatus] = mapped_column(
        enum_column(MaintenanceStatus), default=MaintenanceStatus.OPEN, nullable=False, index=True
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    estimated_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(String(255))
    notes: Mapped[str | None] = mapped_column(Text)

    machine: Mapped["Machine | None"] = relationship()  # noqa: F821
    mold: Mapped["Mold | None"] = relationship()  # noqa: F821

    __table_args__ = (
        CheckConstraint(
            "(machine_id IS NOT NULL) OR (mold_id IS NOT NULL)", name="maintenance_requires_equipment"
        ),
    )


class SetupMatrix(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """ماتریس زمان تعویض: هزینه هر انتقال از وضعیت تولید فعلی به وضعیت بعدی."""

    __tablename__ = "setup_matrix"

    machine_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("machines.id", ondelete="CASCADE"), index=True
    )
    from_product_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), index=True
    )
    to_product_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), index=True
    )
    from_mold_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("molds.id", ondelete="CASCADE"), index=True
    )
    to_mold_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("molds.id", ondelete="CASCADE"), index=True
    )
    from_compound_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("compounds.id", ondelete="CASCADE"), index=True
    )
    to_compound_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("compounds.id", ondelete="CASCADE"), index=True
    )
    setup_type: Mapped[SetupType] = mapped_column(
        enum_column(SetupType), default=SetupType.PRODUCT_CHANGE, nullable=False
    )
    setup_minutes: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    is_default: Mapped[bool] = mapped_column(default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    machine: Mapped["Machine | None"] = relationship()  # noqa: F821
    from_product: Mapped["Product | None"] = relationship(  # noqa: F821
        foreign_keys=[from_product_id]
    )
    to_product: Mapped["Product | None"] = relationship(  # noqa: F821
        foreign_keys=[to_product_id]
    )
    from_mold: Mapped["Mold | None"] = relationship(foreign_keys=[from_mold_id])  # noqa: F821
    to_mold: Mapped["Mold | None"] = relationship(foreign_keys=[to_mold_id])  # noqa: F821
    from_compound: Mapped["Compound | None"] = relationship(  # noqa: F821
        foreign_keys=[from_compound_id]
    )
    to_compound: Mapped["Compound | None"] = relationship(  # noqa: F821
        foreign_keys=[to_compound_id]
    )

    __table_args__ = (
        CheckConstraint("setup_minutes >= 0", name="setup_minutes_non_negative"),
    )
