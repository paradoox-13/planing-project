"use client";

import { ArrowLeftRight, Boxes, CircleGauge, Scale, TriangleAlert } from "lucide-react";
import Link from "next/link";

import { ResourcePage } from "@/components/base-data/resource-page";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useInventorySummary, useWipStatus } from "@/features/base-data/hooks";
import { formatNumber } from "@/lib/format";

export function InventoryView() {
  const summary = useInventorySummary();
  const wip = useWipStatus();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold text-foreground">موجودی و انبارها</h1>
          <p className="mt-1 text-xs text-muted-foreground">
            موجودی لحظه‌ای از تراکنش‌ها ساخته می‌شود؛ هر تغییر باید از طریق تراکنش ثبت شود.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            href="/inventory/transactions"
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface px-2.5 text-xs font-medium text-foreground hover:bg-muted"
          >
            <ArrowLeftRight className="size-3.5" /> گردش و انتقال مواد
          </Link>
          <Link
            href="/inventory/wip"
            className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-primary px-2.5 text-xs font-medium text-primary-foreground hover:opacity-90"
          >
            <CircleGauge className="size-3.5" /> ظرفیت انبارهای میانی
          </Link>
        </div>
      </div>

      {summary.isLoading ? (
        <Skeleton className="h-24" />
      ) : (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Card>
            <CardBody className="flex items-center gap-3">
              <span className="grid size-9 place-items-center rounded-lg bg-primary/10 text-primary">
                <Scale className="size-4" />
              </span>
              <div>
                <p className="text-[10px] text-muted-foreground">موجودی فیزیکی کل</p>
                <p className="text-sm font-bold text-foreground">
                  {new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 1 }).format(
                    summary.data?.physical_total ?? 0,
                  )}
                </p>
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody className="flex items-center gap-3">
              <span className="grid size-9 place-items-center rounded-lg bg-warning/10 text-warning">
                <TriangleAlert className="size-4" />
              </span>
              <div>
                <p className="text-[10px] text-muted-foreground">در قرنطینه کیفیت</p>
                <p className="text-sm font-bold text-foreground">
                  {new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 1 }).format(
                    summary.data?.quality_hold_total ?? 0,
                  )}
                </p>
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody className="flex items-center gap-3">
              <span className="grid size-9 place-items-center rounded-lg bg-info/10 text-info">
                <Boxes className="size-4" />
              </span>
              <div>
                <p className="text-[10px] text-muted-foreground">محل‌های نگهداری / مانده‌ها</p>
                <p className="text-sm font-bold text-foreground">
                  {formatNumber(summary.data?.locations ?? 0)} / {formatNumber(summary.data?.balances ?? 0)}
                </p>
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody className="flex items-center gap-3">
              <span className="grid size-9 place-items-center rounded-lg bg-success/10 text-success">
                <ArrowLeftRight className="size-4" />
              </span>
              <div>
                <p className="text-[10px] text-muted-foreground">تراکنش‌های ثبت‌شده</p>
                <p className="text-sm font-bold text-foreground">
                  {formatNumber(summary.data?.transactions ?? 0)}
                </p>
              </div>
            </CardBody>
          </Card>
        </div>
      )}

      {(wip.data?.near_capacity.length ?? 0) > 0 ? (
        <Card>
          <CardHeader
            title="هشدار ظرفیت انبارهای میانی"
            description="این محل‌ها به ظرفیت اسمی نزدیک شده‌اند."
            icon={TriangleAlert}
            action={<Badge tone="warning">{formatNumber(wip.data?.near_capacity.length ?? 0)} محل</Badge>}
          />
          <CardBody className="flex flex-wrap gap-2">
            {wip.data?.near_capacity.map((name) => (
              <Badge key={name} tone="warning">
                {name}
              </Badge>
            ))}
          </CardBody>
        </Card>
      ) : null}

      <ResourcePage resource="balances" />
    </div>
  );
}
