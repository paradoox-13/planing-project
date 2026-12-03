"use client";

import { ArrowLeft, GitBranch, Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { useRouteGraph } from "@/features/base-data/hooks";

const STAGE_TONES: Record<string, "neutral" | "primary" | "success" | "warning" | "info"> = {
  metal: "info",
  preparation: "primary",
  glue: "warning",
  polymer: "success",
  finishing: "neutral",
  cnc: "info",
  machining: "primary",
  press: "success",
  other: "neutral",
};

export function RouteGraphView({ routeId }: { routeId: string }) {
  const { data, isLoading, error } = useRouteGraph(routeId);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-10 text-xs text-muted-foreground">
        <Loader2 className="size-4 animate-spin" /> در حال دریافت مسیر…
      </div>
    );
  }

  if (error || !data) {
    return <EmptyState title="مسیر تولید دریافت نشد" description="اتصال به سرور را بررسی کنید." />;
  }

  if (data.nodes.length === 0) {
    return (
      <EmptyState
        title="این مسیر هنوز عملیاتی ندارد"
        description="برای ساخت گراف، از منوی «عملیات مسیر» عملیات‌ها را با ترتیب اضافه کنید."
      />
    );
  }

  const ordered = [...data.nodes].sort((a, b) => a.sequence - b.sequence);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <Badge tone="primary" dot>
          {data.route_code}
        </Badge>
        <span>{data.product_label ?? "—"}</span>
        <span className="mr-auto">
          {data.nodes.length} عملیات • {data.edges.length} وابستگی
        </span>
      </div>

      <div className="flex items-stretch gap-2 overflow-x-auto pb-2">
        {ordered.map((node, index) => (
          <div key={node.id} className="flex items-center gap-2">
            {index > 0 ? <ArrowLeft className="size-4 shrink-0 text-muted-foreground" /> : null}
            <div className="min-w-[168px] rounded-xl border border-border bg-surface p-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] text-muted-foreground">مرحله {node.sequence}</span>
                {node.is_parallel ? <Badge tone="warning">موازی</Badge> : null}
              </div>
              <p className="mt-1 text-xs font-semibold text-foreground">{node.stage_name ?? "—"}</p>
              <div className="mt-2 flex flex-wrap items-center gap-1">
                <Badge tone={STAGE_TONES[node.stage_type ?? "other"] ?? "neutral"}>
                  {node.stage_code ?? "—"}
                </Badge>
                {node.is_required ? <Badge tone="info">الزامی</Badge> : <Badge>اختیاری</Badge>}
              </div>
              <p className="mt-2 text-[10px] text-muted-foreground">
                مدت استاندارد: {node.duration_minutes > 0 ? `${node.duration_minutes} دقیقه` : "—"}
              </p>
            </div>
          </div>
        ))}
      </div>

      <div className="rounded-lg border border-border/70 bg-muted/40 p-3">
        <p className="mb-1.5 flex items-center gap-1.5 text-[11px] font-medium text-foreground">
          <GitBranch className="size-3.5" /> وابستگی‌ها
        </p>
        <ul className="space-y-1 text-[11px] text-muted-foreground">
          {data.edges.map((edge, index) => {
            const from = data.nodes.find((node) => node.id === edge.from);
            const to = data.nodes.find((node) => node.id === edge.to);
            return (
              <li key={`${edge.from}-${edge.to}-${index}`}>
                {from?.stage_name ?? "—"} ← {to?.stage_name ?? "—"}
                {edge.explicit ? (
                  <span className="mr-1 text-primary"> (وابستگی ثبت‌شده)</span>
                ) : (
                  <span className="mr-1"> (زنجیره ترتیبی)</span>
                )}
                {edge.transfer_minutes > 0 ? (
                  <span className="mr-1">— انتقال {edge.transfer_minutes} دقیقه</span>
                ) : null}
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
