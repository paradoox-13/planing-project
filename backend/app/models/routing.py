from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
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
from app.models.enums import DependencyType, InputRelationType, LineType


class ProcessStage(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, SoftDeleteMixin, Base):
    """مرحله تولید (خط فلز، آماده‌سازی، چسب، پلیمر، تکمیل، CNC و ...).

    ترتیب مراحل به‌صورت داده تعریف می‌شود و در کد ثابت نیست.
    """

    __tablename__ = "process_stages"

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    stage_type: Mapped[LineType] = mapped_column(enum_column(LineType), nullable=False, index=True)
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    default_line_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("production_lines.id", ondelete="SET NULL")
    )
    notes: Mapped[str | None] = mapped_column(Text)

    default_line: Mapped["ProductionLine | None"] = relationship()  # noqa: F821


class ProductRoute(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, SoftDeleteMixin, Base):
    """نسخه مسیر تولید هر محصول."""

    __tablename__ = "product_routes"

    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    operations: Mapped[list["RouteOperation"]] = relationship(
        back_populates="route", cascade="all, delete-orphan", order_by="RouteOperation.sequence"
    )
    product: Mapped["Product"] = relationship()  # noqa: F821

    __table_args__ = (UniqueConstraint("product_id", "code", "version", name="uq_route_product_code"),)


class RouteOperation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "route_operations"

    route_id: Mapped[UUID] = mapped_column(
        ForeignKey("product_routes.id", ondelete="CASCADE"), index=True
    )
    stage_id: Mapped[UUID] = mapped_column(
        ForeignKey("process_stages.id", ondelete="RESTRICT"), index=True
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    # مراحل الزامی/اختیاری/قابل حذف: مسیر هر محصول از داده تعریف می‌شود.
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_optional: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_removable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_parallel: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    alternative_group: Mapped[str | None] = mapped_column(String(64))
    rework_target_sequence: Mapped[int | None] = mapped_column(Integer)
    standard_duration_minutes: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    capacity_per_hour: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    capacity_unit: Mapped[str | None] = mapped_column(String(32))
    yield_rate: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=0.98, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    route: Mapped[ProductRoute] = relationship(back_populates="operations")
    stage: Mapped[ProcessStage] = relationship()

    __table_args__ = (
        UniqueConstraint("route_id", "stage_id", "sequence", name="uq_route_op_sequence"),
    )


class OperationDependency(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """وابستگی عملیات: هر عملیات پس از تکمیل پیش‌نیازها قابل شروع است."""

    __tablename__ = "operation_dependencies"

    operation_id: Mapped[UUID] = mapped_column(
        ForeignKey("route_operations.id", ondelete="CASCADE"), index=True
    )
    depends_on_operation_id: Mapped[UUID] = mapped_column(
        ForeignKey("route_operations.id", ondelete="CASCADE"), index=True
    )
    dependency_type: Mapped[DependencyType] = mapped_column(
        enum_column(DependencyType), default=DependencyType.FINISH_TO_START, nullable=False
    )
    min_lag_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    transfer_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    operation: Mapped["RouteOperation"] = relationship(foreign_keys=[operation_id])
    depends_on_operation: Mapped["RouteOperation"] = relationship(
        foreign_keys=[depends_on_operation_id]
    )

    __table_args__ = (
        CheckConstraint(
            "operation_id <> depends_on_operation_id", name="dependency_no_self_loop"
        ),
    )


class OperationInput(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """ورودی‌های یک عملیات (قطعات فلزی ورودی پلیمر، کامپاند و ...).

    از هر تعداد ورودی پشتیبانی می‌کند؛ هم الزامی و هم جایگزین.
    """

    __tablename__ = "operation_inputs"

    operation_id: Mapped[UUID] = mapped_column(
        ForeignKey("route_operations.id", ondelete="CASCADE"), index=True
    )
    input_product_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    input_compound_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("compounds.id", ondelete="RESTRICT"), index=True
    )
    quantity_per_unit: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    uom: Mapped[str | None] = mapped_column(String(32))
    relation_type: Mapped[InputRelationType] = mapped_column(
        enum_column(InputRelationType), default=InputRelationType.REQUIRED, nullable=False
    )
    # ورودی‌های جایگزین با alternative_group مشترک گروه‌بندی می‌شوند و با الزامی‌ها جمع نمی‌شوند.
    alternative_group: Mapped[str | None] = mapped_column(String(64), index=True)
    notes: Mapped[str | None] = mapped_column(Text)

    operation: Mapped["RouteOperation"] = relationship()
    input_product: Mapped["Product | None"] = relationship(  # noqa: F821
        foreign_keys=[input_product_id]
    )
    input_compound: Mapped["Compound | None"] = relationship(  # noqa: F821
        foreign_keys=[input_compound_id]
    )

    __table_args__ = (
        CheckConstraint("quantity_per_unit > 0", name="input_quantity_positive"),
        CheckConstraint(
            "input_product_id IS NOT NULL OR input_compound_id IS NOT NULL",
            name="input_requires_reference",
        ),
    )
