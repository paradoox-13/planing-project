import { apiDownload, apiGet, apiSend } from "@/lib/api";

import type {
  CapacityOverview,
  CapacityScenarioResult,
  LineBalanceResult,
  ExecutionActual,
  ExecutionOperation,
  ExecutionSummary,
  Inspection,
  KpiReport,
  PlanComparison,
  PlanDetail,
  PlanJob,
  PlanOperation,
  PlanRecord,
  RecordRow,
} from "./types";

// --------------------------------------------------------------- ظرفیت واقعی
export function fetchActualCapacity(params: {
  start?: string;
  end?: string;
  lineId?: string;
}): Promise<CapacityOverview> {
  return apiGet<CapacityOverview>("/capacity/actual", {
    start: params.start,
    end: params.end,
    line_id: params.lineId,
  });
}

export function simulateCapacityScenario(payload: {
  start: string;
  end: string;
  line_id?: string;
  extra_shift_hours_per_day?: number;
  headcount_factor?: number;
  downtime_factor?: number;
  efficiency_factor?: number;
}): Promise<CapacityScenarioResult> {
  return apiSend<CapacityScenarioResult>("POST", "/capacity/scenario", payload);
}

export function balanceOrdersBetweenLines(payload: {
  start: string;
  end: string;
  line_id?: string;
}): Promise<LineBalanceResult> {
  return apiSend<LineBalanceResult>("POST", "/capacity/balance", payload);
}

// --------------------------------------------------------------- برنامه‌ریزی
export function movePlanOperation(
  planId: string,
  operationId: string,
  startAt: string,
): Promise<PlanOperation> {
  return apiSend<PlanOperation>(
    "PATCH",
    `/planning/plans/${planId}/operations/${operationId}`,
    { start_at: startAt },
  );
}

export function fetchPlans(limit = 50): Promise<{ items: PlanRecord[] }> {
  return apiGet<{ items: PlanRecord[] }>("/planning/plans", { limit });
}

export function fetchPlan(id: string): Promise<PlanDetail> {
  return apiGet<PlanDetail>(`/planning/plans/${id}`);
}

export function generatePlan(payload: RecordRow): Promise<PlanDetail> {
  return apiSend<PlanDetail>("POST", "/planning/plans", payload);
}

export function approvePlan(id: string, actor?: string): Promise<PlanDetail> {
  return apiSend<PlanDetail>("POST", `/planning/plans/${id}/approve`, { actor });
}

export function releasePlan(id: string): Promise<PlanDetail> {
  return apiSend<PlanDetail>("POST", `/planning/plans/${id}/release`);
}

export function replanPlan(id: string, notes?: string): Promise<PlanDetail> {
  return apiSend<PlanDetail>("POST", `/planning/plans/${id}/replan`, { notes });
}

export function comparePlans(id: string, otherId: string): Promise<PlanComparison> {
  return apiGet<PlanComparison>(`/planning/plans/${id}/compare`, { other_id: otherId });
}

export function fetchPlanJobs(limit = 50): Promise<{ items: PlanJob[] }> {
  return apiGet<{ items: PlanJob[] }>("/planning/jobs", { limit });
}

// --------------------------------------------------------------- اجرای تولید
export function fetchExecutionOperations(params?: {
  planId?: string;
}): Promise<{ items: ExecutionOperation[] }> {
  return apiGet<{ items: ExecutionOperation[] }>("/execution/operations", {
    plan_id: params?.planId,
    limit: 300,
  });
}

export function updateOperationStatus(
  id: string,
  status: string,
  notes?: string,
): Promise<ExecutionOperation> {
  return apiSend<ExecutionOperation>("PATCH", `/execution/operations/${id}/status`, {
    status,
    notes,
  });
}

export function fetchExecutionSummary(): Promise<ExecutionSummary> {
  return apiGet<ExecutionSummary>("/execution/summary");
}

export function fetchActuals(limit = 100): Promise<{ items: ExecutionActual[] }> {
  return apiGet<{ items: ExecutionActual[] }>("/execution/actuals", { limit });
}

export function createActual(payload: RecordRow): Promise<ExecutionActual> {
  return apiSend<ExecutionActual>("POST", "/execution/actuals", payload);
}

export function fetchInspections(limit = 100): Promise<{ items: Inspection[] }> {
  return apiGet<{ items: Inspection[] }>("/execution/inspections", { limit });
}

export function createInspection(payload: RecordRow): Promise<Inspection> {
  return apiSend<Inspection>("POST", "/execution/inspections", payload);
}

// --------------------------------------------------------------- گزارش‌ها
export function fetchKpis(params: { start?: string; end?: string }): Promise<KpiReport> {
  return apiGet<KpiReport>("/reports/kpis", { start: params.start, end: params.end });
}

export function downloadPlanExcel(planId: string, name = "plan.xlsx"): Promise<void> {
  return apiDownload(`/reports/export/plan/${planId}`, name);
}

export function downloadPlanPdf(planId: string, name = "plan.pdf"): Promise<void> {
  return apiDownload(`/reports/export/plan/${planId}/pdf`, name);
}

export function downloadActualsExcel(params: {
  start?: string;
  end?: string;
}): Promise<void> {
  return apiDownload("/reports/export/actuals", "actuals.xlsx", {
    start: params.start,
    end: params.end,
  });
}
