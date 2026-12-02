"use client";

import { useQuery } from "@tanstack/react-query";

import { apiGet } from "@/lib/api";
import { fetchDashboardOverview } from "./api";
import type { DashboardFilters, FilterOptions } from "./types";

export function useDashboardOverview(filters: DashboardFilters) {
  return useQuery({
    queryKey: ["dashboard", "overview", filters],
    queryFn: () => fetchDashboardOverview(filters),
    staleTime: 30_000,
    refetchOnWindowFocus: false,
    retry: 1,
  });
}

export function useFilterOptions() {
  return useQuery({
    queryKey: ["dashboard", "filter-options"],
    queryFn: () => apiGet<FilterOptions>("/dashboard/filter-options"),
    staleTime: 5 * 60_000,
    retry: 1,
  });
}
