"use client";

import { Filter, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { JalaliDateInput } from "@/components/ui/jalali-date-input";
import type { DashboardFilters, FilterOption } from "@/features/dashboard/types";
import { daysAgo, formatJalali, SHIFT_LABELS } from "@/lib/format";

const selectClass =
  "h-9 w-full rounded-lg border border-border bg-surface px-2 text-xs text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40";

export function FiltersBar({
  filters,
  onChange,
  lines,
  machines,
  shifts,
  busy,
}: {
  filters: DashboardFilters;
  onChange: (next: DashboardFilters) => void;
  lines: FilterOption[];
  machines: FilterOption[];
  shifts: FilterOption[];
  busy?: boolean;
}) {
  const reset = () =>
    onChange({ dateFrom: daysAgo(6), dateTo: daysAgo(0), lineCode: undefined, machineCode: undefined, shift: undefined });

  return (
    <div className="rounded-xl border border-border bg-card p-3 surface-shadow">
      <div className="mb-2.5 flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-semibold text-foreground">
          <Filter className="size-4 text-primary" />
          فیلترهای داشبورد
          {busy ? <span className="text-[10px] font-normal text-muted-foreground">در حال به‌روزرسانی…</span> : null}
        </div>
        <span className="text-[10px] text-muted-foreground">
          {formatJalali(filters.dateFrom, "long")} تا {formatJalali(filters.dateTo, "long")}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2.5 md:grid-cols-3 xl:grid-cols-6">
        <JalaliDateInput
          label="از تاریخ (شمسی)"
          value={filters.dateFrom}
          onChange={(iso) => onChange({ ...filters, dateFrom: iso })}
        />

        <JalaliDateInput
          label="تا تاریخ (شمسی)"
          value={filters.dateTo}
          onChange={(iso) => onChange({ ...filters, dateTo: iso })}
        />

        <label className="space-y-1">
          <span className="block text-[10px] text-muted-foreground">خط تولید</span>
          <select
            value={filters.lineCode ?? ""}
            onChange={(event) => onChange({ ...filters, lineCode: event.target.value || undefined })}
            className={selectClass}
          >
            <option value="">همه خطوط</option>
            {lines.map((line) => (
              <option key={line.value} value={line.value}>
                {line.label}
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-1">
          <span className="block text-[10px] text-muted-foreground">دستگاه / پرس</span>
          <select
            value={filters.machineCode ?? ""}
            onChange={(event) => onChange({ ...filters, machineCode: event.target.value || undefined })}
            className={selectClass}
          >
            <option value="">همه دستگاه‌ها</option>
            {machines.map((machine) => (
              <option key={machine.value} value={machine.value}>
                {machine.label}
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-1">
          <span className="block text-[10px] text-muted-foreground">شیفت</span>
          <select
            value={filters.shift ?? ""}
            onChange={(event) => onChange({ ...filters, shift: event.target.value || undefined })}
            className={selectClass}
          >
            <option value="">همه شیفت‌ها</option>
            {shifts.map((shift) => (
              <option key={shift.value} value={shift.value}>
                {SHIFT_LABELS[shift.value] ?? shift.label}
              </option>
            ))}
          </select>
        </label>

        <div className="flex items-end">
          <Button variant="outline" size="md" className="w-full" onClick={reset}>
            <RotateCcw className="size-3.5" />
            بازنشانی
          </Button>
        </div>
      </div>

      <p className="mt-2 text-[10px] text-muted-foreground">
        تمام تاریخ‌ها در رابط کاربری شمسی هستند. ورود تاریخ با تقویم شمسی انجام می‌شود و نسخه میلادی
        (ISO) آن برای ذخیره‌سازی و محاسبات به سرور ارسال می‌گردد.
      </p>
    </div>
  );
}
