"use client";

import {
  ChevronRight,
  ChevronLeft,
  Loader2,
  Pencil,
  Plus,
  Search,
  Trash2,
  GitBranch,
  RefreshCw,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState, type ReactNode } from "react";

import { RecordForm } from "@/components/base-data/record-form";
import { RouteGraphView } from "@/components/base-data/route-graph";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Modal } from "@/components/ui/modal";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useDeleteRecord,
  useRecords,
  useResourceMeta,
  useOptions,
} from "@/features/base-data/hooks";
import type {
  FieldMeta,
  RecordRow,
  ResourceMeta,
} from "@/features/base-data/types";
import { ApiError } from "@/lib/api";
import { formatJalali, formatJalaliDateTime, formatNumber } from "@/lib/format";

const CELL_INPUT =
  "h-8 min-w-[120px] rounded-lg border border-border bg-surface px-2 text-xs text-foreground outline-none focus:border-primary/60";

function cellValue(field: FieldMeta, row: RecordRow): ReactNode {
  const value = row[field.name];

  if (field.type === "fk") {
    return (
      <span className="text-foreground">{String(row[`${field.name}_label`] ?? "—")}</span>
    );
  }
  if (field.type === "boolean") {
    return value ? <Badge tone="success">بله</Badge> : <Badge>خیر</Badge>;
  }
  if (field.type === "select") {
    const option = field.options.find((item) => item.value === String(value));
    return <span>{option?.label ?? (value ? String(value) : "—")}</span>;
  }
  if (field.type === "date") {
    return <span>{formatJalali(value as string)}</span>;
  }
  if (field.type === "datetime") {
    return <span>{formatJalaliDateTime(value as string)}</span>;
  }
  if (field.type === "time") {
    return (
      <span dir="ltr" className="inline-block">
        {value ? String(value).slice(0, 5) : "—"}
      </span>
    );
  }
  if (field.type === "number") {
    return <span>{value === null || value === undefined ? "—" : formatNumber(Number(value))}</span>;
  }
  if (field.type === "decimal") {
    return (
      <span>
        {value === null || value === undefined
          ? "—"
          : new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 3 }).format(Number(value))}
      </span>
    );
  }
  if (value === null || value === undefined || value === "") return <span>—</span>;
  return <span>{String(value)}</span>;
}

function rowLabel(spec: ResourceMeta, row: RecordRow): string {
  const code = row.code ?? row.order_code ?? row.file_name;
  const name = row.name;
  if (code && name) return `${String(code)} — ${String(name)}`;
  return String(name ?? code ?? row.id ?? "");
}

function FilterInput({ field, value, onChange }: { field: FieldMeta; value: string; onChange: (next: string) => void }) {
  const options = useOptions(field.type === "fk" ? field.resource : null);

  if (field.type === "select") {
    return (
      <select className={CELL_INPUT} value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">همه {field.label}</option>
        {field.options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    );
  }
  if (field.type === "fk") {
    return (
      <select className={CELL_INPUT} value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">همه {field.label}</option>
        {(options.data?.items ?? []).map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    );
  }
  if (field.type === "boolean") {
    return (
      <select className={CELL_INPUT} value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">همه</option>
        <option value="true">بله</option>
        <option value="false">خیر</option>
      </select>
    );
  }
  return (
    <input
      className={CELL_INPUT}
      value={value}
      placeholder={field.label}
      onChange={(event) => onChange(event.target.value)}
    />
  );
}

export function ResourcePage({
  resource,
  headerExtra,
  showRouteGraph = false,
}: {
  resource: string;
  headerExtra?: ReactNode;
  showRouteGraph?: boolean;
}) {
  const meta = useResourceMeta();
  const spec = meta.data?.resources.find((item) => item.name === resource) ?? null;

  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<Record<string, string>>({});
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<RecordRow | null>(null);
  const [deleting, setDeleting] = useState<RecordRow | null>(null);
  const [graphRoute, setGraphRoute] = useState<RecordRow | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search);
      setPage(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [search]);

  const listColumns = useMemo(
    () => (spec ? spec.fields.filter((field) => field.in_list) : []),
    [spec],
  );
  const filterFields = useMemo(
    () =>
      spec
        ? spec.filters
            .map((name) => spec.fields.find((field) => field.name === name))
            .filter((field): field is FieldMeta => Boolean(field))
        : [],
    [spec],
  );

  const records = useRecords(resource, {
    search: debouncedSearch || undefined,
    page,
    pageSize: 25,
    filters,
  });
  const remove = useDeleteRecord(resource);

  const confirmDelete = async () => {
    if (!deleting) return;
    setError(null);
    try {
      await remove.mutateAsync(String(deleting.id));
      setDeleting(null);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "حذف رکورد ممکن نشد.");
    }
  };

  if (meta.isLoading) {
    return <Skeleton className="h-[420px]" />;
  }

  if (meta.error || !spec) {
    return (
      <EmptyState
        title="اطلاعات این بخش دریافت نشد"
        description="اتصال به سرور یا نام موجودیت را بررسی کنید."
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold text-foreground">{spec.label}</h1>
          <p className="mt-1 max-w-2xl text-xs text-muted-foreground">{spec.description}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {headerExtra}
          {spec.read_only ? (
            <Badge tone="info">فقط خواندنی</Badge>
          ) : (
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                setEditing(null);
                setFormOpen(true);
              }}
            >
              <Plus className="size-3.5" /> افزودن {spec.singular}
            </Button>
          )}
          <Button variant="outline" size="sm" onClick={() => void records.refetch()}>
            <RefreshCw className={records.isFetching ? "size-3.5 animate-spin" : "size-3.5"} />
            به‌روزرسانی
          </Button>
        </div>
      </div>

      {error ? (
        <p className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
          {error}
        </p>
      ) : null}

      <Card>
        <CardHeader
          title={`فهرست ${spec.label}`}
          description={`${formatNumber(records.data?.total ?? 0)} رکورد ثبت شده`}
          action={
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute right-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" />
                <input
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="جست‌وجو…"
                  className="h-8 w-44 rounded-lg border border-border bg-surface pr-8 pl-2 text-xs outline-none focus:border-primary/60"
                />
              </div>
              {filterFields.map((field) => (
                <FilterInput
                  key={field.name}
                  field={field}
                  value={filters[field.name] ?? ""}
                  onChange={(next) => {
                    setPage(1);
                    setFilters((current) => ({ ...current, [field.name]: next }));
                  }}
                />
              ))}
            </div>
          }
        />

        <CardBody className="p-0">
          {records.isLoading ? (
            <div className="flex items-center justify-center gap-2 py-14 text-xs text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> در حال دریافت داده…
            </div>
          ) : records.error ? (
            <div className="p-4">
              <EmptyState
                title="دریافت داده ناموفق بود"
                description={
                  records.error instanceof ApiError ? records.error.message : "اتصال را بررسی کنید."
                }
              />
            </div>
          ) : (records.data?.items.length ?? 0) === 0 ? (
            <div className="p-4">
              <EmptyState
                title={`هنوز ${spec.singular}ی ثبت نشده است`}
                description={
                  spec.read_only
                    ? "برای ایجاد داده از بخش‌های دیگر (مثل تراکنش موجودی) استفاده کنید."
                    : "با دکمه افزودن، اولین رکورد را ثبت کنید یا از فایل اکسل وارد کنید."
                }
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-right text-xs">
                <thead>
                  <tr className="border-b border-border bg-muted/40">
                    {listColumns.map((field) => (
                      <th
                        key={field.name}
                        className="whitespace-nowrap px-3 py-2 font-medium text-muted-foreground"
                      >
                        {field.label}
                      </th>
                    ))}
                    <th className="whitespace-nowrap px-3 py-2 font-medium text-muted-foreground">
                      عملیات
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {records.data?.items.map((row) => (
                    <tr
                      key={String(row.id)}
                      className="border-b border-border/60 last:border-0 hover:bg-muted/40"
                    >
                      {listColumns.map((field) => (
                        <td key={field.name} className="whitespace-nowrap px-3 py-2">
                          {cellValue(field, row)}
                        </td>
                      ))}
                      <td className="whitespace-nowrap px-3 py-2">
                        <div className="flex items-center gap-1">
                          {showRouteGraph ? (
                            <Button
                              variant="ghost"
                              size="sm"
                              title="نمایش گراف مسیر"
                              onClick={() => setGraphRoute(row)}
                            >
                              <GitBranch className="size-3.5" /> مسیر
                            </Button>
                          ) : null}
                          {!spec.read_only ? (
                            <>
                              <Button
                                variant="ghost"
                                size="sm"
                                title="ویرایش"
                                onClick={() => {
                                  setEditing(row);
                                  setFormOpen(true);
                                }}
                              >
                                <Pencil className="size-3.5" />
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                title="حذف"
                                onClick={() => setDeleting(row)}
                              >
                                <Trash2 className="size-3.5 text-danger" />
                              </Button>
                            </>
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

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/70 px-4 py-2.5 text-[11px] text-muted-foreground">
          <span>
            صفحه {formatNumber(records.data?.page ?? 1)} از {formatNumber(records.data?.pages || 1)}
          </span>
          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage((current) => Math.max(current - 1, 1))}
            >
              <ChevronRight className="size-3.5" /> قبلی
            </Button>
            <Button
              variant="ghost"
              size="sm"
              disabled={page >= (records.data?.pages ?? 1)}
              onClick={() => setPage((current) => current + 1)}
            >
              بعدی <ChevronLeft className="size-3.5" />
            </Button>
          </div>
        </div>
      </Card>

      {spec.name === "routes" ? (
        <p className="text-[11px] text-muted-foreground">
          عملیات و وابستگی‌های هر مسیر از بخش‌های{" "}
          <Link href="/base-data/route-operations" className="text-primary hover:underline">
            عملیات مسیر
          </Link>{" "}
          و{" "}
          <Link href="/base-data/operation-dependencies" className="text-primary hover:underline">
            وابستگی عملیات
          </Link>{" "}
          مدیریت می‌شود.
        </p>
      ) : null}

      {formOpen ? (
        <RecordForm spec={spec} row={editing} onClose={() => setFormOpen(false)} />
      ) : null}

      <Modal
        open={Boolean(deleting)}
        title={`حذف ${spec.singular}`}
        description="این عملیات رکورد را از فهرست خارج می‌کند (حذف نرم نگه‌داری سابقه)."
        onClose={() => setDeleting(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeleting(null)}>
              انصراف
            </Button>
            <Button
              variant="primary"
              onClick={() => void confirmDelete()}
              disabled={remove.isPending}
            >
              {remove.isPending ? <Loader2 className="size-3.5 animate-spin" /> : null}
              حذف
            </Button>
          </>
        }
      >
        <p className="text-xs text-foreground">
          آیا از حذف «{deleting ? rowLabel(spec, deleting) : ""}» مطمئن هستید؟
        </p>
      </Modal>

      <Modal
        open={Boolean(graphRoute)}
        wide
        title="گراف مسیر تولید"
        description={graphRoute ? rowLabel(spec, graphRoute) : undefined}
        onClose={() => setGraphRoute(null)}
      >
        {graphRoute ? <RouteGraphView routeId={String(graphRoute.id)} /> : null}
      </Modal>
    </div>
  );
}
