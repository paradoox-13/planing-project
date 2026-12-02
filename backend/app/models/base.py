import enum as py_enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, MetaData, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# نام‌گذاری ثابت برای Constraint ها تا مهاجرت‌های Alembic قابل پیش‌بینی باشند.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def enum_column(py_enum_class: type[py_enum.Enum], length: int = 32) -> Enum:
    """Enum به‌صورت VARCHAR ذخیره می‌شود تا مهاجرت به PostgreSQL بدون تغییر نوع انجام شود."""
    return Enum(
        py_enum_class,
        native_enum=False,
        length=length,
        values_callable=lambda items: [item.value for item in items],
        validate_strings=True,
    )


class UUIDPrimaryKeyMixin:
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AuditUserMixin:
    created_by: Mapped[str | None] = mapped_column(nullable=True)
    updated_by: Mapped[str | None] = mapped_column(nullable=True)


class VersionMixin:
    """برای Optimistic Locking در ویرایش هم‌زمان چند کاربر."""
    version: Mapped[int] = mapped_column(default=1, nullable=False)


class SoftDeleteMixin:
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
