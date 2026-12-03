"""موجودی و گردش مواد (فاز ۳)."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.schemas.base_data import TransactionCreate
from app.services.inventory_service import InventoryService

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("/summary")
def get_summary(session: Session = Depends(get_session)) -> dict:
    return InventoryService(session).summary()


@router.get("/wip")
def get_wip_status(session: Session = Depends(get_session)) -> dict:
    items = InventoryService(session).wip_status()
    return {
        "items": items,
        "near_capacity": [item["name"] for item in items if (item["utilization"] or 0) >= 0.9],
    }


@router.post("/transactions", status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate,
    session: Session = Depends(get_session),
) -> dict:
    return InventoryService(session).create_transaction(payload)


@router.post("/receipts/{receipt_id}/confirm")
def confirm_receipt(
    receipt_id: UUID,
    session: Session = Depends(get_session),
) -> dict:
    return InventoryService(session).confirm_receipt(receipt_id)
