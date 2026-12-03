# اطلاعات پایه، مسیر تولید و موجودی (فاز ۲ و ۳)

این سند قرارداد API، قواعد اعتبارسنجی و قالب فایل اکسل را توضیح می‌دهد.

## ۱. الگوی API

همه موجودیت‌ها از یک مسیر متادیتا-محور استفاده می‌کنند تا رفتار یکسان و فرم‌های UI از سرور ساخته شوند:

```text
GET    /api/v1/base-data/meta                 → فهرست موجودیت‌ها + فیلدها (برچسب، نوع، Enum، رابطه)
GET    /api/v1/base-data/summary              → تعداد رکوردهای فعال هر موجودیت
GET    /api/v1/base-data/{resource}           → فهرست با جست‌وجو/فیلتر/صفحه‌بندی
GET    /api/v1/base-data/{resource}/options   → گزینه‌های سبک برای select کلید خارجی
GET    /api/v1/base-data/{resource}/{id}      → یک رکورد
POST   /api/v1/base-data/{resource}           → ایجاد
PATCH  /api/v1/base-data/{resource}/{id}      → ویرایش جزئی
DELETE /api/v1/base-data/{resource}/{id}      → حذف نرم (deleted_at)
```

### موجودیت‌ها

| resource | جدول | ویرایش |
|---|---|---|
| `products` | `products` | ✅ |
| `compounds` | `compounds` | ✅ |
| `lines` | `production_lines` | ✅ |
| `machines` | `machines` | ✅ |
| `molds` | `molds` | ✅ |
| `compatibilities` | `mold_machine_compatibility` | ✅ |
| `capabilities` | `production_capabilities` | ✅ |
| `orders` | `production_orders` | ✅ |
| `stages` | `process_stages` | ✅ |
| `routes` | `product_routes` | ✅ |
| `route-operations` | `route_operations` | ✅ |
| `operation-dependencies` | `operation_dependencies` | ✅ |
| `inputs` | `operation_inputs` | ✅ |
| `locations` | `inventory_locations` | ✅ |
| `receipts` | `material_receipts` | ✅ |
| `balances` | `inventory_balances` | فقط خواندنی (از تراکنش ساخته می‌شود) |
| `transactions` | `inventory_transactions` | فقط خواندنی (از `POST /inventory/transactions`) |
| `import-batches` | `import_batches` | فقط خواندنی |

پارامترهای فهرست: `search`, `page`, `page_size` (حداکثر ۲۰۰), `sort`, `order=asc|desc`, `include_deleted` و فیلترهای اعلام‌شده در `meta` (مثلاً `product_id`, `status`, `is_active`, `location_id`, `item_type`). هر پارامتر ناشناخته ۴۲۲ می‌دهد تا اشتباه تایپی بی‌صدا نادیده گرفته نشود.

پاسخ فهرست:

```json
{ "items": [{ "...": "..." }], "total": 13, "page": 1, "page_size": 25, "pages": 1 }
```

برای کلیدهای خارجی، فیلد `<name>_label` هم برگردانده می‌شود (مثلاً `product_id_label: "FG-1101 — بوش طاق خودرو"`).

## ۲. قواعد اعتبارسنجی سرور

| موجودیت | قاعده |
|---|---|
| همه | کد یکتا؛ فیلد ناشناس در بدنه رد می‌شود (`extra=forbid`) |
| `capabilities` | قالب و پرس باید در «روابط پرس و قالب» فعال باشند؛ `cavities` نباید از حفره‌های قالب بیشتر باشد؛ مواد اولیه نمی‌تواند محصول قابلیت باشد؛ مصرف کامپاند > ۰ نیازمند کامپاند است |
| `compatibilities` | ترکیب قالب + پرس یکتاست |
| `orders` | مقدار > ۰؛ مهلت تحویل نباید پیش از تاریخ سفارش باشد |
| `routes` | ترتیب عملیات یکتاست؛ کد مسیر در هر محصول/نسخه یکتاست |
| `operation-dependencies` | وابستگی به خود ممنوع؛ دو عملیات باید از یک مسیر باشند |
| `inputs` | دقیقاً یکی از «قطعه» یا «کامپاند»؛ مقدار > ۰ |
| `inventory` | موجودی منفی در هیچ محلی مجاز نیست (۴۰۹)؛ مبدا و مقصد انتقال متفاوت |

خطاهای یکتایی به پیام فارسی با ۴۰۹ و خطاهای اعتبارسنجی فیلد به ۴۲۲ نگاشت می‌شوند.

## ۳. مسیر تولید گرافی

- هر مسیر (`product_routes`) عملیات‌های مرتب دارد (`route_operations`).
- `GET /api/v1/base-data/routes/{id}/graph` گراف را برمی‌گرداند: `nodes` (مرحله، ترتیب، مدت استاندارد، ظرفیت، موازی/الزامی) و `edges`.
- اگر وابستگی صریحی ثبت نشده باشد، زنجیره ترتیبی به‌عنوان یال پیشنهادی (`explicit: false`) برگردانده می‌شود.
- ورودی‌های هر عملیات (`operation_inputs`) منبع محاسبه مصرف مواد در فازهای بعدی است؛ ورودی الزامی و جایگزین (`alternative_group`) پشتیبانی می‌شود.

## ۴. موجودی

```text
POST /api/v1/inventory/transactions
{ "transaction_type": "receipt", "item_type": "compound",
  "compound_id": "...", "quantity": 500, "to_location_id": "..." }
```

| نوع | اثر |
|---|---|
| `receipt`, `production` | افزایش موجودی مقصد |
| `issue`, `consumption`, `scrap`, `shipment` | کاهش موجودی مبدا |
| `transfer` | کاهش مبدا و افزایش مقصد |
| `quality_hold` | کاهش فیزیکی و افزایش قرنطینه در همان محل |
| `return_to_production` | کاهش قرنطینه و افزایش فیزیکی |
| `adjustment` | افزایش (مقصد) یا کاهش (مبدا) |

موجودی قابل استفاده = `physical - reserved - quality_hold`. `GET /api/v1/inventory/wip` اشغال انبارهای کنار خط و میانی را نسبت به `capacity_quantity` برمی‌گرداند و محل‌های بالای ۹۰٪ هشدار می‌گیرند.

`POST /api/v1/inventory/receipts/{id}/confirm` یک رسید را تأیید و تراکنش ورود ایجاد می‌کند.

## ۵. ورود اکسل

```text
GET  /api/v1/imports/meta                 → قالب هر موجودیت و ستون‌ها
GET  /api/v1/imports/templates/{resource} → دانلود فایل نمونه (xlsx)
POST /api/v1/imports/{resource}/preview   → اعتبارسنجی بدون تغییر دیتابیس
POST /api/v1/imports/{resource}/commit    → ثبت نهایی + سابقه در import_batches
GET  /api/v1/imports/batches              → سابقه ورود فایل‌ها
```

موجودیت‌های پشتیبانی‌شده: `products`, `compounds`, `machines`, `molds`, `capabilities`, `orders`.

قواعد فایل:

- فقط `xlsx`/`xlsm` تا ۱۰ مگابایت و حداکثر ۵۰۰۰ ردیف.
- سطر اول سرستون است؛ نام ستون فارسی یا انگلیسی (همان قالب دانلودی) پذیرفته می‌شود.
- ستون‌های الزامی هر موجودیت در `/imports/meta` مشخص است؛ نبود آن‌ها کل فایل را با ۴۲۲ رد می‌کند.
- ارقام فارسی، جداکننده هزارگان و تاریخ `YYYY-MM-DD` پشتیبانی می‌شود؛ نام Enum فارسی هم پذیرفته می‌شود.
- ردیف‌های تکراری (کد موجود یا تکرار در همان فایل) رد می‌شوند و بقیه ثبت می‌شوند.
- برای قابلیت‌های تولید، کد محصول/قالب/پرس/کامپاند به رکورد واقعی نگاشت می‌شود، سازگاری قالب و پرس بررسی می‌شود و ردیف با `data_status=unverified` و `source_import_id`/`source_row_number` ذخیره می‌شود.

پاسخ پیش‌نمایش:

```json
{ "resource": "products", "total_rows": 3, "accepted": 2, "rejected": 1,
  "rows": [{ "row": 2, "status": "accepted", "errors": [], "data": { "code": "FG-9..." } },
           { "row": 4, "status": "rejected", "errors": ["ستون «کد» الزامی است."] }] }
```

## ۶. حالت داده (نمونه / واقعی)

```text
GET  /api/v1/system/mode                   → data_source: empty | sample | live | mixed + تعداد رکوردها
POST /api/v1/system/sample-data/load       → بارگذاری داده نمونه (نیازمند SAMPLE_DATA=true)
POST /api/v1/system/sample-data/purge      → پاک‌سازی کامل برای شروع داده واقعی
```

- اگر رکورد واقعی (`is_demo=false`) وجود داشته باشد، هر دو عمل با ۴۰۹ رد می‌شوند تا داده کاربر حذف نشود.
- در `APP_ENV=production` این دو مسیر همیشه ۴۰۳ هستند.
