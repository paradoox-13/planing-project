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
    SoftDeleteMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    enum_column,
)
from app.models.enums import ItemType, LineType, MachineStatus, MoldStatus


class Product(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, SoftDeleteMixin, Base):
    """محصول نهایی یا قطعه (فلزی، نیمه‌ساخته و ...)."""

    __tablename__ = "products"

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    # خانواده محصول مبنای کاهش تعویض و ماتریس setup است.
    family: Mapped[str | None] = mapped_column(String(64), index=True)
    item_type: Mapped[ItemType] = mapped_column(
        enum_column(ItemType), default=ItemType.PRODUCT, nullable=False
    )
    uom: Mapped[str] = mapped_column(String(32), default="عدد", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text)


class Compound(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, SoftDeleteMixin, Base):
    __tablename__ = "compounds"

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    uom: Mapped[str] = mapped_column(String(32), default="kg", nullable=False)
    on_hand_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=0, nullable=False)
    min_stock_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=0, nullable=False)
    lead_time_days: Mapped[int | None] = mapped_column(Integer)
    default_scrap_rate: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=0, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text)


class ProductionLine(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, SoftDeleteMixin, Base):
    __tablename__ = "production_lines"

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    line_type: Mapped[LineType] = mapped_column(enum_column(LineType), nullable=False, index=True)
    # ترتیب خط در جریان تولید (1..12)؛ قابل تغییر و نه ثابت در کد.
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    capacity_per_hour: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    capacity_unit: Mapped[str | None] = mapped_column(String(32))
    operators_required: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text)

    machines: Mapped[list["Machine"]] = relationship(back_populates="line")


class Machine(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, SoftDeleteMixin, Base):
    """دستگاه/پرس/ایستگاه تولیدی."""

    __tablename__ = "machines"

    line_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_lines.id", ondelete="SET NULL"), index=True
    )
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    machine_type: Mapped[LineType] = mapped_column(enum_column(LineType), nullable=False, index=True)
    capacity_per_hour: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    capacity_unit: Mapped[str | None] = mapped_column(String(32))
    status: Mapped[MachineStatus] = mapped_column(
        enum_column(MachineStatus), default=MachineStatus.READY, nullable=False, index=True
    )
    operators_required: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    # ضرایب واقعی تولید؛ به‌جای ثابت‌کردن در کد، برای هر دستگاه قابل تنظیم است.
    performance_factor: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=1, nullable=False)
    scrap_rate: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=0, nullable=False)
    max_parallel_operations: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text)

    line: Mapped[ProductionLine | None] = relationship(back_populates="machines")


class Mold(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, SoftDeleteMixin, Base):
    __tablename__ = "molds"

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    cavities: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[MoldStatus] = mapped_column(
        enum_column(MoldStatus), default=MoldStatus.READY, nullable=False, index=True
    )
    # اگر قالب از چند مجموعه فیزیکی مجزا تشکیل شده باشد، می‌تواند هم‌زمان روی چند پرس باشد.
    physical_sets: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    last_repair_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_service_at: Mapped[date | None] = mapped_column(Date)
    cycles_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_cycles: Mapped[int | None] = mapped_column(Integer)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint("cavities > 0", name="cavities_positive"),
        CheckConstraint("physical_sets > 0", name="physical_sets_positive"),
    )

    compatible_machines: Mapped[list["MoldMachineCompatibility"]] = relationship(
        back_populates="mold", cascade="all, delete-orphan"
    )


class MoldMachineCompatibility(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """سازگاری قالب و پرس. یک قالب می‌تواند با چند پرس سازگار باشد."""

    __tablename__ = "mold_machine_compatibility"

    mold_id: Mapped[UUID] = mapped_column(
        ForeignKey("molds.id", ondelete="CASCADE"), index=True
    )
    machine_id: Mapped[UUID] = mapped_column(
        ForeignKey("machines.id", ondelete="CASCADE"), index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    mold: Mapped[Mold] = relationship(back_populates="compatible_machines")
    machine: Mapped[Machine] = relationship()

    __table_args__ = (
        UniqueConstraint("mold_id", "machine_id", name="uq_mold_machine"),
    )


class ProductionCapability(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, Base):
    """ترکیب معتبر تولید: محصول + قالب + پرس + کد رابر + کامپاند.

    این جدول از فایل Excel روابط پرس و قالب پر می‌شود. تا زمانی که ساختار فایل واقعی
    بررسی نشده باشد، رکوردها با data_status غیر تأییدشده باقی می‌مانند.
    """

    __tablename__ = "production_capabilities"

    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    mold_id: Mapped[UUID] = mapped_column(ForeignKey("molds.id", ondelete="RESTRICT"), index=True)
    machine_id: Mapped[UUID] = mapped_column(
        ForeignKey("machines.id", ondelete="RESTRICT"), index=True
    )
    compound_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("compounds.id", ondelete="RESTRICT"), index=True
    )
    rubber_code: Mapped[str | None] = mapped_column(String(64), index=True)
    cavities: Mapped[int] = mapped_column(Integer, nullable=False)
    cycle_time_seconds: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    compound_consumption: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=0, nullable=False
    )
    # مبنای مصرف: هر قطعه، هر سیکل یا هر بچ.
    compound_consumption_base: Mapped[str] = mapped_column(
        String(32), default="per_part", nullable=False
    )
    compound_consumption_unit: Mapped[str | None] = mapped_column(String(32))
    yield_rate: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=0.98, nullable=False)
    scrap_rate: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=0, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # ردیابی به فایل و ردیف اصلی
    source_import_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("import_batches.id", ondelete="SET NULL"), index=True
    )
    source_row_number: Mapped[int | None] = mapped_column(Integer)
    data_status: Mapped[str] = mapped_column(String(32), default="unverified", nullable=False)

    product: Mapped[Product] = relationship()
    mold: Mapped[Mold] = relationship()
    machine: Mapped[Machine] = relationship()
    compound: Mapped[Compound | None] = relationship()

    __table_args__ = (
        UniqueConstraint(
            "product_id",
            "mold_id",
            "machine_id",
            "rubber_code",
            name="uq_capability_product_mold_machine_rubber",
        ),
        CheckConstraint("cavities > 0", name="capability_cavities_positive"),
        CheckConstraint("cycle_time_seconds > 0", name="capability_cycle_time_positive"),
    )
