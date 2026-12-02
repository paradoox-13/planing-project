# معماری سامانه برنامه‌ریزی تولید

## ۱. اصول حاکم

1. **Modular Monolith**: یک بک‌اند FastAPI با ماژول‌های مرزبندی‌شده؛ مهاجرت احتمالی به میکروسرویس بدون بازنویسی منطق.
2. **جدایی کامل منطق از رابط کاربری**: هیچ قاعده تولیدی در Frontend پیاده‌سازی نمی‌شود. Frontend فقط نمایش و ورودی است.
3. **هیچ قاعده‌ای در کد ثابت نیست**: ترتیب مراحل، ظرفیت خطوط، تعداد حفره، زمان سیکل، ضریب عملکرد، درصد ضایعات، تعداد اپراتور، الگوی شیفت، زمان تعویض و واحدها همه از دیتابیس/تنظیمات خوانده می‌شوند.
4. **اعتبارسنجی در سمت سرور**؛ Frontend فقط بازخورد سریع می‌دهد.
5. **قابل حمل بودن دیتابیس**: مدل‌ها با تایپ‌های عمومی SQLAlchemy 2 نوشته شده‌اند (بدون ENUM بومی، بدون تایپ اختصاصی PostgreSQL) تا SQLite برای تست و PostgreSQL برای عملیات با یک کد کار کنند.

## ۲. لایه‌ها

```text
frontend (Next.js App Router)
   │  /api/v1/*  (پروکسی سمت سرور Next در توسعه، Nginx در استقرار)
   ▼
app/api        ← لایه HTTP: مسیرها، پارامترها، پاسخ‌ها
app/schemas    ← قرارداد داده (Pydantic v2)
app/services   ← منطق تجاری (بدون وابستگی به FastAPI)
app/repositories ← دسترسی داده (در فازهای بعدی گسترش می‌یابد)
app/production ← فرمول‌های خالص تولید (ظرفیت، مصرف، محدودیت ورودی)
app/scheduling ← موتور برنامه‌ریزی CP-SAT (فاز ۴)
app/models     ← مدل‌های SQLAlchemy 2 (mapped_column)
app/core       ← تنظیمات، اتصال دیتابیس، لاگ
app/tasks      ← Celery (اجرای سنگین برنامه‌ریزی)
app/demo       ← داده آزمایشی، جدا از داده واقعی
```

قواعد جریان: `api → services → repositories/models`. توابع خالص در `production/` بدون Session کار می‌کنند تا مستقل و تست‌پذیر بمانند.

## ۳. جریان یک درخواست داشبورد

```text
Browser → /api/v1/dashboard/overview?date_from=...&line_code=...
        → Next rewrite / Nginx
        → DashboardService.get_overview(filters)
             ├─ DEMO_MODE=true  → build_demo_overview()  (data_source="demo")
             └─ DEMO_MODE=false → کوئری‌های تجمعی روی PostgreSQL؛ اگر داده نمونه
                                  بارگذاری شده باشد data_source="sample"
        → DashboardOverview (Pydantic)
        → TanStack Query در Frontend
```

## ۴. مدل داده

۵ گروه جدول:

| گروه | جدول‌ها |
|---|---|
| اطلاعات پایه | `products`, `compounds`, `production_lines`, `machines`, `molds`, `mold_machine_compatibility`, `production_capabilities`, `import_batches` |
| سفارش و مسیر | `production_orders`, `production_order_items`, `order_change_logs`, `process_stages`, `product_routes`, `route_operations`, `operation_dependencies`, `operation_inputs` |
| موجودی | `inventory_locations`, `inventory_balances`, `inventory_transactions`, `material_receipts` |
| ظرفیت و نیرو | `shift_definitions`, `operator_availability`, `work_calendars`, `maintenance_events`, `setup_matrix` |
| برنامه و اجرا | `production_plans`, `scheduled_operations`, `setup_events`, `planning_jobs`, `production_actuals`, `scrap_records`, `quality_inspections`, `audit_logs`, `app_settings`, `users` |

تصمیم‌های مهم:

- **UUID به‌عنوان کلید اصلی**: مناسب چندکاربره، بدون وابستگی به sequence و ایمن برای ادغام داده.
- **Enumها به‌صورت VARCHAR** (`native_enum=False`): تغییر مقدار بدون مهاجرت نوع دیتابیس و بدون وابستگی به `CREATE TYPE` در PostgreSQL.
- **موجودی مبتنی بر تراکنش**: `inventory_transactions` مرجع اصلی است؛ `inventory_balances` برای سرعت، اما همیشه از تراکنش‌ها بازسازی‌پذیر است. موجودی قابل استفاده = `physical - reserved - quality_hold`.
- **Soft delete** روی اطلاعات پایه (`deleted_at`) و ممنوعیت حذف فیزیکی رکوردهای دارای سابقه.
- **Optimistic locking**: فیلد `version` در `VersionMixin` برای ویرایش هم‌زمان چند کاربر.
- **ردیابی ورود Excel**: `import_batches` + `source_import_id`/`source_row_number` در `production_capabilities`.

### ۴.۱. نکته الزامی درباره فایل Excel روابط پرس و قالب

فایل واقعی هنوز ارائه نشده است. بنابراین:

- ستون‌ها و واحدها **حدس زده نشده‌اند**؛ مدل `production_capabilities` فعلاً عمومی و انعطاف‌پذیر است.
- هر رکورد فیلد `data_status` دارد که پیش‌فرض آن `unverified` است.
- قبل از پیاده‌سازی نهایی Import و موتور انتخاب پرس/قالب، ساختار واقعی ستون‌ها، واحد زمان سیکل، مبنای مصرف کامپاند و قاعده یکتایی ردیف باید از فایل واقعی استخراج و مستند شود.

## ۵. تفکیک داده آزمایشی از داده واقعی

- منبع واحد داده آزمایشی: `backend/app/demo/demo_data.py` (پایدار و deterministic نسبت به بازه).
- هر پاسخ به‌صورت صریح `is_demo` را برمی‌گرداند و UI برچسب «داده آزمایشی» نشان می‌دهد.
- در `APP_ENV=production` مقدار `DEMO_MODE=true` توسط `Settings` رد می‌شود (اعتبارسنجی مدل تنظیمات).
- `python -m app.demo.seed --purge` فقط رکوردهای `is_demo=True` را حذف می‌کند.

## ۶. پردازش سنگین

برنامه‌ریزی همگام در HTTP اجرا نمی‌شود:

```text
POST /planning/jobs → PlanningJob(Pending) → Celery → Worker → حل CP-SAT
                   → ذخیره وضعیت/هدف/Gap → Frontend با Polling/WebSocket
```

`PlanningJobStatus` مقادیر `pending | running | feasible | optimal | infeasible | unknown | failed | cancelled` را جدا نگه می‌دارد؛ `FEASIBLE` هرگز به‌عنوان جواب بهینه معرفی نمی‌شود.

## ۷. فرمول‌های پایه پیاده‌سازی‌شده

`app/production/capacity.py`:

```text
CyclesPerHour        = 3600 / CycleTimeSeconds
GrossPartsPerHour    = Cavities × CyclesPerHour
RequiredCycles       = CEILING(TargetGoodQty / (Cavities × Yield))
ProductionMinutes    = (RequiredCycles × CycleTime) / PerformanceFactor / 60
PlannedMinutes       = ProductionMinutes + SetupMinutes
MaxOutputFromInputs  = MIN(Available / QtyPerUnit)   ← فقط ورودی‌های الزامی
```

## ۸. امنیت و استقرار

- هر ماژول احراز هویت/مجوز در فاز مربوطه با نقش‌های سند پیاده می‌شود؛ ساختار `users` و `audit_logs` از ابتدا موجود است.
- در عملیات: HTTPS، Cookie امن، کنترل دسترسی سمت سرور.
- Docker Compose: `frontend`, `backend`, `postgres`, `redis`, `celery-worker`, `nginx` با Volume مستقل برای داده دیتابیس و فایل‌های ورودی.
