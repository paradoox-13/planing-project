"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  confirmReceipt,
  createRecord,
  createTransaction,
  deleteRecord,
  fetchImportBatches,
  fetchImportDefinitions,
  fetchInventorySummary,
  fetchOptions,
  fetchRecord,
  fetchRecords,
  fetchResourceMeta,
  fetchResourceSummary,
  fetchRouteGraph,
  fetchSystemMode,
  fetchWipStatus,
  loadSampleData,
  purgeSampleData,
  updateRecord,
} from "./api";
import type { RecordQuery, RecordRow } from "./types";

export function useResourceMeta() {
  return useQuery({
    queryKey: ["base-data", "meta"],
    queryFn: fetchResourceMeta,
    staleTime: 5 * 60_000,
    retry: 1,
  });
}

export function useResourceSummary() {
  return useQuery({
    queryKey: ["base-data", "summary"],
    queryFn: fetchResourceSummary,
    staleTime: 30_000,
    retry: 1,
  });
}

export function useRecords(resource: string, query: RecordQuery) {
  return useQuery({
    queryKey: ["base-data", "records", resource, query],
    queryFn: () => fetchRecords(resource, query),
    placeholderData: keepPreviousData,
    staleTime: 10_000,
    retry: 1,
  });
}

export function useRecord(resource: string, id: string | null) {
  return useQuery({
    queryKey: ["base-data", "record", resource, id],
    queryFn: () => fetchRecord(resource, id as string),
    enabled: Boolean(id),
    retry: 1,
  });
}

export function useOptions(resource: string | null, search?: string) {
  return useQuery({
    queryKey: ["base-data", "options", resource, search ?? ""],
    queryFn: () => fetchOptions(resource as string, search),
    enabled: Boolean(resource),
    staleTime: 60_000,
    retry: 1,
  });
}

export function useRouteGraph(routeId: string | null) {
  return useQuery({
    queryKey: ["base-data", "route-graph", routeId],
    queryFn: () => fetchRouteGraph(routeId as string),
    enabled: Boolean(routeId),
    retry: 1,
  });
}

function useInvalidateBaseData() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: ["base-data"] });
    void queryClient.invalidateQueries({ queryKey: ["system"] });
    void queryClient.invalidateQueries({ queryKey: ["inventory"] });
    void queryClient.invalidateQueries({ queryKey: ["imports"] });
  };
}

export function useCreateRecord(resource: string) {
  const invalidate = useInvalidateBaseData();
  return useMutation({
    mutationFn: (payload: RecordRow) => createRecord(resource, payload),
    onSuccess: invalidate,
  });
}

export function useUpdateRecord(resource: string) {
  const invalidate = useInvalidateBaseData();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: RecordRow }) =>
      updateRecord(resource, id, payload),
    onSuccess: invalidate,
  });
}

export function useDeleteRecord(resource: string) {
  const invalidate = useInvalidateBaseData();
  return useMutation({
    mutationFn: (id: string) => deleteRecord(resource, id),
    onSuccess: invalidate,
  });
}

export function useSystemMode() {
  return useQuery({
    queryKey: ["system", "mode"],
    queryFn: fetchSystemMode,
    staleTime: 15_000,
    retry: 1,
  });
}

export function useLoadSampleData() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: loadSampleData,
    onSuccess: () => {
      void queryClient.invalidateQueries();
    },
  });
}

export function usePurgeSampleData() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: purgeSampleData,
    onSuccess: () => {
      void queryClient.invalidateQueries();
    },
  });
}

export function useImportDefinitions() {
  return useQuery({
    queryKey: ["imports", "meta"],
    queryFn: fetchImportDefinitions,
    staleTime: 10 * 60_000,
    retry: 1,
  });
}

export function useImportBatches() {
  return useQuery({
    queryKey: ["imports", "batches"],
    queryFn: fetchImportBatches,
    staleTime: 15_000,
    retry: 1,
  });
}

export function useInventorySummary() {
  return useQuery({
    queryKey: ["inventory", "summary"],
    queryFn: fetchInventorySummary,
    staleTime: 15_000,
    retry: 1,
  });
}

export function useWipStatus() {
  return useQuery({
    queryKey: ["inventory", "wip"],
    queryFn: fetchWipStatus,
    staleTime: 15_000,
    retry: 1,
  });
}

export function useCreateTransaction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createTransaction,
    onSuccess: () => {
      void queryClient.invalidateQueries();
    },
  });
}

export function useConfirmReceipt() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: confirmReceipt,
    onSuccess: () => {
      void queryClient.invalidateQueries();
    },
  });
}
