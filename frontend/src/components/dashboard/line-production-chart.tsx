"use client";

import { Layers } from "lucide-react";
import { useMemo } from "react";
import type { EChartsOption } from "echarts";

import { EChart } from "@/components/charts/echart";
import { useTheme } from "@/components/providers/theme-provider";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import type { LineProduction } from "@/features/dashboard/types";
import { chartFontFamily, paletteFor, tooltipStyle } from "@/lib/chart-theme";
import { formatNumber } from "@/lib/format";

export function LineProductionChart({ data }: { data: LineProduction[] }) {
  const { theme } = useTheme();

  const option = useMemo<EChartsOption>(() => {
    const palette = paletteFor(theme);

    return {
      textStyle: { fontFamily: chartFontFamily, color: palette.text },
      grid: { top: 34, right: 8, bottom: 8, left: 8, containLabel: true },
      legend: {
        top: 0,
        right: 0,
        itemWidth: 10,
        itemHeight: 10,
        textStyle: { color: palette.text, fontSize: 11, fontFamily: chartFontFamily },
      },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        ...tooltipStyle(palette),
        formatter: (params: unknown) => {
          const rows = params as Array<{ axisValueLabel?: string; marker?: string; seriesName?: string; value?: number }>;
          if (!rows.length) return "";
          const head = `<div style="font-weight:600;margin-bottom:4px">${rows[0].axisValueLabel ?? ""}</div>`;
          const body = rows
            .map(
              (row) =>
                `<div style="display:flex;align-items:center;gap:6px;justify-content:space-between">
                   <span>${row.marker ?? ""}${row.seriesName ?? ""}</span>
                   <span style="font-weight:600">${formatNumber(Number(row.value ?? 0))}</span>
                 </div>`,
            )
            .join("");
          return head + body;
        },
      },
      xAxis: {
        type: "value",
        splitLine: { lineStyle: { color: palette.split } },
        axisLabel: { color: palette.text, fontSize: 10, formatter: (value: number) => formatNumber(value) },
      },
      yAxis: {
        type: "category",
        data: data.map((line) => line.line_name),
        axisLine: { lineStyle: { color: palette.axis } },
        axisTick: { show: false },
        axisLabel: { color: palette.text, fontSize: 11 },
      },
      series: [
        {
          name: "برنامه",
          type: "bar",
          barWidth: 10,
          itemStyle: { color: palette.series[1], borderRadius: [0, 4, 4, 0] },
          data: data.map((line) => line.planned),
        },
        {
          name: "واقعی",
          type: "bar",
          barWidth: 10,
          itemStyle: { color: palette.series[0], borderRadius: [0, 4, 4, 0] },
          data: data.map((line) => line.actual),
          label: {
            show: true,
            position: "right",
            fontSize: 10,
            color: palette.text,
            formatter: (params: { dataIndex: number }) =>
              `${data[params.dataIndex]?.utilization_percent ?? 0}%`,
          },
        },
      ],
    };
  }, [data, theme]);

  return (
    <Card className="h-full">
      <CardHeader
        title="تولید به تفکیک خط"
        description="مقدار برنامه‌ریزی‌شده، تولید واقعی و درصد بهره‌برداری هر خط"
        icon={Layers}
      />
      <CardBody>
        <EChart option={option} height={280} />
      </CardBody>
    </Card>
  );
}
