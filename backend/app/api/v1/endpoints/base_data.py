"""مسیرهای CRUD اطلاعات پایه.

به‌جای تکرار کد برای هر موجودیت، همه از یک مسیر مبتنی بر متادیتا استفاده می‌کنند:
``/base-data/{resource}``. متادیتای فیلدها در ``/base-data/meta`` ارائه می‌شود و
رابط کاربری فرم‌ها و جدول‌ها را از همان می‌سازد.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.services.base_data_service import BaseDataService

router = APIRouter(prefix="/base-data", tags=["base-data"])

LIST_PARAMS = {"search", "page", "page_size", "sort", "order", "include_deleted"}


def _service(session: Session) -> BaseDataService:
    return BaseDataService(session)


@router.get("/meta")
def get_meta(session: Session = Depends(get_session)) -> dict:
    service = _service(session)
    return {"resources": service.meta()}


@router.get("/summary")
def get_summary(session: Session = Depends(get_session)) -> dict:
    return {"items": _service(session).summary()}


@router.get("/{resource}/options")
def get_options(
    resource: str,
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_session),
) -> dict:
    return {"items": _service(session).options(resource, search=search, limit=limit)}


@router.get("/{resource}")
def list_rows(
    resource: str,
    request: Request,
    session: Session = Depends(get_session),
) -> dict:
    service = _service(session)
    spec = service.spec(resource)

    params = request.query_params
    filters = {name: params.get(name) for name in spec.filters if params.get(name) is not None}
    try:
        page = int(params.get("page", 1))
        page_size = int(params.get("page_size", 25))
    except ValueError:
        raise HTTPException(status_code=422, detail="شماره صفحه یا تعداد ردیف معتبر نیست.") from None

    unknown = sorted(set(params.keys()) - LIST_PARAMS - set(spec.filters))
    if unknown:
        raise HTTPException(
            status_code=422,
            detail="پارامتر ناشناخته: " + "، ".join(unknown),
        )

    return service.list_rows(
        resource,
        search=params.get("search"),
        filters=filters,
        sort=params.get("sort"),
        order=params.get("order"),
        page=page,
        page_size=page_size,
        include_deleted=params.get("include_deleted", "false").lower() == "true",
    )


@router.post("/{resource}", status_code=status.HTTP_201_CREATED)
def create_row(
    resource: str,
    payload: dict,
    session: Session = Depends(get_session),
) -> dict:
    service = _service(session)
    try:
        return service.create(resource, payload)
    except ValidationError as error:
        raise HTTPException(status_code=422, detail=_validation_detail(error)) from None


@router.get("/{resource}/{record_id}/graph")
def get_graph(
    resource: str,
    record_id: UUID,
    session: Session = Depends(get_session),
) -> dict:
    """گراف مسیر تولید (فقط برای ``routes``)."""
    if resource != "routes":
        raise HTTPException(status_code=404, detail="گراف فقط برای مسیر تولید تعریف شده است.")
    return _service(session).route_graph(record_id)


@router.get("/{resource}/{record_id}")
def get_row(
    resource: str,
    record_id: UUID,
    session: Session = Depends(get_session),
) -> dict:
    return _service(session).detail(resource, record_id)


@router.patch("/{resource}/{record_id}")
def update_row(
    resource: str,
    record_id: UUID,
    payload: dict,
    session: Session = Depends(get_session),
) -> dict:
    try:
        return _service(session).update(resource, record_id, payload)
    except ValidationError as error:
        raise HTTPException(status_code=422, detail=_validation_detail(error)) from None


@router.delete("/{resource}/{record_id}")
def delete_row(
    resource: str,
    record_id: UUID,
    session: Session = Depends(get_session),
) -> dict:
    return _service(session).delete(resource, record_id)


def _validation_detail(error: ValidationError) -> str:
    parts: list[str] = []
    for item in error.errors():
        location = ".".join(str(part) for part in item.get("loc", ()) if part != "body")
        message = item.get("msg", "مقدار نامعتبر")
        parts.append(f"{location}: {message}" if location else message)
    return "؛ ".join(parts) if parts else "داده ورودی معتبر نیست."
