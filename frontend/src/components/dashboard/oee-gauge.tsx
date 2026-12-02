"use client";

import { Gauge } from "lucide-react";
import { useMemo } from "react";
import type { EChartsOption } from "echarts";

import { EChart } from "@/components/charts/echart";
import { useTheme } from "@/components/providers/theme-provider";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import type { OeeBreakdown } from "@/features/dashboard/types";
import { chartFontFamily, paletteFor } from "@/lib/chart-theme";
import { formatPercent } from "@/lib/format";

const COMPONENTS: Array<{ key: keyof OeeBreakdown; label: string; hint: string }> = [
  { key: "availability", label: "دسترس‌پذیری", hint: "زمان کارکرد به زمان برنامه‌ریزی‌شده" },
  { key: "performance", label: "عملکرد", hint: "تولید واقعی به ظرفیت اسمی" },
  { key: "quality", label: "کیفیت", hint: "قطعه سالم به کل تولید" },
];

export function OeeGauge({ data }: { data: OeeBreakdown }) {
  const { theme } = useTheme();

  const option = useMemo<EChartsOption>(() => {
    const palette = paletteFor(theme);
    return {
      textStyle: { fontFamily: chartFontFamily, color: palette.text },
      series: [
        {
          type: "gauge",
          startAngle: 210,
          endAngle: -30,
          min: 0,
          max: 100,
          radius: "96%",
          center: ["50%", "62%"],
          progress: { show: true, width: 14, roundCap: true, itemStyle: { color: palette.series[0] } },
          axisLine: { lineStyle: { width: 14, color: [[1, palette.split]] } },
          pointer: { show: false },
          axisTick: { show: false },
          splitLine: { show: false },
          axisLabel: { show: false },
          anchor: { show: false },
          title: {
            show: true,
            offsetCenter: [0, "34%"],
            fontSize: 11,
            color: palette.text,
          },
          detail: {
            valueAnimation: true,
            offsetCenter: [0, "-2%"],
            fontSize: 26,
            fontWeight: "bolder",
            color: palette.tooltipText,
            formatter: (value: number) => formatPercent(value),
          },
          data: [{ value: data.oee, name: "شاخص کلی تجهیزات (OEE)" }],
        },
      ],
    };
  }, [data.oee, theme]);

  return (
    <Card className="h-full">
      <CardHeader title="راندمان تجهیزات" description="OEE و اجزای آن در بازه انتخابی" icon={Gauge} />
      <CardBody className="pt-1">
        <EChart option={option} height={186} />
        <ul className="mt-1 space-y-2.5">
          {COMPONENTS.map((component) => {
            const value = data[component.key];
            return (
              <li key={component.key} className="space-y-1">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="text-muted-foreground">{component.label}</span>
                  <span className="num font-semibold text-foreground">{formatPercent(value)}</span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                  <div
                    className="h-full rounded-full bg-primary"
                    style={{ width: `${Math.min(value, 100)}%` }}
                  />
                </div>
                <p className="text-[10px] text-muted-foreground/80">{component.hint}</p>
              </li>
            );
          })}
        </ul>
      </CardBody>
    </Card>
  );
}
