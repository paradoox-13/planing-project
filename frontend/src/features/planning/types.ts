export interface CapacityProduct {
  capability_id: string;
  product_id: string;
  product_label: string;
  mold_code: string | null;
  cavities: number;
  cycle_time_seconds: number;
  data_status: string;
  parts_per_hour: number;
  mold_downtime_minutes: number;
  effective_minutes: number;
  capacity_quantity: number;
  capacity_per_shift: number;
}

export interface CapacityMachine {
  machine_id: string;
  code: string;
  name: string;
  machine_type: string;
  status: string;
  is_usable: boolean;
  line_id: string | null;
  line_code: string | null;
  operators_required: number;
  shift_count: number;
  calendar_minutes: number;
  maintenance_minutes: number;
  net_available_minutes: number;
  labour_ratio: number;
  effective_minutes: number;
  effective_hours: number;
  products: CapacityProduct[];
}

export interface CapacityLine {
  line_id: string;
  code: string | null;
  name: string | null;
  calendar_minutes?: number;
  shift_count?: number;
  operators_required: number;
  operator_minutes_available: number;
  operator_minutes_required: number;
  labour_ratio: number;
  machines: number;
}

export interface CapacityOverview {
  period: {
    start: string;
    end: string;
    days: number;
    working_days: number;
    shift_count: number;
  };
  parameters: {
    line_id: string | null;
    shift_minutes_total: number;
    average_shift_minutes: number;
    shifts: {
      id: string;
      code: string;
      name: string;
      start: string;
      end: string;
      break_minutes: number;
      operators_count: number;
    }[];
    line_calendars?: {
      line_id: string | null;
      line_code: string | null;
      minutes: number;
      shift_count: number;
      shifts: string[];
    }[];
  };
  lines: CapacityLine[];
  machines: CapacityMachine[];
  product_capacity: {
    product_id: string;
    product_label: string;
    capacity_quantity: number;
  }[];
  summary: {
    machines: number;
    usable_machines: number;
    available_hours: number;
    maintenance_hours: number;
    operator_minutes_available: number;
    products: number;
    notes: string[];
  };
}

export interface CapacityScenarioResult {
  period: CapacityOverview["period"];
  inputs: {
    extra_shift_hours_per_day: number;
    headcount_factor: number;
    downtime_factor: number;
    efficiency_factor: number;
  };
  base: { available_hours: number; total_quantity: number };
  scenario: { available_hours: number; total_quantity: number };
  delta: { available_hours: number; total_quantity: number; percent: number };
  products: {
    product_id: string;
    product_label: string;
    base_quantity: number;
    scenario_quantity: number;
    delta: number;
  }[];
  notes: string[];
}

export interface LineBalanceResult {
  solver_status: string;
  objective: number | null;
  lines: {
    line_id: string;
    code: string | null;
    capacity_quantity: number;
    assigned_quantity: number;
    load_ratio: number;
    effective_hours: number;
  }[];
  assignments: {
    order_id: string;
    order_code: string;
    product_label: string;
    quantity: number;
    due_date: string | null;
    line_id: string;
    line_code: string | null;
  }[];
  unschedulable: { order_code: string; reason: string; quantity: number }[];
  bottlenecks?: {
    product_label: string;
    demand_quantity: number;
    capacity_quantity: number;
    gap_quantity: number;
  }[];
  notes: string[];
}

export interface PlanRecord {
  id: string;
  name: string;
  version: number;
  status: string;
  horizon_type: string;
  period_start: string;
  period_end: string;
  scope_type: string;
  scope_line_id: string | null;
  solver_status: string | null;
  total_setup_minutes: number;
  setup_count: number;
  scheduled_count: number;
  unscheduled_count: number;
  based_on_plan_id: string | null;
  approved_at: string | null;
  approved_by: string | null;
  created_at: string | null;
  is_demo: boolean;
  notes: string | null;
}

export interface PlanOperation {
  id: string;
  order_id: string | null;
  order_code: string | null;
  product_id: string;
  product_label: string;
  machine_id: string | null;
  machine_label: string;
  mold_id: string | null;
  mold_label: string;
  stage_id: string | null;
  quantity: number;
  produced_quantity: number;
  start_at: string;
  end_at: string;
  setup_minutes: number;
  sequence: number;
  status: string;
  is_locked: boolean;
  notes: string | null;
}

export interface PlanSummary {
  operations: number;
  by_product: {
    product_id: string;
    product_label: string;
    quantity: number;
    operations: number;
    machine_minutes: number;
  }[];
  by_machine: {
    machine_id: string | null;
    machine_label: string;
    operations: number;
    machine_minutes: number;
    setup_minutes: number;
  }[];
  makespan_hours: number;
  setup_minutes: number;
  scheduled_count: number;
  unscheduled_count: number;
}

export interface PlanDetail {
  plan: PlanRecord;
  operations: PlanOperation[];
  summary: PlanSummary;
  unscheduled?: { order_id: string; order_code: string; reason: string; quantity: number }[];
}

export interface PlanComparison {
  left: { plan: PlanRecord; summary: PlanSummary };
  right: { plan: PlanRecord; summary: PlanSummary };
  products: {
    product_label: string;
    left_quantity: number;
    right_quantity: number;
    delta: number;
  }[];
  makespan_delta_hours: number;
  setup_delta_minutes: number;
}

export interface PlanJob {
  id: string;
  plan_id: string | null;
  status: string;
  solver_status: string | null;
  scheduled_count: number;
  unscheduled_count: number;
  duration_seconds: number;
  message: string | null;
  created_at: string | null;
}

export interface ExecutionOperation {
  id: string;
  plan_id: string;
  plan_name: string | null;
  plan_version: number | null;
  order_id: string | null;
  product_id: string;
  product_label: string;
  machine_label: string;
  mold_label: string;
  quantity: number;
  produced_quantity: number;
  remaining_quantity: number;
  start_at: string | null;
  end_at: string | null;
  status: string;
  is_locked: boolean;
}

export interface ExecutionActual {
  id: string;
  scheduled_operation_id: string | null;
  order_code: string | null;
  product_id: string;
  product_label: string;
  machine_label: string;
  started_at: string | null;
  ended_at: string | null;
  good_quantity: number;
  scrap_quantity: number;
  compound_used_quantity: number;
  operator_name: string | null;
  downtime_reason: string | null;
  recorded_by: string | null;
  notes: string | null;
  created_at: string | null;
}

export interface ExecutionSummary {
  planned_quantity: number;
  produced_quantity: number;
  scrap_quantity: number;
  completion_ratio: number;
  scrap_ratio: number;
  actuals: number;
  status_breakdown: Record<string, number>;
  generated_at: string;
}

export interface Inspection {
  id: string;
  product_id: string;
  product_label: string;
  inspected_at: string | null;
  inspected_quantity: number;
  approved_quantity: number;
  rejected_quantity: number;
  reject_reason: string | null;
  rework_possible: boolean;
  inspected_by: string | null;
  notes: string | null;
}

export interface KpiReport {
  period: { start: string; end: string };
  kpis: {
    produced_quantity: number;
    scrap_quantity: number;
    planned_quantity: number;
    scrap_ratio: number;
    quality_ratio: number;
    performance_ratio: number;
    availability_ratio: number;
    oee: number;
    otif: number;
    on_time_orders: number;
    late_orders: number;
    maintenance_hours: number;
    available_hours: number;
  };
  daily: { date: string; good: number; scrap: number }[];
  products: { product_id: string; product_label: string; good: number; scrap: number }[];
}

export type RecordRow = Record<string, unknown>;
