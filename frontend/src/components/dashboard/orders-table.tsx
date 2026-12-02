"use client";

import type { ColumnDef } from "@tanstack/react-table";
import { ClipboardList } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import type { OrderRow } from "@/features/dashboard/types";
import {
  formatJalali,
  formatNumber,
  formatPercent,
  ORDER_STATUS_LABELS,
  PRIORITY_LABELS,
} from "@/lib/format";
import { orderStatusTone, priorityTone } from "@/lib/status";

const columns: ColumnDef<OrderRow, unknown>[] = [
  {
    accessorKey: "order_code",
    header: "کد سفارش",
    cell: ({ row }) => (
      <span className="num font-medium text-foreground" dir="ltr">
        {row.original.order_code}
      </span>
    ),
  },
  {
    accessorKey: "product_name",
    header: "محصول",
    cell: ({ row }) => (
      <div className="flex flex-col">
        <span className="font-medium text-foreground">{row.original.product_name}</span>
        <span className="num text-[10px] text-muted-foreground" dir="ltr">
          {row.original.product_code}
        </span>
      </div>
    ),
  },
  {
    accessorKey: "quantity",
    header: "تعداد سفارش",
    cell: ({ row }) => <span className="num">{formatNumber(row.original.quantity)}</span>,
  },
  {
    id: "progress",
    header: "پیشرفت تولید",
    cell: ({ row }) => {
      const { produced, quantity } = row.original;
      const percent = quantity > 0 ? Math.min((produced / quantity) * 100, 100) : 0;
      return (
        <div className="flex min-w-[120px] items-center gap-2">
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
            <div className="h-full rounded-full bg-primary" style={{ width: `${percent}%` }} />
          </div>
          <span className="num w-16 text-[10px] text-muted-foreground">
            {formatNumber(produced)} ({formatPercent(percent, 0)})
          </span>
        </div>
      );
    },
  },
  {
    accessorKey: "remaining",
    header: "باقیمانده",
    cell: ({ row }) => (
      <span className={`num ${row.original.remaining > 0 ? "text-warning" : "text-success"}`}>
        {formatNumber(row.original.remaining)}
      </span>
    ),
  },
  {
    accessorKey: "due_date",
    header: "موعد تحویل",
    cell: ({ row }) => <span className="num">{formatJalali(row.original.due_date)}</span>,
  },
  {
    accessorKey: "priority",
    header: "اولویت",
    cell: ({ row }) => (
      <Badge tone={priorityTone(row.original.priority)}>
        {PRIORITY_LABELS[row.original.priority] ?? row.original.priority}
      </Badge>
    ),
  },
  {
    accessorKey: "status",
    header: "وضعیت",
    cell: ({ row }) => (
      <Badge tone={orderStatusTone(row.original.status)} dot>
        {ORDER_STATUS_LABELS[row.original.status] ?? row.original.status}
      </Badge>
    ),
  },
  {
    accessorKey: "delay_days",
    header: "تأخیر",
    cell: ({ row }) =>
      row.original.delay_days > 0 ? (
        <Badge tone="danger">{formatNumber(row.original.delay_days)} روز</Badge>
      ) : (
        <span className="text-[10px] text-muted-foreground">بدون تأخیر</span>
      ),
  },
];

export function OrdersTable({ data }: { data: OrderRow[] }) {
  return (
    <Card>
      <CardHeader
        title="سفارشات تولید و وضعیت تحقق"
        description="اولویت، پیشرفت تولید، موعد تحویل و میزان تأخیر هر سفارش"
        icon={ClipboardList}
        action={<Badge tone="info">{formatNumber(data.length)} سفارش</Badge>}
      />
      <CardBody className="p-0">
        <DataTable
          columns={columns}
          data={data}
          initialSorting={[{ id: "delay_days", desc: true }]}
          emptyMessage="سفارشی برای نمایش وجود ندارد."
        />
      </CardBody>
    </Card>
  );
}
