import json
from functools import lru_cache
from typing import Annotated

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """تنظیمات مرکزی برنامه. تمام مقادیر از متغیرهای محیطی یا فایل .env خوانده می‌شوند."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Production Planning System"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "dev-only-change-me"

    # داده آزمایشی در حافظه (بدون دیتابیس). برای نمایش با داده نمونه دیتابیس،
    # DEMO_MODE=false بگذارید و SAMPLE_DATA را فعال نگه دارید.
    demo_mode: bool = False
    # اجازه درج/پاک‌سازی داده نمونه در دیتابیس با `python -m app.demo.seed`.
    sample_data: bool = True

    timezone: str = "Asia/Tehran"
    database_url: str = "postgresql+psycopg://pps:pps@localhost:5432/pps"
    redis_url: str = "redis://localhost:6379/0"

    # هر دو شکل پذیرفته می‌شود:
    #   CORS_ORIGINS=["*"]
    #   CORS_ORIGINS=http://localhost:3000,http://localhost:8080
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8080",
    ]

    log_level: str = "INFO"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_origins(cls, value: object) -> object:
        if isinstance(value, str):
            raw = value.strip()
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError as exc:  # pragma: no cover - خطای تنظیمات
                    raise ValueError(
                        'CORS_ORIGINS باید آرایه JSON مثل ["*"] یا فهرست جدا شده با کاما باشد'
                    ) from exc
                if not isinstance(parsed, list):
                    raise ValueError('CORS_ORIGINS باید آرایه JSON باشد، مثل ["*"]')
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [item.strip() for item in raw.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def _forbid_demo_in_production(self) -> "Settings":
        if self.app_env == "production" and self.demo_mode:
            raise ValueError("DEMO_MODE باید در محیط production غیرفعال باشد")
        if self.app_env == "production" and self.sample_data:
            raise ValueError("SAMPLE_DATA باید در محیط production غیرفعال باشد")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
