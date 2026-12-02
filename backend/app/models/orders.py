from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Numeric,
    String,
    Text,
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
from app.models.enums import OrderStatus, Priority


class ProductionOrder(UUIDPrimaryKeyMixin, TimestampMixin, AuditUserMixin, SoftDeleteMixin, Base):
    __tablename__ = "production_orders"

    order_code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    # ماه سفارش به‌صورت تاریخ میلادی (اول ماه) ذخیره می‌شود؛ نمایش شمسی در UI.
    order_month: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, index=True)
    priority: Mapped[Priority] = mapped_column(
        enum_column(Priority), default=Priority.NORMAL, nullable=False, index=True
    )
    status: Mapped[OrderStatus] = mapped_column(
        enum_column(OrderStatus), default=OrderStatus.ACTIVE, nullable=False, index=True
    )
    customer: Mapped[str | None] = mapped_column(String(255))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text)

    product: Mapped["Product"] = relationship()  # noqa: F821
    items: Mapped[list["ProductionOrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )

    __table_args__ = (CheckConstraint("quantity > 0", name="order_quantity_positive"),)


class ProductionOrderItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "production_order_items"

    order_id: Mapped[UUID] = mapped_column(
        ForeignKey("production_orders.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)

    order: Mapped[ProductionOrder] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship()  # noqa: F821


class OrderChangeLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """تاریخچه تغییرات سفارش برای ردگیری اثر تغییرات بر برنامه."""

    __tablename__ = "order_change_logs"

    order_id: Mapped[UUID] = mapped_column(
        ForeignKey("production_orders.id", ondelete="CASCADE"), index=True
    )
    field_name: Mapped[str] = mapped_column(String(64))
    old_value: Mapped[str | None] = mapped_column(String(255))
    new_value: Mapped[str | None] = mapped_column(String(255))
    changed_by: Mapped[str | None] = mapped_column(String(128))
    note: Mapped[str | None] = mapped_column(Text)
