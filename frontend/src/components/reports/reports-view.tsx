"use client";

import { Download, Loader2, TrendingUp } from "lucide-react";
import { useState } from "react";

import { PeriodPicker, isoShift, isoToday } from "@/components/planning/period-picker";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { downloadActualsExcel } from "@/features/planning/api";
import { useKpis } from "@/features/planning/hooks";
import { formatJalali, formatNumber, formatPercent } from "@/lib/format";

export function ReportsView() {
  const [period, setPeriod] = useState({ start: isoToday(), end: isoShift(30) });
  const report = useKpis({ start: period.start, end: period.end });
  const data = report.data;
  const maxDaily = Math.max(
    ...(data?.daily.map((item) => item.good + item.scrap) ?? [0]),
    1,
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold text-foreground">گزارش‌های مدیریتی</h1>
          <p className="mt-1 max-w-3xl text-xs text-muted-foreground">
            شاخص‌های OEE (دسترس‌پذیری، عملکرد، کیفیت)، تحویل به‌موقع سفارشات و روند تولید روزانه.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <PeriodPicker start={period.start} end={period.end} onChange={setPeriod} />
          <Button
            variant="outline"
            size="sm"
            onClick={() => void downloadActualsExcel({ start: period.start, end: period.end })}
          >
            <Download className="size-3.5" /> خروجی اکسل ثبت تولید
          </Button>
        </div>
      </div>

      {report.isLoading ? (
        <div className="flex items-center justify-center gap-2 py-16 text-xs text-muted-foreground">
          <Loader2 className="size-4 animate-spin" /> در حال محاسبه شاخص‌ها…
        </div>
      ) : report.error || !data ? (
        <EmptyState title="محاسبه گزارش ناموفق بود" description="بازه تاریخ را بررسی کنید." />
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[
              {
                label: "OEE",
                value: formatPercent(data.kpis.oee * 100),
                hint: `دسترس‌پذیری ${formatPercent(
                  data.kpis.availability_ratio * 100,
                )} · عملکرد ${formatPercent(data.kpis.performance_ratio * 100)}`,
              },
              {
                label: "کیفیت",
                value: formatPercent(data.kpis.quality_ratio * 100),
                hint: `ضایعات ${formatPercent(data.kpis.scrap_ratio * 100)}`,
              },
              {
                label: "تحویل به‌موقع (OTIF)",
                value: formatPercent(data.kpis.otif * 100),
                hint: `${formatNumber(data.kpis.on_time_orders)} به‌موقع · ${formatNumber(
                  data.kpis.late_orders,
                )} تأخیر`,
              },
              {
                label: "تولید سالم",
                value: formatNumber(data.kpis.produced_quantity),
                hint: `برنامه ${formatNumber(data.kpis.planned_quantity)} · ضایعات ${formatNumber(
                  data.kpis.scrap_quantity,
                )}`,
              },
            ].map((item) => (
              <article
                key={item.label}
                className="rounded-xl border border-border bg-card p-3.5 surface-shadow"
              >
                <p className="text-[11px] text-muted-foreground">{item.label}</p>
                <p className="mt-1.5 text-xl font-bold text-foreground">{item.value}</p>
                <p className="mt-1 text-[10px] text-muted-foreground">{item.hint}</p>
              </article>
            ))}
          </div>

          <div className="grid gap-3 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader
                title="روند تولید روزانه"
                description={`${formatJalali(data.period.start, "long")} تا ${formatJalali(
                  data.period.end,
                  "long",
                )}`}
                icon={TrendingUp}
              />
              <CardBody>
                {data.daily.length === 0 ? (
                  <EmptyState title="در این بازه ثبتی وجود ندارد" />
                ) : (
                  <div className="space-y-2">
                    {data.daily.map((item) => (
                      <div key={item.date} className="flex items-center gap-2 text-[11px]">
                        <span className="w-16 shrink-0 text-muted-foreground">
                          {formatJalali(item.date)}
                        </span>
                        <div className="flex h-4 flex-1 overflow-hidden rounded bg-muted">
                          <div
                            className="h-full bg-primary"
                            style={{ width: `${(item.good / maxDaily) * 100}%` }}
                            title={`سالم ${formatNumber(item.good)}`}
                          />
                          <div
                            className="h-full bg-danger/70"
                            style={{ width: `${(item.scrap / maxDaily) * 100}%` }}
                            title={`ضایعات ${formatNumber(item.scrap)}`}
                          />
                        </div>
                        <span className="w-20 shrink-0 text-left text-foreground">
                          {formatNumber(item.good)}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader title="جزئیات شاخص‌ها" />
              <CardBody className="space-y-2 text-xs">
                {[
                  ["ساعت ظرفیت قابل استفاده", formatNumber(data.kpis.available_hours, 1)],
                  ["ساعت توقف تعمیرات", formatNumber(data.kpis.maintenance_hours, 1)],
                  ["سفارشات سررسیدشده", formatNumber(data.kpis.on_time_orders + data.kpis.late_orders)],
                  ["نرخ ضایعات", formatPercent(data.kpis.scrap_ratio * 100)],
                ].map(([label, value]) => (
                  <div key={label} className="flex items-center justify-between gap-2">
                    <span className="text-muted-foreground">{label}</span>
                    <span className="font-medium text-foreground">{value}</span>
                  </div>
                ))}
              </CardBody>
            </Card>
          </div>

          <Card>
            <CardHeader title="تولید و ضایعات هر محصول" />
            <CardBody className="p-0">
              {data.products.length === 0 ? (
                <div className="p-4">
                  <EmptyState title="داده‌ای برای نمایش نیست" />
                </div>
              ) : (
                <table className="w-full border-collapse text-right text-xs">
                  <thead>
                    <tr className="border-b border-border bg-muted/40 text-[11px] text-muted-foreground">
                      <th className="px-3 py-2 font-medium">محصول</th>
                      <th className="px-3 py-2 font-medium">سالم</th>
                      <th className="px-3 py-2 font-medium">ضایعات</th>
                      <th className="px-3 py-2 font-medium">نرخ ضایعات</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.products.map((product) => {
                      const total = product.good + product.scrap;
                      return (
                        <tr
                          key={product.product_id}
                          className="border-b border-border/60 last:border-0 hover:bg-muted/30"
                        >
                          <td className="px-3 py-2">{product.product_label}</td>
                          <td className="px-3 py-2">{formatNumber(product.good)}</td>
                          <td className="px-3 py-2">{formatNumber(product.scrap)}</td>
                          <td className="px-3 py-2">
                            <Badge
                              tone={
                                total > 0 && product.scrap / total > 0.03 ? "danger" : "success"
                              }
                            >
                              {formatPercent(total > 0 ? (product.scrap / total) * 100 : 0)}
                            </Badge>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </CardBody>
          </Card>
        </>
      )}
    </div>
  );
}
