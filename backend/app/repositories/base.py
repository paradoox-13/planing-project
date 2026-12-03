"""دسترسی داده عمومی برای اطلاعات پایه.

یک پیاده‌سازی واحد برای همه موجودیت‌ها: فیلتر، جست‌وجو، مرتب‌سازی، صفحه‌بندی،
حذف نرم و تبدیل ردیف به دیکشنری قابل سریال‌سازی JSON.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Sequence

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models.base import utcnow


def serialize_value(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, enum.Enum):
        return value.value
    return value


def display_label(obj: Any) -> str:
    """برچسب خوانا برای کلیدهای خارجی در رابط کاربری."""
    if obj is None:
        return ""
    code = getattr(obj, "code", None) or getattr(obj, "order_code", None)
    name = getattr(obj, "name", None)
    if code and name:
        return f"{code} — {name}"
    if name:
        return str(name)
    if code:
        return str(code)
    return str(getattr(obj, "id", ""))


class CrudRepository:
    def __init__(self, session: Session, model: type) -> None:
        self.session = session
        self.model = model

    # ------------------------------------------------------------- کمکی‌ها
    @property
    def column_names(self) -> list[str]:
        return [column.key for column in self.model.__table__.columns]

    def _column(self, name: str):
        return self.model.__table__.columns[name]

    def _apply_soft_delete_filter(self, query: Select, include_deleted: bool) -> Select:
        if not include_deleted and "deleted_at" in self.column_names:
            query = query.where(self._column("deleted_at").is_(None))
        return query

    def base_query(self, include_deleted: bool = False) -> Select:
        return self._apply_soft_delete_filter(select(self.model), include_deleted)

    # ------------------------------------------------------------- خواندن
    def get(self, record_id: uuid.UUID, include_deleted: bool = False) -> Any | None:
        query = self.base_query(include_deleted).where(self._column("id") == record_id)
        return self.session.scalars(query.limit(1)).first()

    def list(
        self,
        *,
        search: str | None = None,
        search_fields: Sequence[str] = (),
        filters: dict[str, Any] | None = None,
        sort: str | None = None,
        descending: bool = False,
        page: int = 1,
        page_size: int = 25,
        include_deleted: bool = False,
    ) -> tuple[list[Any], int]:
        query = self.base_query(include_deleted)

        if search and search_fields:
            pattern = f"%{search.strip().lower()}%"
            conditions = [
                func.lower(self._column(name)).like(pattern)
                for name in search_fields
                if name in self.column_names
            ]
            if conditions:
                query = query.where(or_(*conditions))

        for name, value in (filters or {}).items():
            if value is None or value == "":
                continue
            if name not in self.column_names:
                continue
            query = query.where(self._column(name) == value)

        total = self.session.scalar(
            select(func.count()).select_from(query.order_by(None).subquery())
        ) or 0

        if sort and sort in self.column_names:
            column = self._column(sort)
            query = query.order_by(column.desc() if descending else column.asc())
        else:
            query = query.order_by(self._column("created_at").desc())

        query = query.offset(max(page - 1, 0) * page_size).limit(page_size)
        return list(self.session.scalars(query).all()), int(total)

    # ------------------------------------------------------------- نوشتن
    def create(self, data: dict[str, Any]) -> Any:
        record = self.model(**data)
        self.session.add(record)
        self.session.flush()
        return record

    def update(self, record: Any, data: dict[str, Any]) -> Any:
        for key, value in data.items():
            if key in self.column_names:
                setattr(record, key, value)
        if "updated_at" in self.column_names:
            record.updated_at = utcnow()
        self.session.flush()
        return record

    def delete(self, record: Any) -> None:
        """حذف نرم اگر ستون deleted_at وجود داشته باشد، وگرنه حذف فیزیکی."""
        if "deleted_at" in self.column_names:
            record.deleted_at = utcnow()
            self.session.flush()
            return
        self.session.delete(record)
        self.session.flush()

    # ------------------------------------------------------------- خروجی
    def serialize(self, record: Any, relations: dict[str, str] | None = None) -> dict[str, Any]:
        data: dict[str, Any] = {
            name: serialize_value(getattr(record, name)) for name in self.column_names
        }
        for column_name, attribute in (relations or {}).items():
            related = getattr(record, attribute, None)
            data[f"{column_name}_label"] = display_label(related) if related is not None else None
        return data
