# Production Planning System (PPS)

سامانه تحت وب برنامه‌ریزی تولید کارخانه قطعات خودرو.

📘 **سند جامع سامانه** — قابلیت‌ها، داده‌های ورودی با توضیح هر فیلد، خروجی‌های کوتاه‌مدت و بلندمدت، فرمول‌ها و فناوری‌ها: [docs/SYSTEM_OVERVIEW.md](docs/SYSTEM_OVERVIEW.md)

این مخزن در **فاز صفر/یک** است: ساختار Monorepo، دیتابیس، اسکلت Backend، اسکلت Frontend و داشبورد مدیریتی با داده آزمایشی مستقل. ماژول‌های اطلاعات پایه، مسیر تولید، موجودی و موتور برنامه‌ریزی به‌صورت مرحله‌ای و پس از تأیید ساختار و طراحی اضافه می‌شوند.

## پشته فنی

| لایه | فناوری |
|---|---|
| Frontend | Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, Apache ECharts, TanStack Query/Table |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 |
| Database | PostgreSQL 16 (Alembic برای مهاجرت) |
| Optimization | Google OR-Tools CP-SAT (فاز ۴) |
| Background | Celery + Redis |
| Deployment | Docker, Docker Compose, Nginx |

معماری: **Modular Monolith** — بک‌اند یکپارچه با ماژول‌های مستقل؛ هیچ منطق تجاری مهمی در Frontend پیاده‌سازی نمی‌شود.

## ساختار

```text
production-planning/
├── frontend/            # Next.js App Router + RTL
├── backend/             # FastAPI + SQLAlchemy + Alembic
│   └── app/
│       ├── api/         # لایه HTTP
│       ├── core/        # تنظیمات، اتصال دیتابیس، لاگ
│       ├── models/      # مدل‌های دیتابیس
│       ├── schemas/     # Pydantic
│       ├── repositories/# دسترسی داده
│       ├── services/    # منطق تجاری
│       ├── production/  # فرمول‌های تولید و ظرفیت
│       ├── scheduling/  # موتور برنامه‌ریزی (فاز ۴)
│       ├── demo/        # داده آزمایشی، کاملاً جدا از داده واقعی
│       └── tasks/       # Celery
├── docker/              # Dockerfile ها
├── nginx/
├── docs/
├── scripts/
├── docker-compose.yml
└── .env.example
```

## اجرا با Docker

```bash
# ۱) فایل محیطی (اختیاری ولی توصیه‌شده؛ بدون آن هم پیش‌فرض‌ها اعمال می‌شوند)
cp .env.example .env

# ۲) ساخت و بالا آوردن؛ منتظر سالم شدن سرویس‌ها می‌ماند
docker compose up -d --build --wait

# ۳) درج داده نمونه (یک‌بار)
docker compose run --rm seed
```

- Frontend: `http://localhost:3000`
- API: `http://localhost:8000/api/v1/health`
- از طریق Nginx: `http://localhost:8080`

مهاجرت‌های دیتابیس به‌صورت خودکار توسط `backend/docker-entrypoint.sh` اجرا می‌شوند؛ نیازی به
`docker compose exec backend alembic upgrade head` نیست (این دستور روی کانتینر در حال ری‌استارت هم خطا می‌دهد).

بررسی سلامت استقرار:

```bash
docker compose ps                       # همه سرویس‌ها Up (healthy) باشند
docker compose logs --tail=50 backend   # اگر بک‌اند بالا نیامد، علت اینجاست
curl -s localhost:8000/api/v1/health    # {"status":"ok", ...}
curl -sI localhost:3000/dashboard       # HTTP/1.1 200
```

اگر سرویسی بالا نیامد:

1. `docker compose ps` را ببینید؛ اگر `frontend` یا `backend` در حالت `Restarting` است،
   `docker compose logs backend` یا `docker compose logs frontend` علت واقعی را نشان می‌دهد.
2. اگر بک‌اند پیام «دیتابیس در دسترس نیست» داد، یعنی `POSTGRES_USER`/`POSTGRES_PASSWORD` در `.env`
   با `DATABASE_URL` هم‌خوان نیست یا volume قدیمی با رمز قبلی ساخته شده است:
   `docker compose down -v` و سپس دوباره `up`.
3. اگر پس از تغییر `.env` باز هم خطا بود، volume دیتابیس رمز اولیه را نگه می‌دارد؛ `-v` لازم است.

## اجرا در محیط توسعه (بدون Docker)

Backend:

```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

در حالت توسعه، Frontend درخواست‌های `/api/backend/*` را به بک‌اند پروکسی می‌کند (`BACKEND_INTERNAL_URL`)، بنابراین مرورگر فقط با یک Origin کار می‌کند.

## داده نمونه (اجرای کامل سامانه برای ارائه)

`backend/app/demo/seed.py` همه جدول‌های سامانه را با داده نمونه پر می‌کند تا پروژه بدون هیچ ورود دستی، کامل بالا بیاید و قابل ارائه باشد. داده‌ها به تاریخ اجرا لنگر می‌خورند (۸ روز گذشته تا ۵ روز آینده) و برای هر روز deterministic هستند.

```bash
# با Docker (پیشنهادی)
docker compose up -d --build
docker compose run --rm seed
# یا محلی
cd backend && alembic upgrade head && .venv/bin/python -m app.demo.seed

# شمارش ردیف‌ها و پاک‌سازی
python -m app.demo.seed --check
python -m app.demo.seed --purge
```

پوشش داده نمونه: محصولات و قطعات (نهایی/نیمه‌ساخته/فلزی/مواد اولیه)، کامپاند، خطوط، ۲۱ دستگاه با تمام وضعیت‌ها، قالب‌ها، ماتریس سازگاری، قابلیت‌های تولید (تأییدشده/تأییدنشده)، سفارش‌ها با همه اولویت‌ها و وضعیت‌ها و سفارش چندقلمی، مسیرهای تولید نسخه‌دار با مراحل اختیاری/موازی/جایگزین، وابستگی و ورودی عملیات، انبارها و گردش موجودی، رسید مواد، ImportBatch، تقویم کاری، شیفت‌ها و حضور اپراتور، تعمیرات، ماتریس تعویض، ۹ برنامه در همه وضعیت‌ها، عملیات زمان‌بندی‌شده، رویداد تعویض، PlanningJob، عملکرد واقعی، ضایعات، بازرسی کیفیت، کاربران، تنظیمات و AuditLog.

جمع‌بندی دقیق حالت‌های پوشش‌داده‌شده در [docs/SAMPLE_DATA.md](docs/SAMPLE_DATA.md) آمده است.

### حالت‌های داده

| حالت | تنظیم | منبع داشبورد |
|---|---|---|
| داده نمونه در دیتابیس | `DEMO_MODE=false` (پیش‌فرض) + اجرای seed | جدول‌های واقعی، برچسب «داده نمونه» |
| داده آزمایشی در حافظه | `DEMO_MODE=true` | `app/demo/demo_data.py`، برچسب «داده آزمایشی» |
| داده واقعی کارخانه | `DEMO_MODE=false` و بدون seed | جدول‌های واقعی، برچسب «داده زنده» |

- `SAMPLE_DATA=true` فقط اجازه اجرای اسکریپت seed را می‌دهد و در `APP_ENV=production` ممنوع است.
- داده نمونه در جدول‌هایی که ستون `is_demo` دارند با همان پرچم ذخیره می‌شود و پاسخ API مقدار `data_source` را برمی‌گرداند.

### انتخاب حالت داده از خود برنامه

در صفحه **ورود داده و راه‌اندازی** (`/imports`) دو دکمه وجود دارد:

| دکمه | نتیجه |
|---|---|
| بارگذاری داده نمونه | پاک‌سازی و درج کامل داده نمونه (داشبورد برچسب «داده نمونه» می‌گیرد) |
| پاک‌سازی نمونه و شروع داده واقعی | پایگاه داده خالی می‌شود تا داده واقعی را دستی یا با اکسل وارد کنید |

داده نمونه و داده واقعی با هم مخلوط نمی‌شوند: اگر رکورد واقعی (`is_demo=false`) وجود داشته باشد، سرور بارگذاری/پاک‌سازی نمونه را با خطای ۴۰۹ رد می‌کند تا داده ورودی از دست نرود.

## اطلاعات پایه و موجودی (فاز ۲ و ۳)

| بخش | مسیر UI | موجودیت |
|---|---|---|
| اطلاعات پایه | `/base-data` | فهرست و شمارش همه موجودیت‌ها |
| محصولات و قطعات | `/base-data/products` | `products` |
| سفارشات | `/base-data/orders` | `production_orders` |
| خطوط و پرس‌ها | `/base-data/lines`, `/base-data/machines` | `production_lines`, `machines` |
| قالب‌ها و روابط پرس/قالب | `/base-data/molds`, `/base-data/compatibilities` | `molds`, `mold_machine_compatibility` |
| کامپاند و مواد اولیه | `/base-data/compounds` | `compounds` |
| قابلیت‌های تولید | `/base-data/capabilities` | `production_capabilities` |
| مسیر تولید گرافی | `/base-data/routes` | `product_routes`, `route_operations`, `operation_dependencies`, `operation_inputs` |
| موجودی | `/inventory`, `/inventory/transactions`, `/inventory/wip` | `inventory_balances`, `inventory_transactions`, `material_receipts` |
| ورود اکسل | `/imports` | `import_batches` |

- همه موجودیت‌ها **افزودن، ویرایش و حذف** دارند (حذف نرم برای نگه‌داشتن سابقه).
- موجودی فقط از طریق تراکنش تغییر می‌کند و موجودی منفی رد می‌شود.
- همون‌طور که خواسته شده، مبنای کار همان داده نمونه‌ای است که seed می‌سازد؛ هر رکورد قابل ویرایش است.
- جزئیات API و قالب فایل اکسل: [docs/BASE_DATA.md](docs/BASE_DATA.md)

## برنامه‌ریزی، اجرا و گزارش (فاز ۴ تا ۷)

| بخش | مسیر UI | محتوا |
|---|---|---|
| شیفت‌ها | `/base-data/shifts` | الگوی شیفت با ساعت، استراحت، روزهای کاری، تعداد اپراتور و خط تولید (خالی = مشترک) |
| ظرفیت نیروی انسانی | `/base-data/operator-availability` | تعداد حاضر/غایب هر تاریخ و شیفت |
| تعمیرات و توقفات | `/base-data/maintenance` | توقفات برنامه‌ریزی‌شده/خرابی دستگاه و قالب |
| ماتریس تعویض | `/base-data/setup-matrix` | زمان تعویض هر انتقال محصول/قالب/کامپاند |
| ظرفیت واقعی | `/capacity` | زمان مؤثر هر دستگاه و ظرفیت قطعه هر محصول پس از کسر تعمیرات و کمبود نیرو، به‌همراه شبیه‌سازی سناریو و توزیع CP-SAT بین خطوط |
| برنامه‌ریزی | `/planning` | تولید نسخه، تأیید، ابلاغ، بازنگری، گانت، مقایسه نسخه‌ها، خروجی اکسل/PDF و جابه‌جایی دستی عملیات |
| اجرای تولید | `/execution` | ثبت مقدار سالم/ضایعات/کامپاند با به‌روزرسانی هم‌زمان موجودی |
| گزارش‌ها | `/reports` | OEE، OTIF، نرخ ضایعات، روند روزانه و خروجی اکسل |

- موتور برنامه‌ریزی فعلی **زمان‌بندی با ظرفیت محدود** است (نه حل‌گر بهینه‌ساز): داخل بلوک‌های شیفت، پس از پیش‌نیازها، با زمان تعویض از ماتریس تعویض و بدون اشغال هم‌زمان دستگاه/قالب.
- ظرفیت هر دستگاه از شیفت‌های خط خودش محاسبه می‌شود (شیفت بدون خط مشترک همه خطوط است) و شیفت‌های هم‌پوشان به‌صورت اجتماع زمان کاری در نظر گرفته می‌شوند تا زمان دوبار حساب نشود.
- `POST /capacity/scenario` اثر شیفت اضافه، نیرو، توقف و راندمان را بدون تغییر داده شبیه‌سازی می‌کند و `POST /capacity/balance` با **CP-SAT (OR-Tools)** مقدار سفارش‌های باز را بین خطوط توزیع می‌کند (پیشنهاد تاکتیکی، نه تغییر برنامه).
- `GET /reports/export/plan/{id}/pdf` خروجی PDF فارسی راست‌به‌چپ (فونت وزیرمتن داخل مخزن) می‌دهد.
- `PATCH /planning/plans/{id}/operations/{op_id}` جابه‌جایی دستی عملیات را با کنترل بازه برنامه، شیفت کاری، تداخل دستگاه/قالب و قفل عملیات انجام می‌دهد.
- ثبت تراکنش موجودی **قفل ردیف** (`SELECT … FOR UPDATE`) دارد؛ دو درخواست هم‌زمان موجودی یک قلم را خراب نمی‌کنند.
- عملیات در حال اجرا یا تکمیل‌شده در بازنگری برنامه جابه‌جا نمی‌شود (`is_locked`).
- برنامه‌های ساخته‌شده توسط کاربر «داده واقعی» محسوب می‌شوند و بارگذاری داده نمونه را (طبق قاعده جلوگیری از اختلاط) متوقف می‌کنند.

## وضیعت فازها

فهرست کامل فازها، تحویل‌شدنی‌ها و وضعیت فعلی در [docs/PHASES.md](docs/PHASES.md) و معماری در [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) آمده است.

## هشدار مهم

خروجی موتور برنامه‌ریزی یک زمان‌بندی **امکان‌پذیر** بر اساس داده ثبت‌شده است، نه جواب بهینه اثبات‌شده. تا زمانی که مدل بهینه‌سازی (CP-SAT) و اعتبارسنجی محدودیت‌های واقعی کارخانه تکمیل نشود، خروجی نباید بدون بازبینی کارشناس به‌عنوان «برنامه قطعی کارخانه» ابلاغ شود.
