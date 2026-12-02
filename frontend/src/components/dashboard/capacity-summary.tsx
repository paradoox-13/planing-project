"use client";

import { Timer } from "lucide-react";

import { Card, CardBody, CardHeader } from "@/components/ui/card";
import type { CapacitySummary as Capacity } from "@/features/dashboard/types";
import { formatNumber, formatPercent } from "@/lib/format";

export function CapacitySummaryCard({ data }: { data: Capacity }) {
  const items = [
    { label: "ظرفیت اسمی", value: data.nominal_hours, tone: "text-foreground" },
    { label: "ظرفیت قابل استفاده", value: data.available_hours, tone: "text-info" },
    { label: "ظرفیت رزروشده", value: data.reserved_hours, tone: "text-warning" },
    { label: "ظرفیت آزاد", value: data.free_hours, tone: "text-success" },
  ];

  return (
    <Card className="h-full">
      <CardHeader title="ظرفیت کارخانه" description="ساعت ظرفیت منابع در بازه انتخابی" icon={Timer} />
      <CardBody className="space-y-3">
        <div className="grid grid-cols-2 gap-2.5">
          {items.map((item) => (
            <div key={item.label} className="rounded-lg border border-border/70 bg-muted/40 p-2.5">
              <p className="text-[10px] text-muted-foreground">{item.label}</p>
              <p className={`num mt-1 text-lg font-bold ${item.tone}`}>
                {formatNumber(item.value)}
                <span className="ms-1 text-[10px] font-normal text-muted-foreground">ساعت</span>
              </p>
            </div>
          ))}
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-muted-foreground">بهره‌برداری از ظرفیت قابل استفاده</span>
            <span className="num font-semibold">{formatPercent(data.utilization_percent)}</span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
            <div
              className="h-full rounded-full bg-primary"
              style={{ width: `${Math.min(data.utilization_percent, 100)}%` }}
            />
          </div>
          <p className="text-[10px] leading-5 text-muted-foreground">
            ظرفیت رزروشده فقط شامل عملیات برنامه‌ریزی‌شده است؛ زمان تعویض قالب و توقف تعمیرات پس از
            اجرای موتور برنامه‌ریزی (فاز ۴) از این عدد کسر می‌شود.
          </p>
        </div>
      </CardBody>
    </Card>
  );
}
