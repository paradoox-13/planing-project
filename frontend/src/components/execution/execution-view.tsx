"use client";

import { ClipboardCheck, Loader2, Play, RefreshCw } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Modal } from "@/components/ui/modal";
import { useOptions } from "@/features/base-data/hooks";
import {
  useActuals,
  useCreateActual,
  useExecutionOperations,
  useExecutionSummary,
  useUpdateOperationStatus,
} from "@/features/planning/hooks";
import type { ExecutionOperation } from "@/features/planning/types";
import { ApiError } from "@/lib/api";
import { formatJalaliDateTime, formatNumber, formatPercent } from "@/lib/format";

const INPUT_CLASS =
  "h-9 w-full rounded-lg border border-border bg-surface px-2.5 text-xs text-foreground outline-none focus:border-primary/60";

const STATUS_LABELS: Record<string, string> = {
  planned: "برنامه‌ریزی‌شده",
  released: "ابلاغ‌شده",
  in_progress: "در حال اجرا",
  paused: "متوقف",
  completed: "تکمیل‌شده",
  blocked: "مسدود",
  cancelled: "لغوشده",
};

function toLocalInput(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`;
}

function statusTone(status: string) {
  if (status === "completed") return "success" as const;
  if (status === "in_progress") return "primary" as const;
  if (status === "blocked" || status === "cancelled") return "danger" as const;
  if (status === "paused") return "warning" as const;
  return "neutral" as const;
}

export function ExecutionView() {
  const operations = useExecutionOperations();
  const summary = useExecutionSummary();
  const actuals = useActuals();
  const createActual = useCreateActual();
  const updateStatus = useUpdateOperationStatus();
  const locations = useOptions("locations");

  const [target, setTarget] = useState<ExecutionOperation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    good: "",
    scrap: "",
    compound: "",
    startedAt: "",
    endedAt: "",
    operator: "",
    producedTo: "",
    compoundFrom: "",
    scrapReason: "",
    notes: "",
  });

  const openForm = (operation: ExecutionOperation) => {
    setError(null);
    setTarget(operation);
    setForm({
      good: String(Math.round(operation.remaining_quantity)),
      scrap: "",
      compound: "",
      startedAt: toLocalInput(operation.start_at),
      endedAt: toLocalInput(operation.end_at),
      operator: "",
      producedTo: "",
      compoundFrom: "",
      scrapReason: "",
      notes: "",
    });
  };

  const submit = async () => {
    if (!target) return;
    setError(null);
    try {
      await createActual.mutateAsync({
        scheduled_operation_id: target.id,
        order_id: target.order_id,
        product_id: target.product_id,
        started_at: form.startedAt ? new Date(form.startedAt).toISOString() : undefined,
        ended_at: form.endedAt ? new Date(form.endedAt).toISOString() : null,
        good_quantity: Number(form.good || 0),
        scrap_quantity: Number(form.scrap || 0),
        compound_used_quantity: Number(form.compound || 0),
        compound_from_location_id: form.compoundFrom || null,
        produced_to_location_id: form.producedTo || null,
        operator_name: form.operator || null,
        scrap_reason: form.scrapReason || null,
        notes: form.notes || null,
      });
      setTarget(null);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "ثبت تولید ممکن نشد.");
    }
  };

  const startOperation = async (operation: ExecutionOperation) => {
    setError(null);
    try {
      await updateStatus.mutateAsync({ id: operation.id, status: "in_progress" });
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "تغییر وضعیت ممکن نشد.");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold text-foreground">اجرای تولید</h1>
          <p className="mt-1 max-w-3xl text-xs text-muted-foreground">
            ثبت مقدار سالم و ضایعات هر عملیات ابلاغ‌شده. ورود محصول به انبار و کسر کامپاند در همان
            تراکنش انجام می‌شود؛ عملیات در حال اجرا در بازنگری برنامه جابه‌جا نمی‌شود.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            void operations.refetch();
            void actuals.refetch();
          }}
        >
          <RefreshCw className="size-3.5" /> به‌روزرسانی
        </Button>
      </div>

      {error ? (
        <p className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
          {error}
        </p>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          { label: "مقدار برنامه‌ریزی‌شده", value: formatNumber(summary.data?.planned_quantity ?? 0) },
          { label: "تولید سالم", value: formatNumber(summary.data?.produced_quantity ?? 0) },
          {
            label: "نرخ تکمیل",
            value: formatPercent((summary.data?.completion_ratio ?? 0) * 100),
          },
          { label: "نرخ ضایعات", value: formatPercent((summary.data?.scrap_ratio ?? 0) * 100) },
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
          title="عملیات برنامه‌های ابلاغ‌شده"
          description="برای ثبت مقدار، دکمه ثبت تولید هر ردیف را بزنید"
          icon={ClipboardCheck}
        />
        <CardBody className="p-0">
          {operations.isLoading ? (
            <div className="flex items-center justify-center gap-2 py-12 text-xs text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> در حال دریافت…
            </div>
          ) : (operations.data?.items.length ?? 0) === 0 ? (
            <div className="p-4">
              <EmptyState
                title="عملیات ابلاغ‌شده‌ای وجود ندارد"
                description="ابتدا در بخش برنامه‌ریزی، برنامه را تأیید و ابلاغ کنید."
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-right text-xs">
                <thead>
                  <tr className="border-b border-border bg-muted/40 text-[11px] text-muted-foreground">
                    <th className="px-3 py-2 font-medium">برنامه</th>
                    <th className="px-3 py-2 font-medium">محصول</th>
                    <th className="px-3 py-2 font-medium">دستگاه</th>
                    <th className="px-3 py-2 font-medium">زمان</th>
                    <th className="px-3 py-2 font-medium">مقدار</th>
                    <th className="px-3 py-2 font-medium">پیشرفت</th>
                    <th className="px-3 py-2 font-medium">وضعیت</th>
                    <th className="px-3 py-2 font-medium">اقدام</th>
                  </tr>
                </thead>
                <tbody>
                  {operations.data?.items.map((operation) => {
                    const progress =
                      operation.quantity > 0
                        ? Math.min(operation.produced_quantity / operation.quantity, 1)
                        : 0;
                    return (
                      <tr
                        key={operation.id}
                        className="border-b border-border/60 last:border-0 hover:bg-muted/30"
                      >
                        <td className="whitespace-nowrap px-3 py-2 text-muted-foreground">
                          {operation.plan_name} v{operation.plan_version}
                        </td>
                        <td className="px-3 py-2">{operation.product_label}</td>
                        <td className="px-3 py-2">{operation.machine_label || "—"}</td>
                        <td className="whitespace-nowrap px-3 py-2 text-[10px] text-muted-foreground">
                          {formatJalaliDateTime(operation.start_at)}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2">
                          {formatNumber(operation.produced_quantity)} /{" "}
                          {formatNumber(operation.quantity)}
                        </td>
                        <td className="px-3 py-2">
                          <div className="h-1.5 w-24 overflow-hidden rounded-full bg-muted">
                            <div
                              className="h-full rounded-full bg-primary"
                              style={{ width: `${progress * 100}%` }}
                            />
                          </div>
                        </td>
                        <td className="px-3 py-2">
                          <Badge tone={statusTone(operation.status)}>
                            {STATUS_LABELS[operation.status] ?? operation.status}
                          </Badge>
                        </td>
                        <td className="whitespace-nowrap px-3 py-2">
                          <div className="flex items-center gap-1">
                            {operation.status === "released" ? (
                              <Button
                                variant="ghost"
                                size="sm"
                                disabled={updateStatus.isPending}
                                onClick={() => void startOperation(operation)}
                              >
                                <Play className="size-3.5" /> شروع
                              </Button>
                            ) : null}
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={operation.remaining_quantity <= 0}
                              onClick={() => openForm(operation)}
                            >
                              ثبت تولید
                            </Button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="آخرین ثبت‌های تولید" description="سالم، ضایعات و کامپاند مصرفی" />
        <CardBody className="p-0">
          {actuals.isLoading ? (
            <div className="flex items-center justify-center gap-2 py-10 text-xs text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> در حال دریافت…
            </div>
          ) : (actuals.data?.items.length ?? 0) === 0 ? (
            <div className="p-4">
              <EmptyState title="هنوز تولیدی ثبت نشده است" />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-right text-xs">
                <thead>
                  <tr className="border-b border-border bg-muted/40 text-[11px] text-muted-foreground">
                    <th className="px-3 py-2 font-medium">زمان شروع</th>
                    <th className="px-3 py-2 font-medium">محصول</th>
                    <th className="px-3 py-2 font-medium">سفارش</th>
                    <th className="px-3 py-2 font-medium">سالم</th>
                    <th className="px-3 py-2 font-medium">ضایعات</th>
                    <th className="px-3 py-2 font-medium">کامپاند</th>
                    <th className="px-3 py-2 font-medium">اپراتور</th>
                  </tr>
                </thead>
                <tbody>
                  {actuals.data?.items.map((actual) => (
                    <tr
                      key={actual.id}
                      className="border-b border-border/60 last:border-0 hover:bg-muted/30"
                    >
                      <td className="whitespace-nowrap px-3 py-2 text-muted-foreground">
                        {formatJalaliDateTime(actual.started_at)}
                      </td>
                      <td className="px-3 py-2">{actual.product_label}</td>
                      <td className="px-3 py-2">{actual.order_code ?? "—"}</td>
                      <td className="px-3 py-2">{formatNumber(actual.good_quantity)}</td>
                      <td className="px-3 py-2 text-danger">
                        {actual.scrap_quantity > 0 ? formatNumber(actual.scrap_quantity) : "—"}
                      </td>
                      <td className="px-3 py-2">
                        {actual.compound_used_quantity > 0
                          ? formatNumber(actual.compound_used_quantity, 1)
                          : "—"}
                      </td>
                      <td className="px-3 py-2">{actual.operator_name ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>

      <Modal
        open={Boolean(target)}
        wide
        title="ثبت تولید"
        description={target ? `${target.product_label} — ${target.machine_label || ""}` : undefined}
        onClose={() => setTarget(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setTarget(null)} disabled={createActual.isPending}>
              انصراف
            </Button>
            <Button
              variant="primary"
              onClick={() => void submit()}
              disabled={createActual.isPending}
            >
              {createActual.isPending ? <Loader2 className="size-3.5 animate-spin" /> : null}
              ثبت
            </Button>
          </>
        }
      >
        {error ? (
          <p className="mb-3 rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
            {error}
          </p>
        ) : null}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {[
            { key: "good" as const, label: "مقدار سالم", type: "number" },
            { key: "scrap" as const, label: "مقدار ضایعات", type: "number" },
            { key: "compound" as const, label: "کامپاند مصرفی", type: "number" },
            { key: "operator" as const, label: "نام اپراتور", type: "text" },
            { key: "startedAt" as const, label: "شروع واقعی", type: "datetime-local" },
            { key: "endedAt" as const, label: "پایان واقعی", type: "datetime-local" },
            { key: "scrapReason" as const, label: "علت ضایعات", type: "text" },
            { key: "notes" as const, label: "یادداشت", type: "text" },
          ].map((field) => (
            <div key={field.key}>
              <label className="mb-1 block text-[11px] font-medium text-muted-foreground">
                {field.label}
              </label>
              <input
                type={field.type}
                step="any"
                className={INPUT_CLASS}
                value={form[field.key]}
                onChange={(event) =>
                  setForm((current) => ({ ...current, [field.key]: event.target.value }))
                }
              />
            </div>
          ))}

          <div>
            <label className="mb-1 block text-[11px] font-medium text-muted-foreground">
              ورود محصول به انبار
            </label>
            <select
              className={INPUT_CLASS}
              value={form.producedTo}
              onChange={(event) =>
                setForm((current) => ({ ...current, producedTo: event.target.value }))
              }
            >
              <option value="">بدون تغییر موجودی</option>
              {(locations.data?.items ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium text-muted-foreground">
              انبار کسر کامپاند
            </label>
            <select
              className={INPUT_CLASS}
              value={form.compoundFrom}
              onChange={(event) =>
                setForm((current) => ({ ...current, compoundFrom: event.target.value }))
              }
            >
              <option value="">بدون کسر کامپاند</option>
              {(locations.data?.items ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </Modal>
    </div>
  );
}
