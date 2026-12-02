import { apiGet } from "@/lib/api";
import type { DashboardFilters, DashboardOverview } from "./types";

export function fetchDashboardOverview(filters: DashboardFilters): Promise<DashboardOverview> {
  return apiGet<DashboardOverview>("/dashboard/overview", {
    date_from: filters.dateFrom,
    date_to: filters.dateTo,
    line_code: filters.lineCode,
    machine_code: filters.machineCode,
    shift: filters.shift,
  });
}
