"use client";

import { CheckCircle2, Download, FileSpreadsheet, Loader2, Upload, XCircle } from "lucide-react";
import { useRef, useState } from "react";

import { SampleDataPanel } from "@/components/base-data/sample-data-panel";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import {
  useImportBatches,
  useImportDefinitions,
} from "@/features/base-data/hooks";
import {
  commitImport,
  downloadImportTemplate,
  previewImport,
} from "@/features/base-data/api";
import type { ImportCommit, ImportDefinition, ImportPreview } from "@/features/base-data/types";
import { ApiError } from "@/lib/api";
import { formatJalaliDateTime, formatNumber } from "@/lib/format";

const STATUS_LABELS: Record<string, string> = {
  pending: "در انتظار",
  validated: "اعتبارسنجی‌شده",
  committed: "ثبت‌شده",
  rejected: "رد شده",
};

function previewOf(row: Record<string, unknown>): string {
  return Object.entries(row)
    .filter(([, value]) => value !== null && value !== undefined && value !== "")
    .slice(0, 5)
    .map(([key, value]) => `${key}: ${String(value)}`)
    .join(" • ");
}

export function ImportView() {
  const definitions = useImportDefinitions();
  const batches = useImportBatches();
  const fileInput = useRef<HTMLInputElement>(null);

  const [resource, setResource] = useState<string>("products");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [committed, setCommitted] = useState<ImportCommit | null>(null);
  const [busy, setBusy] = useState<"preview" | "commit" | "template" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const definition: ImportDefinition | undefined = definitions.data?.items.find(
    (item) => item.resource === resource,
  );

  const resetResult = () => {
    setPreview(null);
    setCommitted(null);
    setError(null);
    setMessage(null);
  };

  const onPickFile = (picked: File | null) => {
    setFile(picked);
    resetResult();
  };

  const runPreview = async () => {
    if (!file) return;
    setBusy("preview");
    resetResult();
    try {
      const result = await previewImport(resource, file);
      setPreview(result);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "پیش‌نمایش ناموفق بود.");
    } finally {
      setBusy(null);
    }
  };

  const runCommit = async () => {
    if (!file) return;
    setBusy("commit");
    setError(null);
    try {
      const result = await commitImport(resource, file);
      setCommitted(result);
      setPreview(null);
      setMessage(
        `${formatNumber(result.accepted)} ردیف ثبت شد و ${formatNumber(result.rejected)} ردیف رد شد.`,
      );
      void batches.refetch();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "ثبت نهایی ناموفق بود.");
    } finally {
      setBusy(null);
    }
  };

  const runTemplate = async () => {
    setBusy("template");
    setError(null);
    try {
      await downloadImportTemplate(resource);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "دریافت قالب ناموفق بود.");
    } finally {
      setBusy(null);
    }
  };

  const rows = committed?.rows ?? preview?.rows ?? [];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-bold text-foreground">ورود داده و راه‌اندازی</h1>
        <p className="mt-1 max-w-3xl text-xs text-muted-foreground">
          انتخاب حالت داده (نمونه یا واقعی) و ورود اطلاعات پایه از فایل اکسل با اعتبارسنجی کامل.
        </p>
      </div>

      <SampleDataPanel />

      <Card>
        <CardHeader
          title="ورود از فایل اکسل"
          description="ابتدا قالب را دریافت کنید؛ سطر اول فایل باید همان سرستون‌های قالب باشد."
          icon={FileSpreadsheet}
          action={
            <Badge tone="info">xlsx</Badge>
          }
        />
        <CardBody className="space-y-3">
          <div className="flex flex-wrap items-end gap-2">
            <div>
              <label className="mb-1 block text-[11px] font-medium text-muted-foreground">
                نوع داده
              </label>
              <select
                className="h-9 min-w-[240px] rounded-lg border border-border bg-surface px-2.5 text-xs"
                value={resource}
                onChange={(event) => {
                  setResource(event.target.value);
                  setFile(null);
                  resetResult();
                }}
              >
                {(definitions.data?.items ?? []).map((item) => (
                  <option key={item.resource} value={item.resource}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>

            <Button variant="outline" size="md" onClick={() => void runTemplate()} disabled={busy !== null}>
              {busy === "template" ? (
                <Loader2 className="size-3.5 animate-spin" />
              ) : (
                <Download className="size-3.5" />
              )}
              دریافت قالب
            </Button>

            <input
              ref={fileInput}
              type="file"
              accept=".xlsx,.xlsm"
              className="hidden"
              onChange={(event) => onPickFile(event.target.files?.[0] ?? null)}
            />
            <Button variant="outline" size="md" onClick={() => fileInput.current?.click()}>
              <Upload className="size-3.5" /> انتخاب فایل
            </Button>

            <Button
              variant="primary"
              size="md"
              disabled={!file || busy !== null}
              onClick={() => void runPreview()}
            >
              {busy === "preview" ? (
                <Loader2 className="size-3.5 animate-spin" />
              ) : (
                <CheckCircle2 className="size-3.5" />
              )}
              پیش‌نمایش و اعتبارسنجی
            </Button>

            <Button
              variant="primary"
              size="md"
              disabled={!file || busy !== null}
              onClick={() => void runCommit()}
            >
              {busy === "commit" ? (
                <Loader2 className="size-3.5 animate-spin" />
              ) : (
                <FileSpreadsheet className="size-3.5" />
              )}
              ثبت نهایی
            </Button>
          </div>

          {definition ? (
            <p className="text-[11px] leading-5 text-muted-foreground">{definition.description}</p>
          ) : null}

          {file ? (
            <p className="text-[11px] text-muted-foreground">
              فایل انتخاب‌شده: <span className="text-foreground">{file.name}</span>
            </p>
          ) : null}

          {message ? (
            <p className="rounded-lg border border-success/30 bg-success/10 px-3 py-2 text-xs text-success">
              {message}
            </p>
          ) : null}
          {error ? (
            <p className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
              {error}
            </p>
          ) : null}

          {rows.length > 0 ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2 text-[11px]">
                <Badge tone="success">{formatNumber(committed?.accepted ?? preview?.accepted ?? 0)} پذیرفته</Badge>
                <Badge tone="danger">{formatNumber(committed?.rejected ?? preview?.rejected ?? 0)} رد شده</Badge>
                <span className="text-muted-foreground">
                  از {formatNumber(committed?.total_rows ?? preview?.total_rows ?? 0)} ردیف
                </span>
              </div>
              <div className="max-h-[380px] overflow-auto rounded-lg border border-border">
                <table className="w-full border-collapse text-right text-[11px]">
                  <thead className="sticky top-0 bg-muted">
                    <tr>
                      <th className="px-2 py-1.5 font-medium text-muted-foreground">ردیف</th>
                      <th className="px-2 py-1.5 font-medium text-muted-foreground">وضعیت</th>
                      <th className="px-2 py-1.5 font-medium text-muted-foreground">داده / خطا</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((row) => (
                      <tr key={row.row} className="border-t border-border/60">
                        <td className="px-2 py-1.5">{formatNumber(row.row)}</td>
                        <td className="px-2 py-1.5">
                          {row.status === "accepted" ? (
                            <span className="inline-flex items-center gap-1 text-success">
                              <CheckCircle2 className="size-3" /> پذیرفته
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-danger">
                              <XCircle className="size-3" /> رد شده
                            </span>
                          )}
                        </td>
                        <td className="px-2 py-1.5 text-muted-foreground">
                          {row.errors.length > 0 ? (
                            <span className="text-danger">{row.errors.join(" • ")}</span>
                          ) : (
                            previewOf(row.data ?? {})
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="سابقه ورود فایل" description="ردیابی فایل‌های ثبت‌شده و خطاهای آن‌ها" />
        <CardBody className="p-0">
          {(batches.data?.items.length ?? 0) === 0 ? (
            <div className="p-4">
              <EmptyState title="هنوز فایلی ثبت نشده است" />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-right text-xs">
                <thead>
                  <tr className="border-b border-border bg-muted/40">
                    <th className="px-3 py-2 font-medium text-muted-foreground">فایل</th>
                    <th className="px-3 py-2 font-medium text-muted-foreground">دسته</th>
                    <th className="px-3 py-2 font-medium text-muted-foreground">کل</th>
                    <th className="px-3 py-2 font-medium text-muted-foreground">پذیرفته</th>
                    <th className="px-3 py-2 font-medium text-muted-foreground">رد شده</th>
                    <th className="px-3 py-2 font-medium text-muted-foreground">وضعیت</th>
                    <th className="px-3 py-2 font-medium text-muted-foreground">زمان</th>
                  </tr>
                </thead>
                <tbody>
                  {batches.data?.items.map((batch) => (
                    <tr key={batch.id} className="border-b border-border/60 last:border-0">
                      <td className="px-3 py-2">{batch.file_name}</td>
                      <td className="px-3 py-2 text-muted-foreground">{batch.notes ?? "—"}</td>
                      <td className="px-3 py-2">{formatNumber(batch.row_count)}</td>
                      <td className="px-3 py-2 text-success">{formatNumber(batch.accepted_count)}</td>
                      <td className="px-3 py-2 text-danger">{formatNumber(batch.rejected_count)}</td>
                      <td className="px-3 py-2">
                        <Badge tone={batch.status === "committed" ? "success" : "warning"}>
                          {STATUS_LABELS[batch.status] ?? batch.status}
                        </Badge>
                      </td>
                      <td className="px-3 py-2 text-muted-foreground">
                        {formatJalaliDateTime(batch.created_at)}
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
