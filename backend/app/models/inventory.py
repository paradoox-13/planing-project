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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import (
    AuditUserMixin,
    Base,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    enum_column,
)
from app.models.enums import ImportStatus, ItemType, LocationType, TransactionType


class InventoryLocation(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, SoftDeleteMixin, Base):
    """محل نگهداری: انبار مواد اولیه، خطوط، انبارهای میانی، انبار محصول، ارسال و ..."""

    __tablename__ = "inventory_locations"

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    location_type: Mapped[LocationType] = mapped_column(
        enum_column(LocationType), nullable=False, index=True
    )
    line_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_lines.id", ondelete="SET NULL")
    )
    capacity_quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    uom: Mapped[str | None] = mapped_column(String(32))
    is_quality_hold: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text)

    line: Mapped["ProductionLine | None"] = relationship()  # noqa: F821


class InventoryBalance(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """مانده موجودی برای هر (محل نگهداری، قلم). از تراکنش‌ها بازسازی‌پذیر است."""

    __tablename__ = "inventory_balances"

    location_id: Mapped[UUID] = mapped_column(
        ForeignKey("inventory_locations.id", ondelete="RESTRICT"), index=True
    )
    item_type: Mapped[ItemType] = mapped_column(enum_column(ItemType), nullable=False)
    product_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    compound_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("compounds.id", ondelete="RESTRICT"), index=True
    )
    physical_quantity: Mapped[Decimal] = mapped_column(Numeric(16, 4), default=0, nullable=False)
    reserved_quantity: Mapped[Decimal] = mapped_column(Numeric(16, 4), default=0, nullable=False)
    quality_hold_quantity: Mapped[Decimal] = mapped_column(
        Numeric(16, 4), default=0, nullable=False
    )
    in_transit_quantity: Mapped[Decimal] = mapped_column(Numeric(16, 4), default=0, nullable=False)
    last_movement_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    location: Mapped[InventoryLocation] = relationship()
    product: Mapped["Product | None"] = relationship()  # noqa: F821
    compound: Mapped["Compound | None"] = relationship()  # noqa: F821

    @property
    def available_quantity(self) -> Decimal:
        """Available = Physical - Reserved - Quality Hold"""
        return self.physical_quantity - self.reserved_quantity - self.quality_hold_quantity

    __table_args__ = (
        UniqueConstraint(
            "location_id", "item_type", "product_id", name="uq_balance_location_item"
        ),
        CheckConstraint("physical_quantity >= 0", name="balance_physical_non_negative"),
    )


class InventoryTransaction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """گردش موجودی؛ ثبت فقط افزودنی، بدون بازنویسی سابقه."""

    __tablename__ = "inventory_transactions"

    transaction_type: Mapped[TransactionType] = mapped_column(
        enum_column(TransactionType), nullable=False, index=True
    )
    item_type: Mapped[ItemType] = mapped_column(enum_column(ItemType), nullable=False)
    product_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    compound_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("compounds.id", ondelete="RESTRICT"), index=True
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    from_location_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("inventory_locations.id", ondelete="RESTRICT"), index=True
    )
    to_location_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("inventory_locations.id", ondelete="RESTRICT"), index=True
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    plan_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_plans.id", ondelete="SET NULL"), index=True
    )
    order_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_orders.id", ondelete="SET NULL"), index=True
    )
    reference: Mapped[str | None] = mapped_column(String(128))
    recorded_by: Mapped[str | None] = mapped_column(String(128))
    notes: Mapped[str | None] = mapped_column(Text)

    from_location: Mapped[InventoryLocation | None] = relationship(
        foreign_keys=[from_location_id]
    )
    to_location: Mapped[InventoryLocation | None] = relationship(foreign_keys=[to_location_id])

    __table_args__ = (
        CheckConstraint("quantity > 0", name="transaction_quantity_positive"),
    )


class MaterialReceipt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """دریافت قطعی یا برنامه‌ریزی‌شده مواد (موجودی در راه)."""

    __tablename__ = "material_receipts"

    item_type: Mapped[ItemType] = mapped_column(enum_column(ItemType), nullable=False)
    product_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    compound_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("compounds.id", ondelete="RESTRICT"), index=True
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    expected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    location_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("inventory_locations.id", ondelete="SET NULL")
    )
    supplier: Mapped[str | None] = mapped_column(String(255))
    notes: Mapped[str | None] = mapped_column(Text)

    location: Mapped[InventoryLocation | None] = relationship()
    product: Mapped["Product | None"] = relationship()  # noqa: F821
    compound: Mapped["Compound | None"] = relationship()  # noqa: F821

    __table_args__ = (CheckConstraint("quantity > 0", name="receipt_quantity_positive"),)


class ImportBatch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """سابقه ورود فایل Excel؛ مبنای جلوگیری از ورود دوباره و ردیابی رکوردها."""

    __tablename__ = "import_batches"

    file_name: Mapped[str] = mapped_column(String(255))
    sheet_name: Mapped[str | None] = mapped_column(String(128))
    file_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accepted_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[ImportStatus] = mapped_column(
        enum_column(ImportStatus), default=ImportStatus.PENDING, nullable=False, index=True
    )
    imported_by: Mapped[str | None] = mapped_column(String(128))
    notes: Mapped[str | None] = mapped_column(Text)
    error_report: Mapped[str | None] = mapped_column(Text)


class WorkCalendar(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """تقویم کاری کارخانه. تاریخ‌ها میلادی ذخیره می‌شوند."""

    __tablename__ = "work_calendars"

    work_date: Mapped[date] = mapped_column(Date, unique=True, index=True, nullable=False)
    is_working_day: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    note: Mapped[str | None] = mapped_column(String(255))
