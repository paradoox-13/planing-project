# راهنمای توسعه

## پیش‌نیازها

- Python 3.12+، Node 22+
- PostgreSQL 16 و Redis برای اجرای کامل (یا Docker Compose)

## اجرای سریع با Docker

```bash
cp .env.example .env                 # اختیاری؛ بدون آن هم پیش‌فرض‌ها اعمال می‌شوند
docker compose up -d --build --wait  # مهاجرت دیتابیس خودکار انجام می‌شود
docker compose run --rm seed         # داده نمونه کامل (یک‌بار)
# داشبورد:        http://localhost:3000/dashboard
# API docs:       http://localhost:8000/api/docs
# از طریق Nginx:  http://localhost:8080
```

`backend` با `backend/docker-entrypoint.sh` بالا می‌آید: تا پاسخ‌دادن PostgreSQL صبر می‌کند،
`alembic upgrade head` را اجرا می‌کند و سپس uvicorn را اجرا می‌کند؛ بنابراین هیچ مرحله دستی
و هیچ ری‌استارت بی‌پایانی لازم نیست. اگر سرویسی بالا نیامد، `docker compose logs <service>`
علت دقیق را چاپ می‌کند.

## اجرای محلی (توسعه)

Backend:

```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
export DATABASE_URL="postgresql+psycopg://pps:pps@localhost:5432/pps"
export DEMO_MODE=false
export SAMPLE_DATA=true
alembic upgrade head
python -m app.demo.seed          # داده نمونه کامل (اختیاری)
uvicorn app.main:app --reload --port 8000
```

Frontend (در ترمینال دوم):

```bash
cd frontend
npm install
BACKEND_INTERNAL_URL=http://127.0.0.1:8000 npm run dev
```

مرورگر: `http://localhost:3000/dashboard`

## داده نمونه در دیتابیس

برای ارائه کامل پروژه با داده نمونه (همه جدول‌ها و همه حالت‌ها):

```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/python -m app.demo.seed          # پاک‌سازی و درج دوباره
.venv/bin/python -m app.demo.seed --check  # تعداد ردیف هر جدول
.venv/bin/python -m app.demo.seed --purge  # حذف کامل داده نمونه
```

سپس بک‌اند را با `DEMO_MODE=false` بالا بیاورید تا داشبورد از همان داده‌های دیتابیس تغذیه شود (`data_source="sample"`).

## بدون دیتابیس (داده آزمایشی در حافظه)

```bash
cd backend && DEMO_MODE=true .venv/bin/uvicorn app.main:app --port 8000
```

داشبورد در این حالت فقط از `app/demo/demo_data.py` تغذیه می‌شود و همه پاسخ‌ها `is_demo=true` و `data_source="demo"` دارند.

## تست داده نمونه

```bash
cd backend && .venv/bin/python -m pytest tests/test_sample_data.py
```

## اطلاعات پایه و موجودی (فاز ۲ و ۳)

```bash
# صفحه‌ها
# /base-data                 فهرست موجودیت‌ها
# /base-data/products        CRUD هر موجودیت (همین الگو برای بقیه)
# /imports                    ورود اکسل + انتخاب حالت داده
# /inventory                 موجودی لحظه‌ای، /inventory/transactions، /inventory/wip

# تست‌های این فاز
cd backend && .venv/bin/python -m pytest tests/test_base_data.py
```

توجه: `python -m app.demo.seed --purge` اگر داده واقعی وجود داشته باشد متوقف می‌شود؛ برای پاک‌سازی اجباری `--force` بدهید.

## تست

```bash
cd backend && .venv/bin/python -m pytest
cd frontend && npm run build       # شامل typecheck
cd frontend && npm run typecheck
cd frontend && npm run verify:jalali   # اعتبارسنجی تبدیل تاریخ شمسی/میلادی
```

## قاعده تاریخ‌ها

- ذخیره‌سازی در دیتابیس و انتقال در API: **میلادی ISO** (`YYYY-MM-DD` / ISO datetime).
- ورود و نمایش در رابط کاربری: **شمسی** (تقویم و ارقام فارسی).
- تبدیل فقط در Frontend و با `src/lib/jalali.ts` انجام می‌شود؛ هیچ تاریخ شمسی‌ای در دیتابیس ذخیره نمی‌شود.

## مهاجرت دیتابیس

```bash
cd backend
alembic revision --autogenerate -m "توضیح تغییر"
alembic upgrade head
alembic downgrade -1
```

قاعده: هیچ تغییری در `app/models` بدون مهاجرت commit نمی‌شود.

## پشتیبان‌گیری

```bash
docker compose exec postgres pg_dump -U pps pps > backups/pps-$(date +%F).sql
docker compose exec -T postgres psql -U pps pps < backups/pps-2026-01-01.sql
```
