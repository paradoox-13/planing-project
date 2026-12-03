"""ورود داده اطلاعات پایه از فایل اکسل.

چرخه کار: دریافت قالب → تکمیل فایل → پیش‌نمایش/اعتبارسنجی → ثبت نهایی.
پیش‌نمایش هیچ تغییری در دیتابیس نمی‌دهد.
"""

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.models.inventory import ImportBatch
from app.services.base_data_import import SpreadsheetImporter, batch_to_dict

router = APIRouter(prefix="/imports", tags=["imports"])

MAX_BYTES = 10 * 1024 * 1024


async def _read_upload(file: UploadFile) -> bytes:
    if not file.filename:
        raise HTTPException(status_code=422, detail="فایلی ارسال نشده است.")
    if not file.filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=422, detail="فقط فایل اکسل با پسوند xlsx پذیرفته می‌شود.")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=422, detail="فایل خالی است.")
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="حجم فایل بیش از ۱۰ مگابایت است.")
    return content


@router.get("/meta")
def get_import_meta() -> dict:
    return {"items": SpreadsheetImporter().metadata()}


@router.get("/templates/{resource}")
def download_template(resource: str) -> Response:
    content = SpreadsheetImporter().template(resource)
    filename = f"template-{resource}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{resource}/preview")
async def preview_import(
    resource: str,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> dict:
    content = await _read_upload(file)
    return SpreadsheetImporter(session).preview(resource, file.filename or "upload.xlsx", content)


@router.post("/{resource}/commit")
async def commit_import(
    resource: str,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> dict:
    content = await _read_upload(file)
    return SpreadsheetImporter(session).commit(
        resource, file.filename or "upload.xlsx", content
    )


@router.get("/batches")
def list_batches(
    limit: int = Query(default=25, ge=1, le=200),
    resource: str | None = Query(default=None),
    session: Session = Depends(get_session),
) -> dict:
    query = select(ImportBatch).order_by(ImportBatch.created_at.desc()).limit(limit)
    batches = list(session.scalars(query))
    return {
        "items": [
            batch_to_dict(batch)
            for batch in batches
            if resource is None or batch.notes == _resource_label(resource)
        ]
    }


def _resource_label(resource: str) -> str:
    from app.services.base_data_import import IMPORT_DEFINITIONS

    definition = IMPORT_DEFINITIONS.get(resource)
    return definition.label if definition else resource
