#!/bin/sh
# نقطه ورود کانتینر بک‌اند:
#   ۱) تا آماده شدن دیتابیس صبر می‌کند (به‌جای ری‌استارت بی‌پایان)
#   ۲) مهاجرت‌های Alembic را اجرا می‌کند
#   ۳) دستور اصلی (uvicorn یا seed) را اجرا می‌کند
set -eu

echo "[entrypoint] DATABASE_URL=${DATABASE_URL:-<تنظیم نشده>}"

python - <<'PY'
import os
import sys
import time

from sqlalchemy import create_engine, text

url = os.environ.get("DATABASE_URL", "")
if not url:
    print("[entrypoint] خطا: DATABASE_URL تنظیم نشده است.", file=sys.stderr)
    sys.exit(1)

deadline = time.time() + 60
last_error: object = None
while time.time() < deadline:
    try:
        engine = create_engine(url, pool_pre_ping=True)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        print("[entrypoint] اتصال به دیتابیس برقرار شد.")
        sys.exit(0)
    except Exception as exc:  # noqa: BLE001 - هر خطای اتصال یعنی «هنوز آماده نیست»
        last_error = exc
        time.sleep(2)

print(f"[entrypoint] خطا: دیتابیس در دسترس نیست: {last_error}", file=sys.stderr)
print(
    "[entrypoint] راهنما: docker compose logs postgres را ببینید و مطمئن شوید "
    "POSTGRES_USER/POSTGRES_PASSWORD در .env با DATABASE_URL هم‌خوان است.",
    file=sys.stderr,
)
sys.exit(1)
PY

echo "[entrypoint] اجرای مهاجرت‌های دیتابیس..."
alembic upgrade head

echo "[entrypoint] اجرای دستور: $*"
exec "$@"
