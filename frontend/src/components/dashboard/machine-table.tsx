"use client";

import type { ColumnDef } from "@tanstack/react-table";
import { Factory } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import type { MachineUtilization } from "@/features/dashboard/types";
import { formatNumber, formatPercent, MACHINE_STATUS_LABELS } from "@/lib/format";
import { machineStatusTone, utilizationTone } from "@/lib/status";

const columns: ColumnDef<MachineUtilization, unknown>[] = [
  {
    accessorKey: "machine_name",
    header: "دستگاه",
    cell: ({ row }) => (
      <div className="flex flex-col">
        <span className="font-medium text-foreground">{row.original.machine_name}</span>
        <span className="num text-[10px] text-muted-foreground" dir="ltr">
          {row.original.machine_code}
        </span>
      </div>
    ),
  },
  {
    accessorKey: "status",
    header: "وضعیت",
    cell: ({ row }) => (
      <Badge tone={machineStatusTone(row.original.status)} dot>
        {MACHINE_STATUS_LABELS[row.original.status] ?? row.original.status}
      </Badge>
    ),
  },
  {
    accessorKey: "utilization_percent",
    header: "بهره‌برداری",
    cell: ({ row }) => {
      const value = row.original.utilization_percent;
      return (
        <div className="flex min-w-[110px] items-center gap-2">
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
            <div
              className={`h-full rounded-full ${
                utilizationTone(value) === "success"
                  ? "bg-success"
                  : utilizationTone(value) === "info"
                    ? "bg-info"
                    : "bg-warning"
              }`}
              style={{ width: `${Math.min(value, 100)}%` }}
            />
          </div>
          <span className="num w-10 text-[10px] text-muted-foreground">{formatPercent(value, 0)}</span>
        </div>
      );
    },
  },
  {
    accessorKey: "production_quantity",
    header: "تولید (عدد)",
    cell: ({ row }) => <span className="num">{formatNumber(row.original.production_quantity)}</span>,
  },
  {
    accessorKey: "setup_count",
    header: "تعویض قالب",
    cell: ({ row }) => <span className="num">{formatNumber(row.original.setup_count)}</span>,
  },
  {
    accessorKey: "downtime_hours",
    header: "توقف (ساعت)",
    cell: ({ row }) => (
      <span className={`num ${row.original.downtime_hours > 5 ? "text-danger" : ""}`}>
        {formatNumber(row.original.downtime_hours, 1)}
      </span>
    ),
  },
];

export function MachineTable({ data }: { data: MachineUtilization[] }) {
  return (
    <Card className="h-full">
      <CardHeader
        title="وضعیت پرس‌ها و بهره‌برداری"
        description="مرتب‌سازی با کلیک روی عنوان ستون‌ها"
        icon={Factory}
      />
      <CardBody className="p-0">
        <DataTable
          columns={columns}
          data={data}
          initialSorting={[{ id: "utilization_percent", desc: true }]}
          emptyMessage="هیچ دستگاه فعالی ثبت نشده است."
        />
      </CardBody>
    </Card>
  );
}
