"use client";

import type { ColumnDef } from "@tanstack/react-table";
import { FlaskConical } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import type { MaterialRow } from "@/features/dashboard/types";
import { formatNumber } from "@/lib/format";

const columns: ColumnDef<MaterialRow, unknown>[] = [
  {
    accessorKey: "name",
    header: "کامپاند",
    cell: ({ row }) => (
      <div className="flex flex-col">
        <span className="font-medium text-foreground">{row.original.name}</span>
        <span className="num text-[10px] text-muted-foreground" dir="ltr">
          {row.original.code}
        </span>
      </div>
    ),
  },
  {
    accessorKey: "on_hand",
    header: "موجودی",
    cell: ({ row }) => (
      <span className="num">
        {formatNumber(row.original.on_hand)}
        <span className="ms-1 text-[10px] text-muted-foreground">{row.original.uom}</span>
      </span>
    ),
  },
  {
    accessorKey: "min_stock",
    header: "حداقل موجودی",
    cell: ({ row }) => (
      <span className="num text-muted-foreground">
        {formatNumber(row.original.min_stock)}
        <span className="ms-1 text-[10px]">{row.original.uom}</span>
      </span>
    ),
  },
  {
    accessorKey: "shortage",
    header: "وضعیت تأمین",
    cell: ({ row }) =>
      row.original.shortage > 0 ? (
        <Badge tone="danger">
          کمبود {formatNumber(row.original.shortage)} {row.original.uom}
        </Badge>
      ) : (
        <Badge tone="success">کافی</Badge>
      ),
  },
  {
    accessorKey: "days_of_cover",
    header: "پوشش (روز)",
    cell: ({ row }) => (
      <span className="num">{row.original.days_of_cover ? formatNumber(row.original.days_of_cover, 1) : "—"}</span>
    ),
  },
];

export function MaterialsTable({ data }: { data: MaterialRow[] }) {
  return (
    <Card className="h-full">
      <CardHeader
        title="موجودی مواد اولیه و کامپاند"
        description="مقایسه موجودی فعلی با حداقل موجودی تعریف‌شده"
        icon={FlaskConical}
      />
      <CardBody className="p-0">
        <DataTable
          columns={columns}
          data={data}
          emptyMessage="کامپاندی ثبت نشده است."
          initialSorting={[{ id: "shortage", desc: true }]}
        />
      </CardBody>
    </Card>
  );
}
