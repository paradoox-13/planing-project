"use client";

import { ArrowDownLeft, ArrowUpRight, Minus } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { Kpi } from "@/features/dashboard/types";
import { formatNumber, formatPercent } from "@/lib/format";
import { cn } from "@/lib/utils";

const TONE_TEXT: Record<Kpi["tone"], string> = {
  positive: "text-success",
  negative: "text-danger",
  warning: "text-warning",
  neutral: "text-foreground",
};

const TONE_BAR: Record<Kpi["tone"], string> = {
  positive: "bg-success",
  negative: "bg-danger",
  warning: "bg-warning",
  neutral: "bg-primary",
};

function formatValue(kpi: Kpi) {
  if (kpi.unit === "%") return formatPercent(kpi.value);
  return formatNumber(kpi.value);
}

export function KpiGrid({ items }: { items: Kpi[] }) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
      {items.map((kpi) => {
        const progress =
          kpi.target && kpi.target > 0 ? Math.min((kpi.value / kpi.target) * 100, 100) : null;
        const delta = kpi.delta_percent;

        return (
          <article
            key={kpi.key}
            className="rounded-xl border border-border bg-card p-3.5 surface-shadow"
          >
            <div className="flex items-start justify-between gap-2">
              <p className="text-[11px] font-medium text-muted-foreground">{kpi.label}</p>
              {delta !== null && delta !== undefined ? (
                <Badge
                  tone={delta > 0 ? "success" : delta < 0 ? "danger" : "neutral"}
                  className="shrink-0"
                >
                  <span className="flex items-center gap-0.5" dir="ltr">
                    {kpi.trend === "up" ? (
                      <ArrowUpRight className="size-3" />
                    ) : kpi.trend === "down" ? (
                      <ArrowDownLeft className="size-3" />
                    ) : (
                      <Minus className="size-3" />
                    )}
                    {formatPercent(Math.abs(delta))}
                  </span>
                </Badge>
              ) : null}
            </div>

            <p className={cn("num mt-2 text-2xl font-bold leading-none", TONE_TEXT[kpi.tone])}>
              {formatValue(kpi)}
              {kpi.unit && kpi.unit !== "%" ? (
                <span className="ms-1 text-[11px] font-normal text-muted-foreground">{kpi.unit}</span>
              ) : null}
            </p>

            {progress !== null ? (
              <div className="mt-3 space-y-1">
                <div className="h-1 w-full overflow-hidden rounded-full bg-muted">
                  <div
                    className={cn("h-full rounded-full", TONE_BAR[kpi.tone])}
                    style={{ width: `${progress}%` }}
                  />
                </div>
                <p className="num text-[10px] text-muted-foreground">
                  هدف: {kpi.unit === "%" ? formatPercent(kpi.target) : formatNumber(kpi.target)}
                </p>
              </div>
            ) : (
              <p className="mt-3 text-[10px] text-muted-foreground">{kpi.hint ?? "بدون هدف تعیین‌شده"}</p>
            )}
          </article>
        );
      })}
    </div>
  );
}
