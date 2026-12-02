"use client";

import { FlaskConical, RefreshCw, TriangleAlert } from "lucide-react";
import { useState } from "react";

import { AlertsPanel } from "@/components/dashboard/alerts-panel";
import { CapacitySummaryCard } from "@/components/dashboard/capacity-summary";
import { FiltersBar } from "@/components/dashboard/filters-bar";
import { InventoryTable } from "@/components/dashboard/inventory-table";
import { KpiGrid } from "@/components/dashboard/kpi-grid";
import { LineProductionChart } from "@/components/dashboard/line-production-chart";
import { MachineTable } from "@/components/dashboard/machine-table";
import { MaterialsTable } from "@/components/dashboard/materials-table";
import { OeeGauge } from "@/components/dashboard/oee-gauge";
import { OrdersTable } from "@/components/dashboard/orders-table";
import { ProductionTrendChart } from "@/components/dashboard/production-trend-chart";
import { ProductMixChart } from "@/components/dashboard/product-mix-chart";
import { UtilizationHeatmap } from "@/components/dashboard/utilization-heatmap";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useDashboardOverview, useFilterOptions } from "@/features/dashboard/hooks";
import type { DashboardFilters } from "@/features/dashboard/types";
import { daysAgo, formatJalali } from "@/lib/format";

function DashboardSkeleton() {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
        {Array.from({ length: 12 }).map((_, index) => (
          <Skeleton key={index} className="h-[104px]" />
        ))}
      </div>
      <div className="grid gap-4 xl:grid-cols-3">
        <Skeleton className="h-[380px] xl:col-span-2" />
        <Skeleton className="h-[380px]" />
      </div>
      <div className="grid gap-4 xl:grid-cols-3">
        <Skeleton className="h-[340px] xl:col-span-2" />
        <Skeleton className="h-[340px]" />
      </div>
    </div>
  );
}

export function DashboardView() {
  const [filters, setFilters] = useState<DashboardFilters>(() => ({
    dateFrom: daysAgo(6),
    dateTo: daysAgo(0),
  }));

  const { data, isLoading, isFetching, error, refetch } = useDashboardOverview(filters);
  const options = useFilterOptions();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold text-foreground">داشبورد مدیریتی کارخانه</h1>
          <p className="mt-1 text-xs text-muted-foreground">
            نمای کلی تولید، ظرفیت، موجودی و هشدارهای عملیاتی
            {data ? ` — بازه ${formatJalali(data.period.start)} تا ${formatJalali(data.period.end)}` : ""}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {data?.data_source === "sample" ? <Badge tone="info">داده نمونه</Badge> : null}
          {data?.data_source === "demo" ? <Badge tone="warning">داده آزمایشی</Badge> : null}
          <Button variant="outline" size="sm" onClick={() => refetch()} disabled={isFetching}>
            <RefreshCw className={isFetching ? "size-3.5 animate-spin" : "size-3.5"} />
            به‌روزرسانی
          </Button>
        </div>
      </div>

      <FiltersBar
        filters={filters}
        onChange={setFilters}
        lines={options.data?.lines ?? []}
        machines={options.data?.machines ?? []}
        shifts={options.data?.shifts ?? []}
        busy={isFetching}
      />

      {data?.data_source === "sample" ? (
        <div className="flex items-start gap-2.5 rounded-xl border border-info/30 bg-info/5 px-3.5 py-2.5">
          <FlaskConical className="mt-0.5 size-4 shrink-0 text-info" />
          <p className="text-[11px] leading-5 text-muted-foreground">
            <span className="font-semibold text-foreground">این صفحه با داده نمونه نمایش داده می‌شود.</span>{" "}
            رکوردها ساختگی هستند اما در جدول‌های واقعی دیتابیس ذخیره شده‌اند تا تمام بخش‌های سامانه قابل
            ارائه باشد. برای پاک‌سازی: <code dir="ltr">python -m app.demo.seed --purge</code>
          </p>
        </div>
      ) : null}

      {data?.data_source === "demo" ? (
        <div className="flex items-start gap-2.5 rounded-xl border border-warning/30 bg-warning/5 px-3.5 py-2.5">
          <FlaskConical className="mt-0.5 size-4 shrink-0 text-warning" />
          <p className="text-[11px] leading-5 text-muted-foreground">
            <span className="font-semibold text-foreground">این صفحه با داده آزمایشی نمایش داده می‌شود.</span>{" "}
            داده‌ها ساختگی و کاملاً جدا از داده واقعی کارخانه هستند و هیچ برنامه تولیدی بر مبنای آن‌ها صادر
            نمی‌شود. برای مشاهده داده واقعی، در تنظیمات سرور مقدار <code dir="ltr">DEMO_MODE=false</code> شود.
          </p>
        </div>
      ) : null}

      {error ? (
        <div className="flex flex-col items-start gap-2 rounded-xl border border-danger/30 bg-danger/5 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-danger">
            <TriangleAlert className="size-4" />
            دریافت داده داشبورد ناموفق بود
          </div>
          <p className="text-xs text-muted-foreground">{error.message}</p>
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            تلاش دوباره
          </Button>
        </div>
      ) : isLoading || !data ? (
        <DashboardSkeleton />
      ) : (
        <>
          <KpiGrid items={data.kpis} />

          <div className="grid gap-4 xl:grid-cols-3">
            <div className="xl:col-span-2">
              <ProductionTrendChart data={data.production_trend} />
            </div>
            <OeeGauge data={data.oee} />
          </div>

          <div className="grid gap-4 xl:grid-cols-3">
            <div className="xl:col-span-2">
              <LineProductionChart data={data.line_production} />
            </div>
            <ProductMixChart data={data.product_mix} />
          </div>

          <div className="grid gap-4 xl:grid-cols-3">
            <CapacitySummaryCard data={data.capacity} />
            <div className="xl:col-span-2">
              <UtilizationHeatmap data={data.utilization_heatmap} />
            </div>
          </div>

          <div className="grid gap-4 xl:grid-cols-3">
            <div className="xl:col-span-2">
              <MachineTable data={data.machine_utilization} />
            </div>
            <AlertsPanel data={data.alerts} />
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <InventoryTable data={data.inventory} />
            <MaterialsTable data={data.materials} />
          </div>

          <OrdersTable data={data.orders} />
        </>
      )}
    </div>
  );
}
