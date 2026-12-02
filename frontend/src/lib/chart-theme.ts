export interface ChartPalette {
  text: string;
  axis: string;
  split: string;
  tooltipBg: string;
  tooltipText: string;
  series: string[];
  heatLow: string;
  heatHigh: string;
}

const LIGHT: ChartPalette = {
  text: "#5b6b7f",
  axis: "#d7dfe8",
  split: "rgba(15, 23, 42, 0.06)",
  tooltipBg: "#ffffff",
  tooltipText: "#0f172a",
  series: ["#0f766e", "#0284c7", "#b45309", "#7c3aed", "#15803d", "#be123c"],
  heatLow: "#e6f3f1",
  heatHigh: "#0f766e",
};

const DARK: ChartPalette = {
  text: "#93a4b8",
  axis: "#22303f",
  split: "rgba(255, 255, 255, 0.06)",
  tooltipBg: "#121c29",
  tooltipText: "#e6edf5",
  series: ["#2dd4bf", "#38bdf8", "#fbbf24", "#a78bfa", "#4ade80", "#fb7185"],
  heatLow: "#132430",
  heatHigh: "#2dd4bf",
};

export function paletteFor(theme: "light" | "dark"): ChartPalette {
  return theme === "dark" ? DARK : LIGHT;
}

export const chartFontFamily = "Vazirmatn, Tahoma, sans-serif";

export function tooltipStyle(palette: ChartPalette) {
  return {
    backgroundColor: palette.tooltipBg,
    borderColor: palette.axis,
    borderWidth: 1,
    textStyle: { color: palette.tooltipText, fontFamily: chartFontFamily, fontSize: 12 },
    extraCssText: "direction: rtl; text-align: right; border-radius: 10px; padding: 8px 10px;",
  };
}
