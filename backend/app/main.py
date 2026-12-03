import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging

setup_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version=__version__,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
    description="سامانه برنامه‌ریزی تولید کارخانه قطعات خودرو",
)

# `*` یعنی همه مبداها مجاز باشند. در این حالت مرورگر اجازه ارسال
# کوکی/اعتبارنامه را نمی‌دهد، بنابراین allow_credentials باید False باشد.
_allow_all_origins = "*" in settings.cors_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _allow_all_origins else settings.cors_origins,
    allow_credentials=not _allow_all_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """خطاهای پیش‌بینی‌نشده با پیام قابل فهم برای کاربر و لاگ کامل ثبت می‌شوند."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "خطای غیرمنتظره در سرور رخ داد. جزئیات فنی در فایل لاگ ثبت شد.",
            "path": request.url.path,
        },
    )


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": __version__,
        "docs": "/api/docs",
        "health": f"{settings.api_v1_prefix}/health",
    }
