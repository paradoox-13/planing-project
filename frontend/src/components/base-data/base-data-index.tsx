"use client";

import { ArrowLeft, Database, FileSpreadsheet } from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useResourceSummary, useSystemMode } from "@/features/base-data/hooks";
import { formatNumber } from "@/lib/format";

export function BaseDataIndex() {
  const summary = useResourceSummary();
  const mode = useSystemMode();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold text-foreground">اطلاعات پایه</h1>
          <p className="mt-1 text-xs text-muted-foreground">
            همه موجودیت‌های پایه سامانه؛ افزودن، ویرایش و حذف از هر بخش انجام می‌شود.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {mode.data ? (
            <Badge
              tone={
                mode.data.data_source === "sample"
                  ? "info"
                  : mode.data.data_source === "empty"
                    ? "warning"
                    : "success"
              }
              dot
            >
              {mode.data.data_source === "sample"
                ? "داده نمونه"
                : mode.data.data_source === "empty"
                  ? "پایگاه داده خالی — آماده داده واقعی"
                  : mode.data.data_source === "mixed"
                    ? "داده نمونه و واقعی"
                    : "داده واقعی"}
            </Badge>
          ) : null}
          <Link
            href="/imports"
            className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-primary px-2.5 text-xs font-medium text-primary-foreground hover:opacity-90"
          >
            <FileSpreadsheet className="size-3.5" /> ورود از اکسل
          </Link>
        </div>
      </div>

      {summary.isLoading ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 9 }).map((_, index) => (
            <Skeleton key={index} className="h-24" />
          ))}
        </div>
      ) : summary.error ? (
        <EmptyState title="دریافت اطلاعات ناموفق بود" description="اتصال به سرور را بررسی کنید." />
      ) : (
        <Card>
          <CardHeader
            title="موجودیت‌ها"
            description="تعداد رکوردهای فعال هر بخش"
            icon={Database}
          />
          <CardBody className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
            {(summary.data?.items ?? []).map((item) => (
              <Link
                key={item.name}
                href={`/base-data/${item.name}`}
                className="group flex items-start justify-between gap-2 rounded-lg border border-border/70 bg-surface px-3 py-2.5 transition-colors hover:border-primary/40 hover:bg-primary/5"
              >
                <div>
                  <p className="text-xs font-semibold text-foreground">{item.label}</p>
                  <p className="mt-0.5 line-clamp-2 text-[10px] text-muted-foreground">
                    {item.description}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-1.5">
                  <span className="rounded-md bg-muted px-1.5 py-0.5 text-[11px] font-medium text-foreground">
                    {formatNumber(item.count)}
                  </span>
                  <ArrowLeft className="size-3.5 text-muted-foreground transition-transform group-hover:-translate-x-0.5" />
                </div>
              </Link>
            ))}
          </CardBody>
        </Card>
      )}
    </div>
  );
}
