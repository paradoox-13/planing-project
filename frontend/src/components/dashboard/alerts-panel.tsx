"use client";

import { AlertTriangle, BellRing, CheckCircle2, CircleAlert, Info } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import type { AlertItem } from "@/features/dashboard/types";
import { formatJalaliDateTime, SEVERITY_LABELS } from "@/lib/format";
import { severityTone } from "@/lib/status";

const ICONS = {
  critical: CircleAlert,
  warning: AlertTriangle,
  info: Info,
  success: CheckCircle2,
} as const;

const BORDER = {
  critical: "border-s-danger/60",
  warning: "border-s-warning/60",
  info: "border-s-info/60",
  success: "border-s-success/60",
} as const;

export function AlertsPanel({ data }: { data: AlertItem[] }) {
  return (
    <Card className="h-full">
      <CardHeader
        title="هشدارها و مشکلات فعال"
        description={`${data.length} مورد نیازمند بررسی`}
        icon={BellRing}
        action={<Badge tone={data.length ? "danger" : "success"}>{data.length ? "نیازمند اقدام" : "بدون هشدار"}</Badge>}
      />
      <CardBody className="max-h-[420px] space-y-2 overflow-y-auto">
        {data.length === 0 ? (
          <EmptyState
            title="هشدار فعالی وجود ندارد"
            description="کمبود مواد، خرابی تجهیزات و تأخیر سفارش‌ها اینجا نمایش داده می‌شود."
          />
        ) : (
          data.map((alert) => {
            const Icon = ICONS[alert.severity];
            return (
              <article
                key={`${alert.code}-${alert.entity_label ?? alert.title}`}
                className={`rounded-lg border border-border border-s-2 ${BORDER[alert.severity]} bg-muted/30 px-3 py-2.5`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-start gap-2">
                    <Icon
                      className={`mt-0.5 size-4 shrink-0 ${
                        alert.severity === "critical"
                          ? "text-danger"
                          : alert.severity === "warning"
                            ? "text-warning"
                            : "text-info"
                      }`}
                    />
                    <div>
                      <p className="text-xs font-semibold text-foreground">{alert.title}</p>
                      <p className="mt-1 text-[11px] leading-5 text-muted-foreground">{alert.message}</p>
                    </div>
                  </div>
                  <Badge tone={severityTone(alert.severity)} className="shrink-0">
                    {SEVERITY_LABELS[alert.severity]}
                  </Badge>
                </div>
                <div className="mt-2 flex items-center justify-between text-[10px] text-muted-foreground">
                  <span className="num" dir="ltr">
                    {alert.entity_label ?? "—"}
                  </span>
                  <span>{formatJalaliDateTime(alert.occurred_at)}</span>
                </div>
              </article>
            );
          })
        )}
      </CardBody>
    </Card>
  );
}
