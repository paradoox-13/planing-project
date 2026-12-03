"""ورود اطلاعات پایه از فایل اکسل.

قالب هر موجودیت در ``IMPORT_DEFINITIONS`` تعریف شده است و همان قالب برای ساخت
فایل نمونه (template) و اعتبارسنجی استفاده می‌شود. تا زمانی که فایل واقعی روابط
پرس و قالب ارائه نشده باشد، ردیف‌های قابلیت تولید با ``unverified`` ثبت می‌شوند.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import HTTPException
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.catalog import (
    Compound,
    Machine,
    Mold,
    MoldMachineCompatibility,
    Product,
    ProductionCapability,
    ProductionLine,
)
from app.models.enums import (
    ImportStatus,
    ItemType,
    LineType,
    MachineStatus,
    MoldStatus,
    OrderStatus,
    Priority,
)
from app.models.inventory import ImportBatch
from app.models.orders import ProductionOrder

MAX_ROWS = 5000

ITEM_TYPE_CHOICES = (
    ("product", "محصول نهایی"),
    ("semi_finished", "نیمه‌ساخته"),
    ("metal_part", "قطعه فلزی"),
    ("raw_material", "مواد اولیه"),
    ("compound", "کامپاند"),
)
LINE_TYPE_CHOICES = (
    ("metal", "فلز"),
    ("preparation", "آماده‌سازی"),
    ("glue", "چسب"),
    ("polymer", "پلیمر"),
    ("finishing", "تکمیل"),
    ("cnc", "سی‌ان‌سی"),
    ("machining", "ماشین‌کاری"),
    ("press", "پرس"),
    ("other", "سایر"),
)
MACHINE_STATUS_CHOICES = (
    ("ready", "آماده به کار"),
    ("running", "در حال تولید"),
    ("reserved", "رزرو شده"),
    ("broken", "خراب"),
    ("repairing", "در تعمیر"),
    ("scheduled_service", "سرویس دوره‌ای"),
    ("out_of_service", "خارج از سرویس"),
    ("inactive", "غیرفعال"),
)
MOLD_STATUS_CHOICES = (
    ("ready", "آماده"),
    ("installed", "نصب‌شده"),
    ("broken", "خراب"),
    ("repairing", "در تعمیر"),
    ("inactive", "غیرفعال"),
)
PRIORITY_CHOICES = (("normal", "عادی"), ("important", "مهم"), ("urgent", "فوری"))
ORDER_STATUS_CHOICES = (
    ("active", "فعال"),
    ("completed", "تکمیل‌شده"),
    ("cancelled", "لغوشده"),
)
CONSUMPTION_BASE_CHOICES = (
    ("per_part", "هر قطعه"),
    ("per_cycle", "هر سیکل"),
    ("per_batch", "هر بچ"),
)


@dataclass(frozen=True)
class ImportField:
    key: str
    header: str
    aliases: tuple[str, ...] = ()
    required: bool = False
    type: str = "text"
    example: Any = ""
    help: str = ""
    choices: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class ImportDefinition:
    resource: str
    label: str
    description: str
    fields: tuple[ImportField, ...]


PRODUCTS_IMPORT = ImportDefinition(
    resource="products",
    label="محصولات",
    description="کد محصول باید یکتا باشد. نوع قلم یکی از مقادیر مجاز است.",
    fields=(
        ImportField("code", "کد", ("code", "کد محصول"), True, "text", "FG-1101"),
        ImportField("name", "نام", ("name", "نام محصول"), True, "text", "بوش طاق خودرو"),
        ImportField("family", "خانواده", ("family", "خانواده محصول"), False, "text", "بوش"),
        ImportField(
            "item_type",
            "نوع قلم",
            ("item_type", "نوع"),
            False,
            "enum",
            "product",
            choices=ITEM_TYPE_CHOICES,
        ),
        ImportField("uom", "واحد", ("uom", "واحد سنجش"), False, "text", "عدد"),
        ImportField("notes", "توضیحات", ("notes",), False, "text", ""),
    ),
)

COMPOUNDS_IMPORT = ImportDefinition(
    resource="compounds",
    label="کامپاند و مواد اولیه",
    description="کد کامپاند یکتاست؛ مقادیر عددی بر حسب کیلوگرم و روز.",
    fields=(
        ImportField("code", "کد", ("code", "کد کامپاند"), True, "text", "CMP-01"),
        ImportField("name", "نام", ("name",), True, "text", "کامپاند EPDM 70"),
        ImportField("uom", "واحد", ("uom",), False, "text", "kg"),
        ImportField("on_hand_quantity", "موجودی فعلی", ("on_hand_quantity",), False, "decimal", 12400),
        ImportField("min_stock_quantity", "حداقل موجودی", ("min_stock_quantity",), False, "decimal", 6000),
        ImportField("lead_time_days", "زمان تأمین (روز)", ("lead_time_days",), False, "int", 21),
        ImportField("default_scrap_rate", "نرخ ضایعات", ("default_scrap_rate",), False, "decimal", 0.015),
    ),
)

MACHINES_IMPORT = ImportDefinition(
    resource="machines",
    label="پرس‌ها و ماشین‌آلات",
    description="کد خط باید از قبل در «خطوط تولید» ثبت شده باشد.",
    fields=(
        ImportField("code", "کد", ("code", "کد دستگاه"), True, "text", "P01"),
        ImportField("name", "نام", ("name",), True, "text", "پرس ۱"),
        ImportField("line_code", "کد خط", ("line_code", "خط"), False, "line_code", "POLYMER"),
        ImportField(
            "machine_type",
            "نوع دستگاه",
            ("machine_type", "نوع"),
            True,
            "enum",
            "press",
            choices=LINE_TYPE_CHOICES,
        ),
        ImportField("capacity_per_hour", "ظرفیت ساعتی", ("capacity_per_hour",), False, "decimal", 190),
        ImportField("capacity_unit", "واحد ظرفیت", ("capacity_unit",), False, "text", "عدد/ساعت"),
        ImportField(
            "status",
            "وضعیت",
            ("status",),
            False,
            "enum",
            "ready",
            choices=MACHINE_STATUS_CHOICES,
        ),
        ImportField("operators_required", "اپراتور مورد نیاز", ("operators_required",), False, "int", 1),
        ImportField("performance_factor", "ضریب عملکرد", ("performance_factor",), False, "decimal", 0.95),
        ImportField("scrap_rate", "نرخ ضایعات", ("scrap_rate",), False, "decimal", 0.02),
    ),
)

MOLDS_IMPORT = ImportDefinition(
    resource="molds",
    label="قالب‌ها",
    description="تعداد حفره باید عددی بزرگ‌تر از صفر باشد.",
    fields=(
        ImportField("code", "کد", ("code", "کد قالب"), True, "text", "MT-101"),
        ImportField("name", "نام", ("name",), True, "text", "قالب بوش طاق"),
        ImportField("cavities", "تعداد حفره", ("cavities", "حفره"), True, "int", 4),
        ImportField("status", "وضعیت", ("status",), False, "enum", "ready", choices=MOLD_STATUS_CHOICES),
        ImportField("physical_sets", "تعداد مجموعه", ("physical_sets",), False, "int", 1),
        ImportField("cycles_used", "سیکل مصرف‌شده", ("cycles_used",), False, "int", 0),
        ImportField("max_cycles", "حداکثر سیکل", ("max_cycles",), False, "int", 300000),
    ),
)

CAPABILITIES_IMPORT = ImportDefinition(
    resource="capabilities",
    label="قابلیت‌های تولید (روابط محصول، قالب و پرس)",
    description=(
        "محصول، قالب و پرس باید از قبل ثبت شده و قالب با پرس سازگار باشد. "
        "ردیف‌ها به‌صورت پیش‌فرض «تأییدنشده» ثبت می‌شوند."
    ),
    fields=(
        ImportField("product_code", "کد محصول", ("product_code", "محصول"), True, "product_code", "FG-1101"),
        ImportField("mold_code", "کد قالب", ("mold_code", "قالب"), True, "mold_code", "MT-101"),
        ImportField("machine_code", "کد پرس", ("machine_code", "پرس"), True, "machine_code", "P01"),
        ImportField("compound_code", "کد کامپاند", ("compound_code", "کامپاند"), False, "compound_code", "CMP-01"),
        ImportField("rubber_code", "کد رابر", ("rubber_code",), False, "text", "R-1101"),
        ImportField("cavities", "تعداد حفره", ("cavities", "حفره"), True, "int", 4),
        ImportField("cycle_time_seconds", "زمان سیکل (ثانیه)", ("cycle_time_seconds",), True, "decimal", 38.5),
        ImportField("compound_consumption", "مصرف کامپاند", ("compound_consumption",), False, "decimal", 0.42),
        ImportField(
            "compound_consumption_base",
            "مبنای مصرف",
            ("compound_consumption_base",),
            False,
            "enum",
            "per_cycle",
            choices=CONSUMPTION_BASE_CHOICES,
        ),
        ImportField("compound_consumption_unit", "واحد مصرف", ("compound_consumption_unit",), False, "text", "kg"),
        ImportField("yield_rate", "راندمان", ("yield_rate",), False, "decimal", 0.98),
        ImportField("scrap_rate", "نرخ ضایعات", ("scrap_rate",), False, "decimal", 0.02),
        ImportField(
            "data_status",
            "وضعیت داده",
            ("data_status",),
            False,
            "enum",
            "unverified",
            choices=(("unverified", "تأییدنشده"), ("verified", "تأییدشده")),
        ),
    ),
)

ORDERS_IMPORT = ImportDefinition(
    resource="orders",
    label="سفارشات تولید",
    description="کد سفارش یکتاست. تاریخ‌ها میلادی و به شکل YYYY-MM-DD وارد شوند.",
    fields=(
        ImportField("order_code", "کد سفارش", ("order_code", "شماره سفارش"), True, "text", "ORD-2501"),
        ImportField("product_code", "کد محصول", ("product_code", "محصول"), True, "product_code", "FG-1101"),
        ImportField("quantity", "مقدار", ("quantity", "تعداد"), True, "decimal", 210000),
        ImportField("order_date", "تاریخ سفارش", ("order_date",), False, "date", "2026-01-01"),
        ImportField("due_date", "مهلت تحویل", ("due_date",), False, "date", "2026-02-01"),
        ImportField("priority", "اولویت", ("priority",), False, "enum", "normal", choices=PRIORITY_CHOICES),
        ImportField("status", "وضعیت", ("status",), False, "enum", "active", choices=ORDER_STATUS_CHOICES),
        ImportField("customer", "مشتری", ("customer",), False, "text", "ایران‌خودرو"),
    ),
)

IMPORT_DEFINITIONS: dict[str, ImportDefinition] = {
    item.resource: item for item in (PRODUCTS_IMPORT, COMPOUNDS_IMPORT, MACHINES_IMPORT, MOLDS_IMPORT, CAPABILITIES_IMPORT, ORDERS_IMPORT)
}


# --------------------------------------------------------------- تحلیل مقدار
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).replace("\u200c", " ").strip()
    return text or None


def _parse_decimal(value: Any) -> Decimal:
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))
    text = _clean_text(value) or ""
    text = text.translate(_DIGITS).replace("٫", ".").replace(",", "").replace("٬", "")
    text = re.sub(r"[^\d.\-]", "", text)
    if not text:
        raise ValueError("عدد وارد نشده است")
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"مقدار «{value}» عدد معتبری نیست") from exc


def _parse_int(value: Any) -> int:
    number = _parse_decimal(value)
    if number != number.to_integral_value():
        raise ValueError(f"مقدار «{value}» باید عدد صحیح باشد")
    return int(number)


def _parse_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _clean_text(value) or ""
    text = text.translate(_DIGITS).replace("/", "-")
    try:
        return date.fromisoformat(text[:10])
    except ValueError as exc:
        raise ValueError(f"تاریخ «{value}» معتبر نیست؛ قالب درست: YYYY-MM-DD") from exc


def _parse_choice(value: Any, choices: tuple[tuple[str, str], ...], label: str) -> str:
    text = (_clean_text(value) or "").translate(_DIGITS)
    normalized = text.lower().replace("ي", "ی").replace("ك", "ک")
    for value_key, value_label in choices:
        if normalized in {
            value_key.lower(),
            value_label.lower().replace("ي", "ی").replace("ك", "ک"),
        }:
            return value_key
    allowed = "، ".join(f"{label} ({key})" for key, label in choices)
    raise ValueError(f"مقدار «{value}» برای {label} مجاز نیست. مقادیر مجاز: {allowed}")


def _normalize_header(value: Any) -> str:
    text = _clean_text(value) or ""
    return re.sub(r"\s+", " ", text).lower().replace("ي", "ی").replace("ك", "ک")


class SpreadsheetImporter:
    def __init__(self, session: Session | None = None) -> None:
        self.session = session

    # ------------------------------------------------------------- خواندن فایل
    def _read_sheet(self, content: bytes) -> list[dict[str, Any]]:
        try:
            workbook = load_workbook(filename=io.BytesIO(content), data_only=True, read_only=True)
        except Exception as exc:  # noqa: BLE001 - فایل نامعتبر
            raise HTTPException(
                status_code=422, detail="فایل ارسالی قابل خواندن نیست. فقط xlsx مجاز است."
            ) from exc

        sheet = workbook.active
        rows = list(sheet.iter_rows(values_only=True))
        workbook.close()
        if not rows:
            raise HTTPException(status_code=422, detail="فایل خالی است.")

        header_row = rows[0]
        headers = [_normalize_header(cell) for cell in header_row]
        data: list[dict[str, Any]] = []
        for raw in rows[1:]:
            if raw is None or all(cell is None or str(cell).strip() == "" for cell in raw):
                continue
            data.append(
                {
                    headers[index]: raw[index]
                    for index in range(min(len(headers), len(raw)))
                    if headers[index]
                }
            )
        return data

    def _map_columns(self, definition: ImportDefinition, headers: set[str]) -> dict[str, str]:
        mapping: dict[str, str] = {}
        for item in definition.fields:
            candidates = {
                _normalize_header(item.header),
                _normalize_header(item.key),
                *(_normalize_header(alias) for alias in item.aliases),
            }
            found = next((candidate for candidate in candidates if candidate in headers), None)
            if found:
                mapping[item.key] = found
        return mapping

    def validate_file(self, definition: ImportDefinition, content: bytes) -> tuple[list[dict[str, Any]], list[str]]:
        rows = self._read_sheet(content)
        if len(rows) > MAX_ROWS:
            raise HTTPException(
                status_code=422,
                detail=f"حداکثر {MAX_ROWS} ردیف در هر فایل مجاز است (فایل {len(rows)} ردیف دارد).",
            )
        headers = set(rows[0].keys()) if rows else set()
        mapping = self._map_columns(definition, headers)
        missing = [
            item.header
            for item in definition.fields
            if item.required and item.key not in mapping
        ]
        if missing:
            raise HTTPException(
                status_code=422,
                detail="ستون‌های الزامی در فایل نیست: " + "، ".join(missing),
            )
        prepared: list[dict[str, Any]] = []
        for row in rows:
            prepared.append({key: row.get(column) for key, column in mapping.items()})
        return prepared, sorted(headers)

    # ------------------------------------------------------------- تحلیل ردیف
    def _parse_row(self, definition: ImportDefinition, raw: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
        values: dict[str, Any] = {}
        errors: list[str] = []
        for item in definition.fields:
            value = raw.get(item.key)
            empty = value is None or (isinstance(value, str) and not value.strip())
            if empty:
                if item.required:
                    errors.append(f"ستون «{item.header}» الزامی است.")
                continue
            try:
                if item.type == "int":
                    values[item.key] = _parse_int(value)
                elif item.type == "decimal":
                    values[item.key] = _parse_decimal(value)
                elif item.type == "date":
                    values[item.key] = _parse_date(value)
                elif item.type == "enum":
                    values[item.key] = _parse_choice(value, item.choices, item.header)
                elif item.type.endswith("_code"):
                    values[item.key] = _clean_text(value)
                else:
                    values[item.key] = _clean_text(value)
            except ValueError as error:
                errors.append(str(error))
        return values, errors

    def _code_lookup(self, model: type, code: str | None) -> Any | None:
        if not code:
            return None
        return self.session.scalars(select(model).where(model.code == code)).first()  # type: ignore[attr-defined]

    def preview(
        self,
        resource: str,
        file_name: str,
        content: bytes,
    ) -> dict[str, Any]:
        definition = self._definition(resource)
        rows, _headers = self.validate_file(definition, content)
        results: list[dict[str, Any]] = []
        seen: set[str] = set()

        for index, raw in enumerate(rows, start=2):
            values, errors = self._parse_row(definition, raw)
            key = self._row_key(definition, values)
            duplicate_in_file = key is not None and key in seen
            if key is not None:
                seen.add(key)
            if not errors and key is not None and self._exists(definition, values):
                errors.append("این رکورد از قبل در سیستم ثبت شده است.")
            if duplicate_in_file:
                errors.append("این رکورد در همین فایل تکراری است.")

            results.append(
                {
                    "row": index,
                    "status": "rejected" if errors else "accepted",
                    "errors": errors,
                    "data": self._display(definition, values),
                }
            )

        accepted = sum(1 for item in results if item["status"] == "accepted")
        return {
            "resource": definition.resource,
            "label": definition.label,
            "file_name": file_name,
            "total_rows": len(results),
            "accepted": accepted,
            "rejected": len(results) - accepted,
            "rows": results,
        }

    def commit(
        self,
        resource: str,
        file_name: str,
        content: bytes,
        user: str | None = None,
    ) -> dict[str, Any]:
        definition = self._definition(resource)
        rows, _headers = self.validate_file(definition, content)

        batch = ImportBatch(
            file_name=file_name,
            sheet_name="Sheet1",
            file_hash=hashlib.sha256(content).hexdigest(),
            row_count=len(rows),
            imported_by=user or "کاربر سیستم",
            notes=definition.label,
            status=ImportStatus.PENDING,
        )
        self.session.add(batch)
        self.session.flush()

        accepted = 0
        rejected = 0
        results: list[dict[str, Any]] = []
        for index, raw in enumerate(rows, start=2):
            values, errors = self._parse_row(definition, raw)
            row_result: dict[str, Any] = {"row": index, "errors": list(errors)}
            if not errors:
                try:
                    with self.session.begin_nested():
                        outcome = self._store(definition, values, batch, index)
                    if outcome is None:
                        errors.append("این رکورد از قبل در سیستم ثبت شده است.")
                    row_result["data"] = outcome or self._display(definition, values)
                except IntegrityError as error:
                    errors.append(self._integrity_message(error))
                except HTTPException as error:
                    errors.append(str(error.detail))
                except ValueError as error:
                    errors.append(str(error))
            if errors:
                rejected += 1
                row_result["status"] = "rejected"
            else:
                accepted += 1
                row_result["status"] = "accepted"
            row_result["errors"] = errors
            results.append(row_result)

        batch.accepted_count = accepted
        batch.rejected_count = rejected
        batch.status = (
            ImportStatus.COMMITTED
            if accepted and not rejected
            else ImportStatus.VALIDATED
            if accepted
            else ImportStatus.REJECTED
        )
        batch.error_report = json.dumps(
            [{"row": item["row"], "errors": item["errors"]} for item in results if item["errors"]],
            ensure_ascii=False,
        )
        self.session.commit()

        return {
            "batch_id": str(batch.id),
            "resource": definition.resource,
            "file_name": file_name,
            "total_rows": len(rows),
            "accepted": accepted,
            "rejected": rejected,
            "status": batch.status.value,
            "rows": results,
        }

    # ------------------------------------------------------------- ذخیره
    def _definition(self, resource: str) -> ImportDefinition:
        definition = IMPORT_DEFINITIONS.get(resource)
        if definition is None:
            raise HTTPException(
                status_code=404,
                detail="ورود اکسل برای این موجودیت پشتیبانی نمی‌شود. "
                + "موجودیت‌های مجاز: "
                + "، ".join(IMPORT_DEFINITIONS),
            )
        return definition

    def _row_key(self, definition: ImportDefinition, values: dict[str, Any]) -> str | None:
        if definition.resource == "capabilities":
            parts = [
                values.get("product_code"),
                values.get("mold_code"),
                values.get("machine_code"),
                values.get("rubber_code") or "",
            ]
            if any(part is None for part in parts[:3]):
                return None
            return "|".join(str(part) for part in parts)
        code = values.get("code") or values.get("order_code")
        return str(code) if code else None

    def _exists(self, definition: ImportDefinition, values: dict[str, Any]) -> bool:
        if definition.resource == "capabilities":
            product = self._code_lookup(Product, values.get("product_code"))
            mold = self._code_lookup(Mold, values.get("mold_code"))
            machine = self._code_lookup(Machine, values.get("machine_code"))
            if not (product and mold and machine):
                return False
            query = select(ProductionCapability).where(
                ProductionCapability.product_id == product.id,
                ProductionCapability.mold_id == mold.id,
                ProductionCapability.machine_id == machine.id,
            )
            rubber = values.get("rubber_code")
            query = query.where(
                ProductionCapability.rubber_code.is_(None)
                if not rubber
                else ProductionCapability.rubber_code == rubber
            )
            return self.session.scalars(query.limit(1)).first() is not None

        if definition.resource == "orders":
            code = values.get("order_code")
            return bool(
                code
                and self.session.scalars(
                    select(ProductionOrder).where(ProductionOrder.order_code == code)
                ).first()
            )

        model = {"products": Product, "compounds": Compound, "machines": Machine, "molds": Mold}[
            definition.resource
        ]
        return self._code_lookup(model, values.get("code")) is not None

    def _store(
        self,
        definition: ImportDefinition,
        values: dict[str, Any],
        batch: ImportBatch,
        row_number: int,
    ) -> dict[str, Any] | None:
        if definition.resource == "products":
            if self._code_lookup(Product, values["code"]):
                return None
            product = Product(
                code=values["code"],
                name=values["name"],
                family=values.get("family"),
                item_type=ItemType(values.get("item_type") or "product"),
                uom=values.get("uom") or "عدد",
                notes=values.get("notes"),
                is_demo=False,
            )
            self.session.add(product)
            return {"code": product.code, "name": product.name}

        if definition.resource == "compounds":
            if self._code_lookup(Compound, values["code"]):
                return None
            compound = Compound(
                code=values["code"],
                name=values["name"],
                uom=values.get("uom") or "kg",
                on_hand_quantity=values.get("on_hand_quantity", Decimal("0")),
                min_stock_quantity=values.get("min_stock_quantity", Decimal("0")),
                lead_time_days=values.get("lead_time_days"),
                default_scrap_rate=values.get("default_scrap_rate", Decimal("0")),
                is_demo=False,
            )
            self.session.add(compound)
            return {"code": compound.code, "name": compound.name}

        if definition.resource == "machines":
            if self._code_lookup(Machine, values["code"]):
                return None
            line = self._code_lookup(ProductionLine, values.get("line_code"))
            if values.get("line_code") and line is None:
                raise ValueError(f"خط «{values['line_code']}» یافت نشد.")
            machine = Machine(
                code=values["code"],
                name=values["name"],
                line_id=line.id if line else None,
                machine_type=LineType(values.get("machine_type") or "other"),
                capacity_per_hour=values.get("capacity_per_hour"),
                capacity_unit=values.get("capacity_unit"),
                status=MachineStatus(values.get("status") or "ready"),
                operators_required=values.get("operators_required", 1),
                performance_factor=values.get("performance_factor", Decimal("1")),
                scrap_rate=values.get("scrap_rate", Decimal("0")),
                is_demo=False,
            )
            self.session.add(machine)
            return {"code": machine.code, "name": machine.name}

        if definition.resource == "molds":
            if self._code_lookup(Mold, values["code"]):
                return None
            mold = Mold(
                code=values["code"],
                name=values["name"],
                cavities=values["cavities"],
                status=MoldStatus(values.get("status") or "ready"),
                physical_sets=values.get("physical_sets", 1),
                cycles_used=values.get("cycles_used", 0),
                max_cycles=values.get("max_cycles"),
                is_demo=False,
            )
            self.session.add(mold)
            return {"code": mold.code, "name": mold.name}

        if definition.resource == "orders":
            if self.session.scalars(
                select(ProductionOrder).where(ProductionOrder.order_code == values["order_code"])
            ).first():
                return None
            product = self._code_lookup(Product, values.get("product_code"))
            if product is None:
                raise ValueError(f"محصول «{values.get('product_code')}» یافت نشد.")
            order_date = values.get("order_date") or date.today()
            order = ProductionOrder(
                order_code=values["order_code"],
                product_id=product.id,
                quantity=values["quantity"],
                order_date=order_date,
                order_month=order_date.replace(day=1),
                due_date=values.get("due_date"),
                priority=Priority(values.get("priority") or "normal"),
                status=OrderStatus(values.get("status") or "active"),
                customer=values.get("customer"),
                is_demo=False,
            )
            self.session.add(order)
            return {"order_code": order.order_code}

        if definition.resource == "capabilities":
            product = self._code_lookup(Product, values.get("product_code"))
            mold = self._code_lookup(Mold, values.get("mold_code"))
            machine = self._code_lookup(Machine, values.get("machine_code"))
            compound = self._code_lookup(Compound, values.get("compound_code"))
            for value, model, label in (
                (product, Product, "محصول"),
                (mold, Mold, "قالب"),
                (machine, Machine, "پرس"),
            ):
                if value is None:
                    raise ValueError(f"{label} «{values.get('product_code')}» یافت نشد.")
            if values.get("compound_code") and compound is None:
                raise ValueError(f"کامپاند «{values['compound_code']}» یافت نشد.")

            compatibility = self.session.scalars(
                select(MoldMachineCompatibility).where(
                    MoldMachineCompatibility.mold_id == mold.id,
                    MoldMachineCompatibility.machine_id == machine.id,
                    MoldMachineCompatibility.is_active.is_(True),
                )
            ).first()
            if compatibility is None:
                raise ValueError(
                    f"قالب {mold.code} با پرس {machine.code} سازگار نیست؛ ابتدا رابطه پرس و قالب را ثبت کنید."
                )
            if values["cavities"] > mold.cavities:
                raise ValueError(
                    f"تعداد حفره ({values['cavities']}) از حفره‌های قالب {mold.code} ({mold.cavities}) بیشتر است."
                )

            rubber = values.get("rubber_code")
            duplicate = self.session.scalars(
                select(ProductionCapability).where(
                    ProductionCapability.product_id == product.id,
                    ProductionCapability.mold_id == mold.id,
                    ProductionCapability.machine_id == machine.id,
                    ProductionCapability.rubber_code.is_(None)
                    if not rubber
                    else ProductionCapability.rubber_code == rubber,
                )
            ).first()
            if duplicate is not None:
                return None

            capability = ProductionCapability(
                product_id=product.id,
                mold_id=mold.id,
                machine_id=machine.id,
                compound_id=compound.id if compound else None,
                rubber_code=rubber,
                cavities=values["cavities"],
                cycle_time_seconds=values["cycle_time_seconds"],
                compound_consumption=values.get("compound_consumption", Decimal("0")),
                compound_consumption_base=values.get("compound_consumption_base") or "per_cycle",
                compound_consumption_unit=values.get("compound_consumption_unit") or "kg",
                yield_rate=values.get("yield_rate", Decimal("0.98")),
                scrap_rate=values.get("scrap_rate", Decimal("0")),
                data_status=values.get("data_status") or "unverified",
                source_import_id=batch.id,
                source_row_number=row_number,
                is_active=True,
            )
            self.session.add(capability)
            return {
                "product": product.code,
                "mold": mold.code,
                "machine": machine.code,
                "data_status": capability.data_status,
            }

        raise ValueError("موجودیت پشتیبانی نمی‌شود.")

    def _integrity_message(self, error: IntegrityError) -> str:
        text = str(getattr(error, "orig", error))
        if "uq_capability" in text:
            return "این ترکیب محصول/قالب/پرس/کد رابر قبلاً ثبت شده است."
        if "UNIQUE" in text.upper() or "unique" in text:
            return "کد تکراری است."
        return "ثبت ردیف به دلیل محدودیت دیتابیس انجام نشد."

    def _display(self, definition: ImportDefinition, values: dict[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in values.items():
            result[key] = value.isoformat() if isinstance(value, (date, datetime)) else (
                float(value) if isinstance(value, Decimal) else value
            )
        return result

    # ------------------------------------------------------------- قالب
    def template(self, resource: str) -> bytes:
        definition = self._definition(resource)
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "داده"
        sheet.sheet_view.rightToLeft = True

        header_fill = PatternFill("solid", fgColor="0F766E")
        for index, item in enumerate(definition.fields, start=1):
            cell = sheet.cell(row=1, column=index, value=item.header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center")
            sheet.column_dimensions[cell.column_letter].width = max(len(item.header) + 6, 14)

        for index, item in enumerate(definition.fields, start=1):
            sheet.cell(row=2, column=index, value=item.example)

        guide = workbook.create_sheet("راهنما")
        guide.sheet_view.rightToLeft = True
        guide.append(["ستون", "الزامی", "نوع", "توضیح"])
        for item in definition.fields:
            choices = "، ".join(label for _key, label in item.choices) if item.choices else ""
            guide.append(
                [
                    item.header,
                    "بله" if item.required else "خیر",
                    item.type,
                    item.help or choices,
                ]
            )
        guide.append([])
        guide.append(["توضیح", definition.description])

        buffer = io.BytesIO()
        workbook.save(buffer)
        return buffer.getvalue()

    def metadata(self) -> list[dict[str, Any]]:
        return [
            {
                "resource": item.resource,
                "label": item.label,
                "description": item.description,
                "fields": [
                    {
                        "key": field.key,
                        "header": field.header,
                        "required": field.required,
                        "type": field.type,
                        "example": field.example if not isinstance(field.example, Decimal) else float(field.example),
                        "choices": [{"value": key, "label": label} for key, label in field.choices],
                    }
                    for field in item.fields
                ],
            }
            for item in IMPORT_DEFINITIONS.values()
        ]


def batch_to_dict(batch: ImportBatch) -> dict[str, Any]:
    return {
        "id": str(batch.id),
        "file_name": batch.file_name,
        "sheet_name": batch.sheet_name,
        "row_count": batch.row_count,
        "accepted_count": batch.accepted_count,
        "rejected_count": batch.rejected_count,
        "status": batch.status.value,
        "imported_by": batch.imported_by,
        "created_at": batch.created_at.isoformat() if batch.created_at else None,
        "notes": batch.notes,
    }
