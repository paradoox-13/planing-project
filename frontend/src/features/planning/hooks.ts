"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  approvePlan,
  balanceOrdersBetweenLines,
  comparePlans,
  createActual,
  createInspection,
  fetchActualCapacity,
  fetchActuals,
  fetchExecutionOperations,
  fetchExecutionSummary,
  fetchInspections,
  fetchKpis,
  fetchPlan,
  fetchPlanJobs,
  fetchPlans,
  generatePlan,
  movePlanOperation,
  releasePlan,
  replanPlan,
  simulateCapacityScenario,
  updateOperationStatus,
} from "./api";
import type { RecordRow } from "./types";

export function useActualCapacity(params: { start?: string; end?: string; lineId?: string }) {
  return useQuery({
    queryKey: ["capacity", "actual", params],
    queryFn: () => fetchActualCapacity(params),
    placeholderData: keepPreviousData,
    staleTime: 30_000,
    retry: 1,
  });
}

export function useCapacityScenario() {
  return useMutation({
    mutationFn: (payload: {
      start: string;
      end: string;
      line_id?: string;
      extra_shift_hours_per_day?: number;
      headcount_factor?: number;
      downtime_factor?: number;
      efficiency_factor?: number;
    }) => simulateCapacityScenario(payload),
  });
}

export function useLineBalance() {
  return useMutation({
    mutationFn: (payload: { start: string; end: string; line_id?: string }) =>
      balanceOrdersBetweenLines(payload),
  });
}

export function useMovePlanOperation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      planId,
      operationId,
      startAt,
    }: {
      planId: string;
      operationId: string;
      startAt: string;
    }) => movePlanOperation(planId, operationId, startAt),
    onSuccess: (_data, variables) => {
      void queryClient.invalidateQueries({ queryKey: ["planning", "plan", variables.planId] });
      void queryClient.invalidateQueries({ queryKey: ["planning", "plans"] });
      void queryClient.invalidateQueries({ queryKey: ["execution"] });
      void queryClient.invalidateQueries({ queryKey: ["capacity"] });
    },
  });
}

export function usePlans() {
  return useQuery({
    queryKey: ["planning", "plans"],
    queryFn: () => fetchPlans(),
    staleTime: 10_000,
    retry: 1,
  });
}

export function usePlan(id: string | null) {
  return useQuery({
    queryKey: ["planning", "plan", id],
    queryFn: () => fetchPlan(id as string),
    enabled: Boolean(id),
    staleTime: 10_000,
    retry: 1,
  });
}

export function usePlanJobs() {
  return useQuery({
    queryKey: ["planning", "jobs"],
    queryFn: () => fetchPlanJobs(),
    staleTime: 15_000,
    retry: 1,
  });
}

function useInvalidatePlanning() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: ["planning"] });
    void queryClient.invalidateQueries({ queryKey: ["execution"] });
    void queryClient.invalidateQueries({ queryKey: ["reports"] });
    void queryClient.invalidateQueries({ queryKey: ["capacity"] });
    void queryClient.invalidateQueries({ queryKey: ["inventory"] });
    void queryClient.invalidateQueries({ queryKey: ["base-data"] });
  };
}

export function useGeneratePlan() {
  const invalidate = useInvalidatePlanning();
  return useMutation({
    mutationFn: (payload: RecordRow) => generatePlan(payload),
    onSuccess: invalidate,
  });
}

export function useApprovePlan() {
  const invalidate = useInvalidatePlanning();
  return useMutation({
    mutationFn: ({ id, actor }: { id: string; actor?: string }) => approvePlan(id, actor),
    onSuccess: invalidate,
  });
}

export function useReleasePlan() {
  const invalidate = useInvalidatePlanning();
  return useMutation({
    mutationFn: (id: string) => releasePlan(id),
    onSuccess: invalidate,
  });
}

export function useReplan() {
  const invalidate = useInvalidatePlanning();
  return useMutation({
    mutationFn: ({ id, notes }: { id: string; notes?: string }) => replanPlan(id, notes),
    onSuccess: invalidate,
  });
}

export function useComparePlans() {
  return useMutation({
    mutationFn: ({ id, otherId }: { id: string; otherId: string }) =>
      comparePlans(id, otherId),
  });
}

export function useExecutionOperations(planId?: string) {
  return useQuery({
    queryKey: ["execution", "operations", planId ?? "active"],
    queryFn: () => fetchExecutionOperations({ planId }),
    staleTime: 10_000,
    retry: 1,
  });
}

export function useUpdateOperationStatus() {
  const invalidate = useInvalidatePlanning();
  return useMutation({
    mutationFn: ({
      id,
      status,
      notes,
    }: {
      id: string;
      status: string;
      notes?: string;
    }) => updateOperationStatus(id, status, notes),
    onSuccess: invalidate,
  });
}

export function useExecutionSummary() {
  return useQuery({
    queryKey: ["execution", "summary"],
    queryFn: fetchExecutionSummary,
    staleTime: 15_000,
    retry: 1,
  });
}

export function useActuals() {
  return useQuery({
    queryKey: ["execution", "actuals"],
    queryFn: () => fetchActuals(),
    staleTime: 10_000,
    retry: 1,
  });
}

export function useCreateActual() {
  const invalidate = useInvalidatePlanning();
  return useMutation({
    mutationFn: (payload: RecordRow) => createActual(payload),
    onSuccess: invalidate,
  });
}

export function useInspections() {
  return useQuery({
    queryKey: ["execution", "inspections"],
    queryFn: () => fetchInspections(),
    staleTime: 15_000,
    retry: 1,
  });
}

export function useCreateInspection() {
  const invalidate = useInvalidatePlanning();
  return useMutation({
    mutationFn: (payload: RecordRow) => createInspection(payload),
    onSuccess: invalidate,
  });
}

export function useKpis(params: { start?: string; end?: string }) {
  return useQuery({
    queryKey: ["reports", "kpis", params],
    queryFn: () => fetchKpis(params),
    placeholderData: keepPreviousData,
    staleTime: 30_000,
    retry: 1,
  });
}
