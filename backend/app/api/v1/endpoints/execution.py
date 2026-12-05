"""اجرای تولید، ثبت واقعی، ضایعات و کیفیت (فاز ۶)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.schemas.planning import ActualCreate, InspectionCreate, OperationStatusUpdate
from app.services.execution_service import ExecutionService

router = APIRouter(prefix="/execution", tags=["execution"])


@router.get("/operations")
def list_operations(
    plan_id: UUID | None = Query(default=None),
    limit: int = Query(default=300, ge=1, le=1000),
    session: Session = Depends(get_session),
) -> dict:
    return ExecutionService(session).operations(plan_id=plan_id, limit=limit)


@router.patch("/operations/{operation_id}/status")
def update_operation_status(
    operation_id: UUID,
    payload: OperationStatusUpdate,
    session: Session = Depends(get_session),
) -> dict:
    return ExecutionService(session).set_operation_status(
        operation_id, payload.status, payload.notes
    )


@router.get("/summary")
def get_summary(session: Session = Depends(get_session)) -> dict:
    return ExecutionService(session).summary()


@router.get("/actuals")
def list_actuals(
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_session),
) -> dict:
    return ExecutionService(session).actuals(limit=limit)


@router.post("/actuals", status_code=status.HTTP_201_CREATED)
def create_actual(
    payload: ActualCreate,
    session: Session = Depends(get_session),
) -> dict:
    return ExecutionService(session).record_actual(payload)


@router.get("/inspections")
def list_inspections(
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_session),
) -> dict:
    return ExecutionService(session).inspections(limit=limit)


@router.post("/inspections", status_code=status.HTTP_201_CREATED)
def create_inspection(
    payload: InspectionCreate,
    session: Session = Depends(get_session),
) -> dict:
    return ExecutionService(session).create_inspection(payload)
