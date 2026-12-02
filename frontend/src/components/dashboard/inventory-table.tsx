"use client";

import type { ColumnDef } from "@tanstack/react-table";
import { Warehouse } from "lucide-react";

import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import type { InventoryRow } from "@/features/dashboard/types";
import { formatNumber, formatPercent } from "@/lib/format";

const columns: ColumnDef<InventoryRow, unknown>[] = [
  {
    accessorKey: "location_name",
    header: "محل نگهداری",
    cell: ({ row }) => (
      <div className="flex flex-col">
        <span className="font-medium text-foreground">{row.original.location_name}</span>
        <span className="num text-[10px] text-muted-foreground" dir="ltr">
          {row.original.location_code}
        </span>
      </div>
    ),
  },
  {
    accessorKey: "quantity",
    header: "موجودی فیزیکی",
    cell: ({ row }) => (
      <span className="num font-semibold">{formatNumber(row.original.quantity)}</span>
    ),
  },
  {
    id: "usage",
    header: "اشغال ظرفیت",
    cell: ({ row }) => {
      const { quantity, capacity } = row.original;
      if (!capacity) return <span className="text-muted-foreground">—</span>;
      const percent = Math.min((quantity / capacity) * 100, 100);
      return (
        <div className="flex min-w-[100px] items-center gap-2">
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
            <div
              className={`h-full rounded-full ${percent > 85 ? "bg-danger" : percent > 70 ? "bg-warning" : "bg-primary"}`}
              style={{ width: `${percent}%` }}
            />
          </div>
          <span className="num w-9 text-[10px] text-muted-foreground">{formatPercent(percent, 0)}</span>
        </div>
      );
    },
  },
  {
    accessorKey: "available",
    header: "قابل استفاده",
    cell: ({ row }) => <span className="num text-success">{formatNumber(row.original.available)}</span>,
  },
  {
    accessorKey: "reserved",
    header: "رزروشده",
    cell: ({ row }) => <span className="num text-warning">{formatNumber(row.original.reserved)}</span>,
  },
  {
    accessorKey: "in_transit",
    header: "در راه",
    cell: ({ row }) => <span className="num text-muted-foreground">{formatNumber(row.original.in_transit)}</span>,
  },
];

export function InventoryTable({ data }: { data: InventoryRow[] }) {
  return (
    <Card className="h-full">
      <CardHeader
        title="موجودی انبارها و محل‌های نگهداری"
        description="موجودی فیزیکی، قابل استفاده، رزروشده و در راه"
        icon={Warehouse}
      />
      <CardBody className="p-0">
        <DataTable columns={columns} data={data} emptyMessage="موجودی ثبت نشده است." />
      </CardBody>
    </Card>
  );
}
