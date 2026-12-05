"use client";

import {
  ArrowRight,
  CheckCircle2,
  Download,
  FileText,
  GitBranch,
  Loader2,
  Minus,
  Plus,
  RefreshCw,
  Send,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { GanttChart } from "@/components/planning/gantt-chart";
import { PLAN_STATUS_LABELS, planStatusTone } from "@/components/planning/planning-view";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useApprovePlan,
  useMovePlanOperation,
  usePlan,
  useReleasePlan,
  useReplan,
} from "@/features/planning/hooks";
import { downloadPlanExcel, downloadPlanPdf } from "@/features/planning/api";
import type { PlanOperation } from "@/features/planning/types";
import { ApiError } from "@/lib/api";
import {
  formatJalali,
  formatJalaliDateTime,
  formatNumber,
  formatPercent,
} from "@/lib/format";

export function PlanDetailView({ planId }: { planId: string }) {
  const plan = usePlan(planId);
  const approve = useApprovePlan();
  const release = useReleasePlan();
  const replan = useReplan();
  const move = useMovePlanOperation();
  const [error, setError] = useState<string | null>(null);

  const run = async (action: () => Promise<unknown>) => {
    setError(null);
    try {
      await action();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "عملیات ممکن نشد.");
    }
  };

  if (plan.isLoading) return <Skeleton className="h-[480px]" />;
  if (plan.error || !plan.data) {
    return (
      <EmptyState
        title="نسخه برنامه یافت نشد"
        description="ممکن است حذف شده باشد یا شناسه آن درست نباشد."
      />
    );
  }

  const { plan: record, operations, summary } = plan.data;
  const pending = approve.isPending || release.isPending || replan.isPending;
  const MINUTE = 60_000;

  // فضای خالی اطراف هر عملیات روی همان دستگاه/قالب؛ جابه‌جایی فقط تا مرز همسایه‌ها مجاز است.
  const moveWindow = (operation: PlanOperation) => {
    const start = new Date(operation.start_at).getTime();
    const end = new Date(operation.end_at).getTime();
    const siblings = operations.filter(
      (item) =>
        item.id !== operation.id &&
        ((operation.machine_id && item.machine_id === operation.machine_id) ||
          (operation.mold_id && item.mold_id === operation.mold_id)),
    );
    const prevEnd = siblings.reduce((boundary, item) => {
      const itemEnd = new Date(item.end_at).getTime();
      return itemEnd <= start ? Math.max(boundary, itemEnd) : boundary;
    }, new Date(record.period_start).getTime());
    const nextStart = siblings.reduce((boundary, item) => {
      const itemStart = new Date(item.start_at).getTime();
      return itemStart >= end ? Math.min(boundary, itemStart) : boundary;
    }, new Date(record.period_end).getTime());
    return {
      canEarlier: start - 30 * MINUTE >= prevEnd,
      canLater: end + 30 * MINUTE <= nextStart,
    };
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Link
              href="/planning"
              className="inline-flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground"
            >
              <ArrowRight className="size-3.5" /> برنامه‌ریزی
            </Link>
            <Badge tone={planStatusTone(record.status)}>
              {PLAN_STATUS_LABELS[record.status] ?? record.status}
            </Badge>
          </div>
          <h1 className="mt-1 text-lg font-bold text-foreground">
            {record.name} <span className="text-sm text-muted-foreground">نسخه {formatNumber(record.version)}</span>
          </h1>
          <p className="mt-1 text-xs text-muted-foreground">
            بازه {formatJalali(record.period_start, "long")} تا {formatJalali(record.period_end, "long")}
            {record.approved_by ? ` — تأیید ${record.approved_by}` : ""}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {record.status === "draft" ? (
            <Button
              variant="primary"
              size="sm"
              disabled={pending}
              onClick={() => void run(() => approve.mutateAsync({ id: record.id, actor: "برنامه‌ریز" }))}
            >
              {approve.isPending ? (
                <Loader2 className="size-3.5 animate-spin" />
              ) : (
                <CheckCircle2 className="size-3.5" />
              )}
              تأیید برنامه
            </Button>
          ) : null}
          {["approved", "released", "in_progress"].includes(record.status) ? (
            <Button
              variant="outline"
              size="sm"
              disabled={pending || record.status !== "approved"}
              onClick={() => void run(() => release.mutateAsync(record.id))}
            >
              {release.isPending ? (
                <Loader2 className="size-3.5 animate-spin" />
              ) : (
                <Send className="size-3.5" />
              )}
              ابلاغ به اجرا
            </Button>
          ) : null}
          <Button
            variant="outline"
            size="sm"
            disabled={pending}
            onClick={() => void run(() => replan.mutateAsync({ id: record.id }))}
          >
            {replan.isPending ? (
              <Loader2 className="size-3.5 animate-spin" />
            ) : (
              <GitBranch className="size-3.5" />
            )}
            بازنگری و نسخه جدید
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              void downloadPlanExcel(record.id, `${record.name}-v${record.version}.xlsx`)
            }
          >
            <Download className="size-3.5" /> خروجی اکسل
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void downloadPlanPdf(record.id, `${record.name}-v${record.version}.pdf`)}
          >
            <FileText className="size-3.5" /> خروجی PDF
          </Button>
          <Button variant="ghost" size="sm" onClick={() => void plan.refetch()}>
            <RefreshCw className={plan.isFetching ? "size-3.5 animate-spin" : "size-3.5"} />
          </Button>
        </div>
      </div>

      {error ? (
        <p className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
          {error}
        </p>
      ) : null}

      {record.notes ? (
        <p className="rounded-lg border border-border bg-muted/40 px-3 py-2 text-[11px] text-muted-foreground">
          {record.notes}
        </p>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {[
          { label: "عملیات زمان‌بندی‌شده", value: formatNumber(summary.operations) },
          { label: "طول افق برنامه", value: `${formatNumber(summary.makespan_hours, 1)} ساعت` },
          { label: "زمان تعویض", value: `${formatNumber(summary.setup_minutes)} دقیقه` },
          { label: "سفارش جای‌نگرفته", value: formatNumber(summary.unscheduled_count) },
          {
            label: "تکمیل ظرفیت",
            value: formatPercent(
              summary.scheduled_count + summary.unscheduled_count > 0
                ? (summary.scheduled_count /
                    (summary.scheduled_count + summary.unscheduled_count)) *
                    100
                : 0,
            ),
          },
        ].map((item) => (
          <article
            key={item.label}
            className="rounded-xl border border-border bg-card p-3.5 surface-shadow"
          >
            <p className="text-[11px] text-muted-foreground">{item.label}</p>
            <p className="mt-1.5 text-lg font-bold text-foreground">{item.value}</p>
          </article>
        ))}
      </div>

      <Card>
        <CardHeader
          title="گانت برنامه تولید"
          description="هر ردیف یک دستگاه؛ طول میله به بازه زمانی هر عملیات"
          icon={GitBranch}
        />
        <CardBody className="p-0">
          <GanttChart
            operations={operations}
            periodStart={record.period_start}
            periodEnd={record.period_end}
          />
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="عملیات برنامه"
          description={`${formatNumber(operations.length)} ردیف`}
        />
        <CardBody className="p-0">
          {operations.length === 0 ? (
            <div className="p-4">
              <EmptyState title="عملیاتی در این نسخه ثبت نشده است" />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-right text-xs">
                <thead>
                  <tr className="border-b border-border bg-muted/40 text-[11px] text-muted-foreground">
                    <th className="px-3 py-2 font-medium">#</th>
                    <th className="px-3 py-2 font-medium">سفارش</th>
                    <th className="px-3 py-2 font-medium">محصول</th>
                    <th className="px-3 py-2 font-medium">دستگاه</th>
                    <th className="px-3 py-2 font-medium">مقدار</th>
                    <th className="px-3 py-2 font-medium">شروع</th>
                    <th className="px-3 py-2 font-medium">پایان</th>
                    <th className="px-3 py-2 font-medium">تعویض</th>
                    <th className="px-3 py-2 font-medium">وضعیت</th>
                    <th className="px-3 py-2 font-medium">جابه‌جایی</th>
                  </tr>
                </thead>
                <tbody>
                  {operations.map((operation) => (
                    <tr
                      key={operation.id}
                      className="border-b border-border/60 last:border-0 hover:bg-muted/30"
                    >
                      <td className="px-3 py-2 text-muted-foreground">
                        {formatNumber(operation.sequence)}
                      </td>
                      <td className="px-3 py-2">{operation.order_code ?? "—"}</td>
                      <td className="px-3 py-2">{operation.product_label}</td>
                      <td className="px-3 py-2">{operation.machine_label || "—"}</td>
                      <td className="px-3 py-2">{formatNumber(operation.quantity)}</td>
                      <td className="whitespace-nowrap px-3 py-2 text-muted-foreground">
                        {formatJalaliDateTime(operation.start_at)}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-muted-foreground">
                        {formatJalaliDateTime(operation.end_at)}
                      </td>
                      <td className="px-3 py-2">{formatNumber(operation.setup_minutes)}</td>
                      <td className="px-3 py-2">
                        <Badge tone={operation.is_locked ? "primary" : "neutral"}>
                          {operation.status}
                        </Badge>
                      </td>
                      <td className="whitespace-nowrap px-3 py-2">
                        {operation.is_locked ||
                        !["planned", "released"].includes(operation.status) ? (
                          <span className="text-[10px] text-muted-foreground">قابل تغییر نیست</span>
                        ) : (
                          <div className="flex items-center gap-1">
                            {[-30, 30].map((step) => {
                              const window = moveWindow(operation);
                              const allowed = step < 0 ? window.canEarlier : window.canLater;
                              return (
                              <button
                                key={step}
                                type="button"
                                title={
                                  !allowed
                                    ? "فضای خالی روی دستگاه/قالب نیست"
                                    : step < 0
                                      ? "۳۰ دقیقه زودتر"
                                      : "۳۰ دقیقه دیرتر"
                                }
                                className="inline-flex size-6 items-center justify-center rounded-md border border-border text-muted-foreground hover:bg-muted hover:text-foreground disabled:opacity-40"
                                disabled={move.isPending || !allowed}
                                onClick={() => {
                                  const next = new Date(
                                    new Date(operation.start_at).getTime() + step * 60_000,
                                  ).toISOString();
                                  void run(() =>
                                    move.mutateAsync({
                                      planId: record.id,
                                      operationId: operation.id,
                                      startAt: next,
                                    }),
                                  );
                                }}
                              >
                                {step < 0 ? (
                                  <Minus className="size-3" />
                                ) : (
                                  <Plus className="size-3" />
                                )}
                              </button>
                              );
                            })}
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>

      <div className="grid gap-3 lg:grid-cols-2">
        <Card>
          <CardHeader title="بار دستگاه‌ها" description="زمان اشغال و تعویض هر دستگاه" />
          <CardBody className="p-0">
            {summary.by_machine.length === 0 ? (
              <div className="p-4">
                <EmptyState title="داده‌ای برای نمایش نیست" />
              </div>
            ) : (
              <div className="divide-y divide-border/60">
                {summary.by_machine.map((machine) => (
                  <div
                    key={machine.machine_id ?? machine.machine_label}
                    className="flex items-center justify-between gap-2 px-4 py-2.5 text-xs"
                  >
                    <span className="text-foreground">{machine.machine_label || "بدون دستگاه"}</span>
                    <span className="text-[11px] text-muted-foreground">
                      {formatNumber(machine.machine_minutes, 0)} دقیقه · تعویض{" "}
                      {formatNumber(machine.setup_minutes)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="مقدار برنامه‌ریزی‌شده هر محصول" />
          <CardBody className="p-0">
            {summary.by_product.length === 0 ? (
              <div className="p-4">
                <EmptyState title="داده‌ای برای نمایش نیست" />
              </div>
            ) : (
              <div className="divide-y divide-border/60">
                {summary.by_product.map((product) => (
                  <div
                    key={product.product_id}
                    className="flex items-center justify-between gap-2 px-4 py-2.5 text-xs"
                  >
                    <span className="text-foreground">{product.product_label}</span>
                    <span className="font-semibold text-foreground">
                      {formatNumber(product.quantity)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </CardBody>
        </Card>
      </div>

      {plan.data.unscheduled?.length ? (
        <Card>
          <CardHeader
            title="سفارش‌های جای‌نگرفته"
            description="دلیل هر مورد؛ پس از رفع محدودیت، برنامه را دوباره بسازید"
          />
          <CardBody className="p-0">
            <div className="divide-y divide-border/60">
              {plan.data.unscheduled.map((item) => (
                <div key={item.order_id} className="px-4 py-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-foreground">{item.order_code}</span>
                    <span className="text-muted-foreground">
                      {formatNumber(item.quantity)} عدد
                    </span>
                  </div>
                  <p className="mt-0.5 text-[11px] text-danger">{item.reason}</p>
                </div>
              ))}
            </div>
          </CardBody>
        </Card>
      ) : null}
    </div>
  );
}
