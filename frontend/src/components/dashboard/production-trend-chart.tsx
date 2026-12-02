"use client";

import { Activity } from "lucide-react";
import { useMemo } from "react";
import type { EChartsOption } from "echarts";

import { EChart } from "@/components/charts/echart";
import { useTheme } from "@/components/providers/theme-provider";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import type { TimeSeries } from "@/features/dashboard/types";
import { chartFontFamily, paletteFor, tooltipStyle } from "@/lib/chart-theme";
import { formatJalali, formatNumber } from "@/lib/format";

export function ProductionTrendChart({ data }: { data: TimeSeries }) {
  const { theme } = useTheme();

  const option = useMemo<EChartsOption>(() => {
    const palette = paletteFor(theme);
    const labels = data.categories.map((category) => formatJalali(category, "short"));

    return {
      textStyle: { fontFamily: chartFontFamily, color: palette.text },
      grid: { top: 34, right: 12, bottom: 28, left: 12, containLabel: true },
      legend: {
        data: data.series.map((series) => series.label),
        top: 0,
        right: 0,
        itemWidth: 10,
        itemHeight: 10,
        textStyle: { color: palette.text, fontSize: 11, fontFamily: chartFontFamily },
      },
      tooltip: {
        trigger: "axis",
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
        type: "category",
        data: labels,
        boundaryGap: false,
        axisLine: { lineStyle: { color: palette.axis } },
        axisTick: { show: false },
        axisLabel: { color: palette.text, fontSize: 10, interval: 0, hideOverlap: true },
      },
      yAxis: {
        type: "value",
        splitLine: { lineStyle: { color: palette.split } },
        axisLabel: {
          color: palette.text,
          fontSize: 10,
          formatter: (value: number) => formatNumber(value),
        },
      },
      series: data.series.map((series, index) => ({
        name: series.label,
        type: "line",
        smooth: true,
        showSymbol: false,
        lineStyle: { width: 2.4, color: palette.series[index] },
        itemStyle: { color: palette.series[index] },
        areaStyle:
          index === 0
            ? {
                opacity: 0.14,
                color: palette.series[index],
              }
            : undefined,
        data: series.values,
      })),
    };
  }, [data, theme]);

  return (
    <Card className="h-full">
      <CardHeader
        title="برنامه تولید در برابر تولید واقعی"
        description="مقایسه مقدار برنامه‌ریزی‌شده و مقدار واقعی ثبت‌شده در بازه انتخابی"
        icon={Activity}
      />
      <CardBody>
        <EChart option={option} height={300} />
      </CardBody>
    </Card>
  );
}
