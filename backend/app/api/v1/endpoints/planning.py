"""مسیرهای برنامه‌ریزی تولید (فاز ۵)."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.schemas.planning import (
    OperationMoveRequest,
    PlanActionRequest,
    PlanGenerateRequest,
    ReplanRequest,
)
from app.services.planning_service import PlanningService

router = APIRouter(prefix="/planning", tags=["planning"])


def _validation_detail(error: ValidationError) -> str:
    parts: list[str] = []
    for item in error.errors():
        location = ".".join(str(part) for part in item.get("loc", ()) if part != "body")
        message = item.get("msg", "مقدار نامعتبر")
        parts.append(f"{location}: {message}" if location else message)
    return "؛ ".join(parts) if parts else "داده ورودی معتبر نیست."


@router.get("/plans")
def list_plans(
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_session),
) -> dict:
    return PlanningService(session).list_plans(limit=limit)


@router.post("/plans", status_code=status.HTTP_201_CREATED)
def generate_plan(
    payload: PlanGenerateRequest,
    session: Session = Depends(get_session),
) -> dict:
    return PlanningService(session).generate(payload)


@router.get("/plans/{plan_id}")
def get_plan(plan_id: UUID, session: Session = Depends(get_session)) -> dict:
    return PlanningService(session).detail(plan_id)


@router.post("/plans/{plan_id}/approve")
def approve_plan(
    plan_id: UUID,
    payload: PlanActionRequest,
    session: Session = Depends(get_session),
) -> dict:
    return PlanningService(session).approve(plan_id, payload.actor)


@router.post("/plans/{plan_id}/release")
def release_plan(plan_id: UUID, session: Session = Depends(get_session)) -> dict:
    return PlanningService(session).release(plan_id)


@router.post("/plans/{plan_id}/replan", status_code=status.HTTP_201_CREATED)
def replan(
    plan_id: UUID,
    payload: ReplanRequest,
    session: Session = Depends(get_session),
) -> dict:
    return PlanningService(session).replan(plan_id, payload)


@router.patch("/plans/{plan_id}/operations/{operation_id}")
def move_operation(
    plan_id: UUID,
    operation_id: UUID,
    payload: OperationMoveRequest,
    session: Session = Depends(get_session),
) -> dict:
    return PlanningService(session).move_operation(plan_id, operation_id, payload.start_at)


@router.get("/plans/{plan_id}/compare")
def compare_plan(
    plan_id: UUID,
    other_id: UUID = Query(...),
    session: Session = Depends(get_session),
) -> dict:
    if plan_id == other_id:
        raise HTTPException(status_code=422, detail="برای مقایسه، دو نسخه متفاوت انتخاب کنید.")
    return PlanningService(session).compare(plan_id, other_id)


@router.get("/jobs")
def list_jobs(
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_session),
) -> dict:
    return PlanningService(session).jobs(limit=limit)
