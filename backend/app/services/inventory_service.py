"""منطق موجودی و گردش مواد (فاز ۳).

موجودی از تراکنش‌ها ساخته می‌شود: هر تراکنش مانده مبدا/مقصد را به‌روز می‌کند و
موجودی فیزیکی هرگز منفی نمی‌ماند.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.base import utcnow
from app.models.enums import ItemType, LocationType, TransactionType
from app.models.inventory import (
    InventoryBalance,
    InventoryLocation,
    InventoryTransaction,
    MaterialReceipt,
)
from app.schemas.base_data import TransactionCreate


def locked_balance_statement(
    location_id: uuid.UUID,
    item_type: ItemType,
    product_id: uuid.UUID | None,
    compound_id: uuid.UUID | None,
) -> Select:
    """مانده یک قلم در یک محل را با قفل ردیف می‌خواند.

    بدون ``FOR UPDATE`` دو درخواست هم‌زمان می‌توانند موجودی یکسان را بخوانند و
    هر دو بر مبنای مقدار قدیمی بنویسند (lost update). قفل ردیف این حالت را
    سریال می‌کند؛ در SQLite این عبارت نادیده گرفته می‌شود و قفل نوشتن دیتابیس
    همان کار را انجام می‌دهد.
    """
    query = select(InventoryBalance).where(
        InventoryBalance.location_id == location_id,
        InventoryBalance.item_type == item_type,
    )
    query = query.where(
        InventoryBalance.product_id.is_(None)
        if product_id is None
        else InventoryBalance.product_id == product_id
    )
    query = query.where(
        InventoryBalance.compound_id.is_(None)
        if compound_id is None
        else InventoryBalance.compound_id == compound_id
    )
    return query.with_for_update()


class InventoryService:
    def __init__(self, session: Session) -> None:
        self.session = session

    # ------------------------------------------------------------- قفل‌ها
    def _lock_locations(self, location_ids: list[uuid.UUID]) -> None:
        """قفل ردیف محل‌های درگیر، به ترتیب ثابت شناسه تا بن‌بست رخ ندهد.

        قفل محل پیش از خواندن مانده گرفته می‌شود؛ بنابراین ساخت هم‌زمان مانده برای
        یک (محل، قلم) هم سریال می‌شود، نه فقط به‌روزرسانی مانده موجود.
        """
        for location_id in sorted(set(location_ids), key=str):
            self.session.execute(
                select(InventoryLocation.id)
                .where(InventoryLocation.id == location_id)
                .with_for_update()
            )

    # ------------------------------------------------------------- مانده
    def _balance(
        self,
        location_id: uuid.UUID,
        item_type: ItemType,
        product_id: uuid.UUID | None,
        compound_id: uuid.UUID | None,
        *,
        physical: Decimal = Decimal("0"),
        hold: Decimal = Decimal("0"),
        reserved: Decimal = Decimal("0"),
    ) -> InventoryBalance:
        query = locked_balance_statement(location_id, item_type, product_id, compound_id)

        balance = self.session.scalars(query.limit(1)).first()
        if balance is None:
            balance = InventoryBalance(
                location_id=location_id,
                item_type=item_type,
                product_id=product_id,
                compound_id=compound_id,
                physical_quantity=Decimal("0"),
                reserved_quantity=Decimal("0"),
                quality_hold_quantity=Decimal("0"),
                in_transit_quantity=Decimal("0"),
            )
            self.session.add(balance)
            try:
                # اگر درخواست دیگری هم‌زمان همین مانده را ساخته باشد، یکتایی
                # (محل، قلم) جلوی رکورد تکراری را می‌گیرد؛ در آن حالت مانده
                # ثبت‌شده توسط درخواست دیگر را با قفل می‌خوانیم.
                with self.session.begin_nested():
                    self.session.flush()
            except IntegrityError:
                self.session.expunge(balance)
                balance = self.session.scalars(query.limit(1)).first()
                if balance is None:
                    raise HTTPException(
                        status_code=409,
                        detail="ثبت هم‌زمان موجودی ممکن نشد؛ دوباره تلاش کنید.",
                    ) from None

        balance.physical_quantity = Decimal(balance.physical_quantity) + physical
        balance.quality_hold_quantity = Decimal(balance.quality_hold_quantity) + hold
        balance.reserved_quantity = Decimal(balance.reserved_quantity) + reserved
        balance.last_movement_at = utcnow()

        if balance.physical_quantity < 0:
            raise HTTPException(
                status_code=409,
                detail="موجودی این قلم در محل مبدا کافی نیست. عملیات ثبت نشد.",
            )
        if balance.quality_hold_quantity < 0:
            balance.quality_hold_quantity = Decimal("0")
        return balance

    # ------------------------------------------------------------- تراکنش
    def create_transaction(self, payload: TransactionCreate) -> dict[str, Any]:
        quantity = Decimal(payload.quantity)
        product_id = payload.product_id
        compound_id = payload.compound_id

        if payload.item_type == ItemType.COMPOUND and compound_id is None:
            raise HTTPException(
                status_code=422, detail="برای قلم از نوع کامپاند، انتخاب کامپاند الزامی است."
            )

        location_ids = [
            location_id
            for location_id in (payload.from_location_id, payload.to_location_id)
            if location_id is not None
        ]
        for location_id in location_ids:
            if self.session.get(InventoryLocation, location_id) is None:
                raise HTTPException(status_code=422, detail="محل نگهداری انتخاب‌شده یافت نشد.")

        kind = payload.transaction_type

        # قفل محل‌ها پیش از هر خواندن/نوشتن مانده؛ برای انتقال هر دو محل با هم.
        self._lock_locations(location_ids)

        if kind == TransactionType.TRANSFER:
            self._balance(
                payload.from_location_id,  # type: ignore[arg-type]
                payload.item_type,
                product_id,
                compound_id,
                physical=-quantity,
            )
            self._balance(
                payload.to_location_id,  # type: ignore[arg-type]
                payload.item_type,
                product_id,
                compound_id,
                physical=quantity,
            )
        elif kind in {
            TransactionType.ISSUE,
            TransactionType.CONSUMPTION,
            TransactionType.SCRAP,
            TransactionType.SHIPMENT,
        }:
            self._balance(
                payload.from_location_id,  # type: ignore[arg-type]
                payload.item_type,
                product_id,
                compound_id,
                physical=-quantity,
            )
        elif kind in {
            TransactionType.RECEIPT,
            TransactionType.PRODUCTION,
        }:
            self._balance(
                payload.to_location_id,  # type: ignore[arg-type]
                payload.item_type,
                product_id,
                compound_id,
                physical=quantity,
            )
        elif kind == TransactionType.QUALITY_HOLD:
            self._balance(
                payload.from_location_id,  # type: ignore[arg-type]
                payload.item_type,
                product_id,
                compound_id,
                physical=-quantity,
                hold=quantity,
            )
        elif kind == TransactionType.RETURN_TO_PRODUCTION:
            self._balance(
                payload.to_location_id,  # type: ignore[arg-type]
                payload.item_type,
                product_id,
                compound_id,
                physical=quantity,
                hold=-quantity,
            )
        elif kind == TransactionType.ADJUSTMENT:
            if payload.to_location_id is not None:
                self._balance(
                    payload.to_location_id,
                    payload.item_type,
                    product_id,
                    compound_id,
                    physical=quantity,
                )
            else:
                self._balance(
                    payload.from_location_id,  # type: ignore[arg-type]
                    payload.item_type,
                    product_id,
                    compound_id,
                    physical=-quantity,
                )

        transaction = InventoryTransaction(
            transaction_type=kind,
            item_type=payload.item_type,
            product_id=product_id,
            compound_id=compound_id,
            quantity=quantity,
            from_location_id=payload.from_location_id,
            to_location_id=payload.to_location_id,
            occurred_at=payload.occurred_at or utcnow(),
            reference=payload.reference,
            notes=payload.notes,
        )
        self.session.add(transaction)
        self.session.flush()
        return self._serialize(transaction)

    def confirm_receipt(self, receipt_id: uuid.UUID) -> dict[str, Any]:
        receipt = self.session.get(MaterialReceipt, receipt_id)
        if receipt is None:
            raise HTTPException(status_code=404, detail="دریافت مورد نظر یافت نشد.")
        if receipt.is_confirmed:
            raise HTTPException(status_code=409, detail="این دریافت قبلاً تأیید شده است.")
        if receipt.location_id is None:
            raise HTTPException(
                status_code=422,
                detail="برای تأیید دریافت، محل تخلیه باید مشخص باشد.",
            )

        payload = TransactionCreate(
            transaction_type=TransactionType.RECEIPT,
            item_type=receipt.item_type,
            product_id=receipt.product_id,
            compound_id=receipt.compound_id,
            quantity=receipt.quantity,
            to_location_id=receipt.location_id,
            occurred_at=receipt.expected_at,
            reference=f"receipt:{receipt.id}",
            notes=receipt.notes,
        )
        transaction = self.create_transaction(payload)
        receipt.is_confirmed = True
        receipt.arrived_at = utcnow()
        self.session.flush()
        return {"receipt_id": str(receipt.id), "transaction": transaction}

    # ------------------------------------------------------------- گزارش‌ها
    def _serialize(self, transaction: InventoryTransaction) -> dict[str, Any]:
        return {
            "id": str(transaction.id),
            "transaction_type": transaction.transaction_type.value,
            "item_type": transaction.item_type.value,
            "product_id": str(transaction.product_id) if transaction.product_id else None,
            "compound_id": str(transaction.compound_id) if transaction.compound_id else None,
            "quantity": float(transaction.quantity),
            "from_location_id": str(transaction.from_location_id)
            if transaction.from_location_id
            else None,
            "to_location_id": str(transaction.to_location_id) if transaction.to_location_id else None,
            "occurred_at": transaction.occurred_at.isoformat() if transaction.occurred_at else None,
            "reference": transaction.reference,
            "notes": transaction.notes,
        }

    def wip_status(self) -> list[dict[str, Any]]:
        """ظرفیت و اشغال انبارهای کنار خط و میانی."""
        locations = list(
            self.session.scalars(
                select(InventoryLocation)
                .where(
                    InventoryLocation.deleted_at.is_(None),
                    InventoryLocation.location_type.in_(
                        [LocationType.LINE, LocationType.WIP_WAREHOUSE]
                    ),
                )
                .order_by(InventoryLocation.sequence)
            )
        )

        items: list[dict[str, Any]] = []
        for location in locations:
            used = self.session.scalar(
                select(func.coalesce(func.sum(InventoryBalance.physical_quantity), 0)).where(
                    InventoryBalance.location_id == location.id
                )
            ) or Decimal("0")
            capacity = Decimal(location.capacity_quantity or 0)
            utilization = float(used) / float(capacity) if capacity > 0 else None
            items.append(
                {
                    "location_id": str(location.id),
                    "code": location.code,
                    "name": location.name,
                    "location_type": location.location_type.value,
                    "capacity_quantity": float(capacity),
                    "used_quantity": float(used),
                    "uom": location.uom,
                    "utilization": utilization,
                    "is_quality_hold": location.is_quality_hold,
                }
            )
        return items

    def summary(self) -> dict[str, Any]:
        physical = self.session.scalar(
            select(func.coalesce(func.sum(InventoryBalance.physical_quantity), 0))
        ) or Decimal("0")
        hold = self.session.scalar(
            select(func.coalesce(func.sum(InventoryBalance.quality_hold_quantity), 0))
        ) or Decimal("0")
        balances_count = int(
            self.session.scalar(select(func.count()).select_from(InventoryBalance)) or 0
        )
        transactions_count = int(
            self.session.scalar(select(func.count()).select_from(InventoryTransaction)) or 0
        )
        pending_receipts = int(
            self.session.scalar(
                select(func.count())
                .select_from(MaterialReceipt)
                .where(MaterialReceipt.is_confirmed.is_(False))
            )
            or 0
        )
        locations_count = int(
            self.session.scalar(
                select(func.count())
                .select_from(InventoryLocation)
                .where(InventoryLocation.deleted_at.is_(None))
            )
            or 0
        )
        wip = self.wip_status()
        near_capacity = [
            item["name"]
            for item in wip
            if item["utilization"] is not None and item["utilization"] >= 0.9
        ]
        return {
            "physical_total": float(physical),
            "quality_hold_total": float(hold),
            "balances": balances_count,
            "transactions": transactions_count,
            "pending_receipts": pending_receipts,
            "locations": locations_count,
            "near_capacity_locations": near_capacity,
            "today": date.today().isoformat(),
        }
