"use client";

import { useMemo } from "react";

import type { PlanOperation } from "@/features/planning/types";
import { formatJalaliDateTime, formatNumber } from "@/lib/format";

const DAY_MS = 86_400_000;

export function GanttChart({
  operations,
  periodStart,
  periodEnd,
}: {
  operations: PlanOperation[];
  periodStart: string;
  periodEnd: string;
}) {
  const { rows, days, span } = useMemo(() => {
    const start = new Date(periodStart).getTime();
    const end = new Date(periodEnd).getTime();
    const span = Math.max(end - start, 1);
    const dayCount = Math.min(Math.ceil(span / DAY_MS), 62);
    const days = Array.from({ length: dayCount }, (_, index) => start + index * DAY_MS);

    const byMachine = new Map<string, { label: string; items: PlanOperation[] }>();
    for (const operation of operations) {
      const key = operation.machine_id ?? "unassigned";
      const label = operation.machine_label || "بدون دستگاه";
      const row = byMachine.get(key) ?? { label, items: [] };
      row.items.push(operation);
      byMachine.set(key, row);
    }
    return {
      rows: Array.from(byMachine.entries()),
      days,
      span,
    };
  }, [operations, periodEnd, periodStart]);

  if (operations.length === 0) {
    return (
      <p className="px-4 py-8 text-center text-xs text-muted-foreground">
        عملیاتی برای نمایش در گانت وجود ندارد.
      </p>
    );
  }

  const start = new Date(periodStart).getTime();

  return (
    <div className="overflow-x-auto">
      <div className="min-w-[860px]">
        <div className="flex border-b border-border/70 bg-muted/30 text-[10px] text-muted-foreground">
          <div className="w-40 shrink-0 px-3 py-1.5">دستگاه</div>
          <div className="relative flex-1">
            <div className="flex">
              {days.map((day) => (
                <div
                  key={day}
                  className="flex-1 border-r border-border/40 px-1 py-1.5 text-center last:border-r-0"
                >
                  {formatJalaliDateTime(new Date(day).toISOString()).split(" — ")[0]}
                </div>
              ))}
            </div>
          </div>
        </div>

        {rows.map(([key, row]) => (
          <div
            key={key}
            className="flex items-stretch border-b border-border/50 last:border-b-0 hover:bg-muted/20"
          >
            <div className="w-40 shrink-0 px-3 py-2 text-[11px] font-medium text-foreground">
              {row.label}
              <span className="mt-0.5 block text-[10px] font-normal text-muted-foreground">
                {formatNumber(row.items.length)} عملیات
              </span>
            </div>
            <div className="relative flex-1 py-2">
              <div className="absolute inset-0 flex">
                {days.map((day) => (
                  <div key={day} className="flex-1 border-r border-border/30 last:border-r-0" />
                ))}
              </div>
              <div className="relative h-8">
                {row.items.map((operation) => {
                  const opStart = new Date(operation.start_at).getTime();
                  const opEnd = new Date(operation.end_at).getTime();
                  const left = ((opStart - start) / span) * 100;
                  const width = Math.max(((opEnd - opStart) / span) * 100, 0.4);
                  const tone = operation.is_locked
                    ? "bg-primary/80 text-primary-foreground"
                    : operation.status === "completed"
                      ? "bg-success/80 text-white"
                      : "bg-info/70 text-white";
                  return (
                    <div
                      key={operation.id}
                      className={`absolute top-0 h-7 overflow-hidden rounded px-1.5 text-[10px] leading-7 whitespace-nowrap ${tone}`}
                      style={{ left: `${left}%`, width: `${width}%` }}
                      title={`${operation.product_label} — ${operation.order_code ?? ""} — ${formatNumber(
                        operation.quantity,
                      )} عدد — ${formatJalaliDateTime(operation.start_at)}`}
                    >
                      {operation.product_label}
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
