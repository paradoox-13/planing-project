export type Severity = "critical" | "warning" | "info" | "success";
export type Trend = "up" | "down" | "flat";
export type Tone = "positive" | "negative" | "neutral" | "warning";

export interface Kpi {
  key: string;
  label: string;
  value: number;
  unit: string | null;
  target: number | null;
  delta_percent: number | null;
  trend: Trend;
  tone: Tone;
  hint: string | null;
}

export interface Series {
  key: string;
  label: string;
  values: number[];
}

export interface TimeSeries {
  categories: string[];
  series: Series[];
}

export interface LineProduction {
  line_code: string;
  line_name: string;
  planned: number;
  actual: number;
  utilization_percent: number;
}

export interface ProductMix {
  product_code: string;
  product_name: string;
  quantity: number;
  share_percent: number;
}

export interface MachineUtilization {
  machine_code: string;
  machine_name: string;
  status: string;
  utilization_percent: number;
  production_quantity: number;
  setup_count: number;
  downtime_hours: number;
}

export interface UtilizationHeatmap {
  x_labels: string[];
  y_labels: string[];
  data: number[][];
}

export interface InventoryRow {
  location_code: string;
  location_name: string;
  item_label: string;
  quantity: number;
  capacity: number | null;
  available: number;
  reserved: number;
  in_transit: number;
  uom: string;
}

export interface MaterialRow {
  code: string;
  name: string;
  on_hand: number;
  min_stock: number;
  uom: string;
  shortage: number;
  days_of_cover: number | null;
}

export interface OrderRow {
  order_code: string;
  product_code: string;
  product_name: string;
  quantity: number;
  produced: number;
  remaining: number;
  due_date: string | null;
  priority: string;
  status: string;
  delay_days: number;
}

export interface AlertItem {
  severity: Severity;
  code: string;
  title: string;
  message: string;
  entity_label: string | null;
  occurred_at: string | null;
}

export interface CapacitySummary {
  nominal_hours: number;
  available_hours: number;
  reserved_hours: number;
  free_hours: number;
  utilization_percent: number;
}

export interface OeeBreakdown {
  availability: number;
  performance: number;
  quality: number;
  oee: number;
}

export interface MachineSummary {
  total: number;
  available: number;
  running: number;
  broken: number;
  repairing: number;
  reserved: number;
}

export interface Period {
  /** میلادی ISO؛ نمایش در UI شمسی است. */
  start: string;
  end: string;
}

export type DataSource = "demo" | "sample" | "live";

export interface DashboardOverview {
  data_source: DataSource;
  is_demo: boolean;
  generated_at: string;
  period: Period;
  applied_filters: Record<string, string | null>;
  kpis: Kpi[];
  production_trend: TimeSeries;
  line_production: LineProduction[];
  product_mix: ProductMix[];
  machine_utilization: MachineUtilization[];
  utilization_heatmap: UtilizationHeatmap;
  inventory: InventoryRow[];
  materials: MaterialRow[];
  orders: OrderRow[];
  alerts: AlertItem[];
  capacity: CapacitySummary;
  oee: OeeBreakdown;
  machines: MachineSummary;
}

export interface DashboardFilters {
  dateFrom: string;
  dateTo: string;
  lineCode?: string;
  machineCode?: string;
  shift?: string;
}

export interface FilterOption {
  value: string;
  label: string;
}

export interface FilterOptions {
  lines: FilterOption[];
  machines: FilterOption[];
  shifts: FilterOption[];
}
