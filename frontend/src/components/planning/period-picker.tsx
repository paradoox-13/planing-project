"use client";

import { JalaliDateInput } from "@/components/ui/jalali-date-input";

export function PeriodPicker({
  start,
  end,
  onChange,
  startLabel = "از تاریخ",
  endLabel = "تا تاریخ",
}: {
  start: string;
  end: string;
  onChange: (next: { start: string; end: string }) => void;
  startLabel?: string;
  endLabel?: string;
}) {
  return (
    <div className="flex flex-wrap items-end gap-2">
      <div className="w-40">
        <JalaliDateInput
          value={start}
          onChange={(iso) => onChange({ start: iso, end })}
          label={startLabel}
        />
      </div>
      <div className="w-40">
        <JalaliDateInput
          value={end}
          onChange={(iso) => onChange({ start, end: iso })}
          label={endLabel}
        />
      </div>
    </div>
  );
}

/** تاریخ امروز به‌صورت ISO محلی؛ مبنای بازه‌های پیش‌فرض. */
export function isoToday(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

export function isoShift(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() + days);
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}
