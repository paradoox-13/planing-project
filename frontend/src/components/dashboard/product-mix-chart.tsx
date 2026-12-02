"use client";

import { PieChart } from "lucide-react";
import { useMemo } from "react";
import type { EChartsOption } from "echarts";

import { EChart } from "@/components/charts/echart";
import { useTheme } from "@/components/providers/theme-provider";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import type { ProductMix } from "@/features/dashboard/types";
import { chartFontFamily, paletteFor, tooltipStyle } from "@/lib/chart-theme";
import { formatNumber, formatPercent } from "@/lib/format";

export function ProductMixChart({ data }: { data: ProductMix[] }) {
  const { theme } = useTheme();

  const option = useMemo<EChartsOption>(() => {
    const palette = paletteFor(theme);

    return {
      textStyle: { fontFamily: chartFontFamily, color: palette.text },
      tooltip: {
        trigger: "item",
        ...tooltipStyle(palette),
        formatter: (params: unknown) => {
          const row = params as { name?: string; value?: number; percent?: number; marker?: string };
          return `${row.marker ?? ""}${row.name ?? ""}<br/>${formatNumber(Number(row.value ?? 0))} عدد (${formatPercent(Number(row.percent ?? 0))})`;
        },
      },
      legend: {
        orient: "vertical",
        left: 0,
        top: "center",
        itemWidth: 9,
        itemHeight: 9,
        textStyle: { color: palette.text, fontSize: 10, fontFamily: chartFontFamily },
        formatter: (name: string) => (name.length > 18 ? `${name.slice(0, 18)}…` : name),
      },
      series: [
        {
          type: "pie",
          radius: ["52%", "76%"],
          center: ["64%", "50%"],
          avoidLabelOverlap: true,
          itemStyle: { borderColor: palette.tooltipBg, borderWidth: 2 },
          label: { show: false },
          emphasis: { scale: true, scaleSize: 4 },
          data: data.map((item, index) => ({
            name: item.product_name,
            value: item.quantity,
            itemStyle: { color: palette.series[index % palette.series.length] },
          })),
        },
      ],
    };
  }, [data, theme]);

  return (
    <Card className="h-full">
      <CardHeader title="سهم محصولات از تولید" description="مقدار تولیدشده به تفکیک محصول" icon={PieChart} />
      <CardBody>
        <EChart option={option} height={280} />
      </CardBody>
    </Card>
  );
}
