# داده نمونه

هدف: بالا آمدن کامل سامانه با داده واقع‌نما برای ارائه، بدون هیچ ورود دستی. داده نمونه از داده واقعی کارخانه جدا است، در جدول‌های واقعی ذخیره می‌شود و با یک دستور پاک می‌شود.

## دستورها

```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/python -m app.demo.seed          # پاک‌سازی و درج دوباره
.venv/bin/python -m app.demo.seed --check  # تعداد ردیف هر جدول
.venv/bin/python -m app.demo.seed --purge  # حذف کامل داده نمونه
```

با Docker:

```bash
docker compose up -d --build
docker compose run --rm seed
```

پیش‌نیازها:

- `APP_ENV` نباید `production` باشد (اسکریپت در production اجرا نمی‌شود).
- `SAMPLE_DATA=true` (پیش‌فرض) یا سوئیچ `--force`.
- پس از seed، بک‌اند را با `DEMO_MODE=false` اجرا کنید تا داشبورد از دیتابیس تغذیه شود.

## لنگر زمانی

داده‌ها به تاریخ اجرا لنگر می‌خورند: ۸ روز گذشته و ۵ روز آینده. جمعه‌ها تعطیل هفتگی هستند و تقویم کاری ۳۰ روز قبل تا ۳۰ روز بعد پر می‌شود. خروجی برای هر تاریخ deterministic است (random با seed ثابت).

## پوشش جدول‌ها (۳۵ جدول)

| گروه | جدول‌ها |
|---|---|
| کاتالوگ | `products` (نهایی، نیمه‌ساخته، فلزی، مواد اولیه)، `compounds`، `production_lines` (۸ خط، یکی غیرفعال)، `machines` (۲۱ دستگاه)، `molds`، `mold_machine_compatibility`، `production_capabilities` |
| سفارش | `production_orders`، `production_order_items`، `order_change_logs` |
| مسیر تولید | `process_stages`، `product_routes` (نسخه‌دار)، `route_operations`، `operation_dependencies`، `operation_inputs` |
| موجودی | `inventory_locations`، `inventory_balances`، `inventory_transactions`، `material_receipts`، `import_batches`، `work_calendars` |
| نیروی انسانی | `shift_definitions`، `operator_availability` |
| تعمیرات | `maintenance_events`، `setup_matrix` |
| برنامه‌ریزی | `production_plans`، `scheduled_operations`، `setup_events`، `planning_jobs` |
| اجرا | `production_actuals`، `scrap_records`، `quality_inspections` |
| سیستم | `users`، `app_settings`، `audit_logs` |

## پوشش حالت‌ها (Enum)

| Enum | حالت‌ها |
|---|---|
| `OrderStatus` | active، completed، cancelled |
| `Priority` | normal، important، urgent |
| `MachineStatus` | ready، running، reserved، broken، repairing، scheduled_service، out_of_service، inactive |
| `MoldStatus` | ready، installed، broken، repairing، inactive |
| `PlanStatus` | draft، planned، approved، released، in_progress، partially_completed، completed، cancelled، blocked |
| `OperationStatus` | planned، released، in_progress، paused، completed، blocked، cancelled |
| `PlanningJobStatus` | pending، running، feasible، optimal، infeasible، unknown، failed، cancelled |
| `MaintenanceKind` / `MaintenanceStatus` | planned، unplanned، shortage / open، in_progress، done، cancelled |
| `TransactionType` | receipt، issue، transfer، consumption، production، scrap، adjustment، return_to_production، quality_hold، shipment |
| `SetupType` | none، product_change، mold_change، compound_change، tool_change، full |
| `DependencyType` | finish_to_start، material، operation |
| `InputRelationType` | required، alternative |
| `ItemType` | product، semi_finished، metal_part، raw_material، compound |
| `LocationType` | raw_warehouse، line، wip_warehouse، product_warehouse، shipping، quarantine، other |
| `LineType` | press، metal، preparation، glue، polymer، finishing، cnc، machining، other |
| `UserRole` | هر ۸ نقش |
| `ImportStatus` | pending، validated، committed، rejected |
| `EquipmentType` | machine، mold |

سناریوهای نمونه که داشبورد را معنادار می‌کنند:

- کمبود کامپاند `CMP-02`، `CMP-04` و موجودی صفر `CMP-05`.
- پرس خراب `P06`، پرس در تعمیر `P04`، پرس رزروشده `P08`، پرس از سرویس خارج `P09`.
- قالب خراب `MT-103` (تنها قالب سازگار `FG-1402`) و قالب در تعمیر `MT-104`.
- سفارش‌های معوق، سفارش چندقلمی، سفارش لغوشده و تکمیل‌شده.
- انبار میانی چسب با ۹۳٪ اشغال، قرنطینه کیفیت، موجودی در راه.
- کمبود اپراتور در شیفت شب، شیفت ۱۲ ساعته غیرفعال، تعطیل رسمی در تقویم.

## اتصال به داشبورد

| `data_source` | معنی |
|---|---|
| `sample` | داده نمونه در دیتابیس، داشبورد همه اعداد را از همان جدول‌ها تجمیع می‌کند. |
| `demo` | داده آزمایشی در حافظه (`DEMO_MODE=true`)، بدون دیتابیس. |
| `live` | داده واقعی، بدون رکوردهای `is_demo`. |

## انتخاب حالت از خود برنامه

در صفحه `/imports` از کارت «حالت داده: نمونه یا واقعی» می‌توانید داده نمونه را بارگذاری کنید یا پایگاه داده را برای داده واقعی خالی کنید. همان دو عمل با API هم در دسترس است:

```bash
curl -X POST http://localhost:8000/api/v1/system/sample-data/load
curl -X POST http://localhost:8000/api/v1/system/sample-data/purge
```

## نکات

- `--purge` / `POST /system/sample-data/purge` تمام جدول‌ها را خالی می‌کند. اگر رکورد واقعی (`is_demo=false`) وجود داشته باشد، عمل رد می‌شود (کد ۴۰۹) مگر با `--force`؛ بنابراین داده ورودی کاربر از دست نمی‌رود.
- `seed()` هم اگر رکورد واقعی ببیند متوقف می‌شود؛ داده نمونه و داده واقعی مخلوط نمی‌شوند.
- اسکریپت با `APP_ENV=production` اجرا نمی‌شود و `SAMPLE_DATA=true` در production خطای تنظیمات می‌دهد.
- ساختار فایل واقعی Excel روابط پرس و قالب هنوز دریافت نشده است؛ رکوردهای `production_capabilities` با `data_status` برابر `verified`/`unverified` و شماره ردیف مبدأ علامت‌گذاری شده‌اند تا پس از دریافت فایل، نگاشت نهایی شود.
