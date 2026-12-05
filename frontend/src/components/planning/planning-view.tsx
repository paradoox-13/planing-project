"use client";

import { CalendarRange, Loader2, Play, RefreshCw, Sparkles } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { PeriodPicker, isoShift, isoToday } from "@/components/planning/period-picker";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { useOptions } from "@/features/base-data/hooks";
import { useGeneratePlan, usePlans, useReleasePlan } from "@/features/planning/hooks";
import type { PlanRecord } from "@/features/planning/types";
import { ApiError } from "@/lib/api";
import { formatJalali, formatNumber } from "@/lib/format";

const INPUT_CLASS =
  "h-9 w-full rounded-lg border border-border bg-surface px-2.5 text-xs text-foreground outline-none focus:border-primary/60";

export const PLAN_STATUS_LABELS: Record<string, string> = {
  draft: "پیش‌نویس",
  planned: "برنامه‌ریزی‌شده",
  approved: "تأییدشده",
  released: "ابلاغ‌شده",
  in_progress: "در حال اجرا",
  partially_completed: "تکمیل جزئی",
  completed: "تکمیل‌شده",
  cancelled: "لغوشده",
  blocked: "متوقف",
};

export function planStatusTone(status: string): BadgeTone {
  if (["approved", "released", "in_progress"].includes(status)) return "primary";
  if (["completed"].includes(status)) return "success";
  if (["cancelled", "blocked"].includes(status)) return "danger";
  if (["partially_completed"].includes(status)) return "warning";
  return "neutral";
}

export function PlanningView() {
  const router = useRouter();
  const plans = usePlans();
  const generate = useGeneratePlan();
  const release = useReleasePlan();
  const lines = useOptions("lines");

  const [period, setPeriod] = useState({ start: isoToday(), end: isoShift(6) });
  const [name, setName] = useState("");
  const [lineId, setLineId] = useState("");
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    setError(null);
    try {
      const result = await generate.mutateAsync({
        period_start: period.start,
        period_end: period.end,
        name: name || null,
        scope_line_id: lineId || null,
      });
      router.push(`/planning/${result.plan.id}`);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "تولید برنامه ممکن نشد.");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold text-foreground">برنامه‌ریزی تولید</h1>
          <p className="mt-1 max-w-3xl text-xs text-muted-foreground">
            زمان‌بندی با ظرفیت محدود: سفارشات فعال بر اساس تاریخ تحویل و اولویت چیده می‌شوند، زمان
            تعویض از ماتریس تعویض می‌آید و هر عملیات داخل بلوک‌های کاری شیفت جای می‌گیرد.
          </p>
        </div>
        <Badge tone="info">موتور داخلی (ظرفیت محدود)</Badge>
      </div>

      <Card>
        <CardHeader
          title="تولید نسخه جدید برنامه"
          description="هر اجرا یک نسخه تازه می‌سازد؛ نسخه‌های قبلی برای مقایسه حفظ می‌شوند."
          icon={Sparkles}
        />
        <CardBody className="space-y-3">
          {error ? (
            <p className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
              {error}
            </p>
          ) : null}
          <div className="flex flex-wrap items-end gap-2">
            <div className="w-56">
              <label className="mb-1 block text-[11px] text-muted-foreground">نام برنامه</label>
              <input
                className={INPUT_CLASS}
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder="مثلاً برنامه هفته اول"
              />
            </div>
            <PeriodPicker start={period.start} end={period.end} onChange={setPeriod} />
            <div className="w-48">
              <label className="mb-1 block text-[11px] text-muted-foreground">محدوده خط</label>
              <select
                className={INPUT_CLASS}
                value={lineId}
                onChange={(event) => setLineId(event.target.value)}
              >
                <option value="">کل کارخانه</option>
                {(lines.data?.items ?? []).map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
            <Button
              variant="primary"
              size="md"
              disabled={generate.isPending}
              onClick={() => void submit()}
            >
              {generate.isPending ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <Play className="size-4" />
              )}
              تولید برنامه
            </Button>
          </div>
          <p className="text-[10px] text-muted-foreground">
            نکته: سفارشات بدون مسیر فعال یا بدون ظرفیت کافی در فهرست «جای‌نگرفته‌ها» گزارش می‌شوند.
          </p>
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="نسخه‌های برنامه"
          description="تأیید، ابلاغ و بازنگری هر نسخه از همین فهرست"
          icon={CalendarRange}
          action={
            <Button variant="outline" size="sm" onClick={() => void plans.refetch()}>
              <RefreshCw className={plans.isFetching ? "size-3.5 animate-spin" : "size-3.5"} />
              به‌روزرسانی
            </Button>
          }
        />
        <CardBody className="p-0">
          {plans.isLoading ? (
            <div className="flex items-center justify-center gap-2 py-12 text-xs text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> در حال دریافت…
            </div>
          ) : (plans.data?.items.length ?? 0) === 0 ? (
            <div className="p-4">
              <EmptyState
                title="هنوز برنامه‌ای ساخته نشده است"
                description="با انتخاب بازه و دکمه «تولید برنامه»، اولین نسخه ساخته می‌شود."
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-right text-xs">
                <thead>
                  <tr className="border-b border-border bg-muted/40 text-[11px] text-muted-foreground">
                    <th className="px-3 py-2 font-medium">برنامه</th>
                    <th className="px-3 py-2 font-medium">نسخه</th>
                    <th className="px-3 py-2 font-medium">بازه</th>
                    <th className="px-3 py-2 font-medium">وضعیت</th>
                    <th className="px-3 py-2 font-medium">عملیات</th>
                    <th className="px-3 py-2 font-medium">جای‌نگرفته</th>
                    <th className="px-3 py-2 font-medium">تعویض (دقیقه)</th>
                    <th className="px-3 py-2 font-medium">عملیات</th>
                  </tr>
                </thead>
                <tbody>
                  {plans.data?.items.map((plan: PlanRecord) => (
                    <tr
                      key={plan.id}
                      className="border-b border-border/60 last:border-0 hover:bg-muted/30"
                    >
                      <td className="px-3 py-2">
                        <Link
                          href={`/planning/${plan.id}`}
                          className="font-medium text-foreground hover:text-primary"
                        >
                          {plan.name}
                        </Link>
                        {plan.based_on_plan_id ? (
                          <span className="mr-1 text-[10px] text-muted-foreground">(بازنگری)</span>
                        ) : null}
                      </td>
                      <td className="px-3 py-2">{formatNumber(plan.version)}</td>
                      <td className="whitespace-nowrap px-3 py-2 text-muted-foreground">
                        {formatJalali(plan.period_start)} — {formatJalali(plan.period_end)}
                      </td>
                      <td className="px-3 py-2">
                        <Badge tone={planStatusTone(plan.status)}>
                          {PLAN_STATUS_LABELS[plan.status] ?? plan.status}
                        </Badge>
                      </td>
                      <td className="px-3 py-2">{formatNumber(plan.scheduled_count)}</td>
                      <td className="px-3 py-2">
                        {plan.unscheduled_count > 0 ? (
                          <span className="text-danger">{formatNumber(plan.unscheduled_count)}</span>
                        ) : (
                          "۰"
                        )}
                      </td>
                      <td className="px-3 py-2">{formatNumber(plan.total_setup_minutes)}</td>
                      <td className="whitespace-nowrap px-3 py-2">
                        <div className="flex items-center gap-1">
                          <Link href={`/planning/${plan.id}`}>
                            <Button variant="ghost" size="sm">
                              جزئیات
                            </Button>
                          </Link>
                          {plan.status === "approved" ? (
                            <Button
                              variant="ghost"
                              size="sm"
                              disabled={release.isPending}
                              onClick={() => void release.mutateAsync(plan.id)}
                            >
                              ابلاغ
                            </Button>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
