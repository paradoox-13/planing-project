"use client";

import { CircleGauge, Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { useWipStatus } from "@/features/base-data/hooks";
import { formatNumber, formatPercent } from "@/lib/format";
import { cn } from "@/lib/utils";

const TYPE_LABELS: Record<string, string> = {
  line: "کنار خط",
  wip_warehouse: "انبار میانی",
};

export function WipView() {
  const { data, isLoading, error } = useWipStatus();

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-bold text-foreground">موجودی در جریان تولید (WIP)</h1>
        <p className="mt-1 text-xs text-muted-foreground">
          اشغال انبارهای کنار خط و میانی نسبت به ظرفیت تعریف‌شده در «محل‌های نگهداری».
        </p>
      </div>

      <Card>
        <CardHeader
          title="ظرفیت انبارهای میانی"
          description="مبنای محدودیت‌های برنامه‌ریزی در فازهای بعدی"
          icon={CircleGauge}
        />
        <CardBody className="p-0">
          {isLoading ? (
            <div className="flex items-center justify-center gap-2 py-12 text-xs text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> در حال محاسبه…
            </div>
          ) : error ? (
            <div className="p-4">
              <EmptyState title="دریافت وضعیت انبارها ناموفق بود" />
            </div>
          ) : (data?.items.length ?? 0) === 0 ? (
            <div className="p-4">
              <EmptyState
                title="هنوز انبار کنار خط یا میانی تعریف نشده است"
                description="از بخش «محل‌های نگهداری» محل‌های انبار میانی را با ظرفیت ثبت کنید."
              />
            </div>
          ) : (
            <div className="divide-y divide-border/60">
              {data?.items.map((item) => {
                const utilization = item.utilization ?? 0;
                const percent = Math.min(utilization, 1.5) * 100;
                return (
                  <div key={item.location_id} className="px-4 py-3">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-foreground">{item.name}</span>
                        <Badge tone={item.location_type === "line" ? "info" : "primary"}>
                          {TYPE_LABELS[item.location_type] ?? item.location_type}
                        </Badge>
                        <span className="text-[10px] text-muted-foreground">{item.code}</span>
                      </div>
                      <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
                        <span>
                          {new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 1 }).format(
                            item.used_quantity,
                          )}{" "}
                          از {formatNumber(item.capacity_quantity)} {item.uom ?? ""}
                        </span>
                        <Badge
                          tone={
                            utilization >= 0.9
                              ? "danger"
                              : utilization >= 0.7
                                ? "warning"
                                : "success"
                          }
                        >
                          {item.utilization === null ? "بدون ظرفیت" : formatPercent(utilization * 100)}
                        </Badge>
                      </div>
                    </div>
                    <div className="mt-2 h-2 overflow-hidden rounded-full bg-muted">
                      <div
                        className={cn(
                          "h-full rounded-full transition-all",
                          utilization >= 0.9
                            ? "bg-danger"
                            : utilization >= 0.7
                              ? "bg-warning"
                              : "bg-success",
                        )}
                        style={{ width: `${Math.min(percent, 100)}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
