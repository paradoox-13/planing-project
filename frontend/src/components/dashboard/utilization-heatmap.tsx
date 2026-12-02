"use client";

import { Grid3x3 } from "lucide-react";
import { useMemo } from "react";
import type { EChartsOption } from "echarts";

import { EChart } from "@/components/charts/echart";
import { useTheme } from "@/components/providers/theme-provider";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import type { UtilizationHeatmap as Heatmap } from "@/features/dashboard/types";
import { chartFontFamily, paletteFor, tooltipStyle } from "@/lib/chart-theme";
import { formatPercent } from "@/lib/format";

export function UtilizationHeatmap({ data }: { data: Heatmap }) {
  const { theme } = useTheme();

  const option = useMemo<EChartsOption>(() => {
    const palette = paletteFor(theme);

    return {
      textStyle: { fontFamily: chartFontFamily, color: palette.text },
      grid: { top: 10, right: 12, bottom: 52, left: 12, containLabel: true },
      tooltip: {
        ...tooltipStyle(palette),
        formatter: (params: unknown) => {
          const row = params as { value?: [number, number, number] };
          const [xIndex, yIndex, value] = row.value ?? [0, 0, 0];
          return `${data.y_labels[yIndex] ?? ""} — ساعت ${data.x_labels[xIndex] ?? ""}<br/>بهره‌برداری: ${formatPercent(Number(value))}`;
        },
      },
      xAxis: {
        type: "category",
        data: data.x_labels,
        splitArea: { show: true, areaStyle: { color: ["transparent", palette.split] } },
        axisLine: { lineStyle: { color: palette.axis } },
        axisTick: { show: false },
        axisLabel: { color: palette.text, fontSize: 10 },
      },
      yAxis: {
        type: "category",
        data: data.y_labels,
        splitArea: { show: true },
        axisLine: { lineStyle: { color: palette.axis } },
        axisTick: { show: false },
        axisLabel: { color: palette.text, fontSize: 10 },
      },
      visualMap: {
        min: 0,
        max: 100,
        calculable: false,
        orient: "horizontal",
        left: "center",
        bottom: 0,
        itemWidth: 12,
        itemHeight: 90,
        textStyle: { color: palette.text, fontSize: 10, fontFamily: chartFontFamily },
        inRange: { color: [palette.heatLow, palette.heatHigh] },
      },
      series: [
        {
          type: "heatmap",
          data: data.data,
          label: {
            show: false,
          },
          itemStyle: { borderColor: palette.tooltipBg, borderWidth: 1, borderRadius: 3 },
          emphasis: {
            itemStyle: { borderColor: palette.tooltipText, borderWidth: 1 },
          },
        },
      ],
    };
  }, [data, theme]);

  return (
    <Card className="h-full">
      <CardHeader
        title="نقشه حرارتی بهره‌برداری پرس‌ها"
        description="درصد بهره‌برداری هر پرس در ساعات شیفت کاری"
        icon={Grid3x3}
      />
      <CardBody>
        <EChart option={option} height={300} />
      </CardBody>
    </Card>
  );
}
