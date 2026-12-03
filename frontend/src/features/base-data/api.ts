import { apiDownload, apiGet, apiSend, apiUpload } from "@/lib/api";
import type {
  ImportBatch,
  ImportCommit,
  ImportDefinition,
  ImportPreview,
  InventorySummary,
  PageResponse,
  RecordQuery,
  RecordRow,
  ResourceMeta,
  ResourceSummary,
  RouteGraph,
  SelectOption,
  SystemMode,
  WipStatus,
} from "./types";

export function fetchResourceMeta(): Promise<{ resources: ResourceMeta[] }> {
  return apiGet<{ resources: ResourceMeta[] }>("/base-data/meta");
}

export function fetchResourceSummary(): Promise<{ items: ResourceSummary[] }> {
  return apiGet<{ items: ResourceSummary[] }>("/base-data/summary");
}

export function fetchRecords(resource: string, query: RecordQuery): Promise<PageResponse> {
  const filters = Object.fromEntries(
    Object.entries(query.filters ?? {}).filter(([, value]) => value !== undefined && value !== ""),
  );
  return apiGet<PageResponse>(`/base-data/${resource}`, {
    search: query.search,
    page: query.page ?? 1,
    page_size: query.pageSize ?? 25,
    sort: query.sort,
    order: query.order,
    ...filters,
  });
}

export function fetchRecord(resource: string, id: string): Promise<RecordRow> {
  return apiGet<RecordRow>(`/base-data/${resource}/${id}`);
}

export function fetchOptions(resource: string, search?: string): Promise<{ items: SelectOption[] }> {
  return apiGet<{ items: SelectOption[] }>(`/base-data/${resource}/options`, {
    search,
    limit: 50,
  });
}

export function createRecord(resource: string, payload: RecordRow): Promise<RecordRow> {
  return apiSend<RecordRow>("POST", `/base-data/${resource}`, payload);
}

export function updateRecord(
  resource: string,
  id: string,
  payload: RecordRow,
): Promise<RecordRow> {
  return apiSend<RecordRow>("PATCH", `/base-data/${resource}/${id}`, payload);
}

export function deleteRecord(resource: string, id: string): Promise<{ deleted: boolean }> {
  return apiSend<{ deleted: boolean }>("DELETE", `/base-data/${resource}/${id}`);
}

export function fetchRouteGraph(routeId: string): Promise<RouteGraph> {
  return apiGet<RouteGraph>(`/base-data/routes/${routeId}/graph`);
}

export function fetchSystemMode(): Promise<SystemMode> {
  return apiGet<SystemMode>("/system/mode");
}

export function loadSampleData(): Promise<{ loaded: boolean; total_rows: number }> {
  return apiSend<{ loaded: boolean; total_rows: number }>("POST", "/system/sample-data/load");
}

export function purgeSampleData(): Promise<{ purged: boolean; removed_rows: number }> {
  return apiSend<{ purged: boolean; removed_rows: number }>("POST", "/system/sample-data/purge");
}

export function fetchImportDefinitions(): Promise<{ items: ImportDefinition[] }> {
  return apiGet<{ items: ImportDefinition[] }>("/imports/meta");
}

export function fetchImportBatches(): Promise<{ items: ImportBatch[] }> {
  return apiGet<{ items: ImportBatch[] }>("/imports/batches");
}

export function previewImport(resource: string, file: File): Promise<ImportPreview> {
  return apiUpload<ImportPreview>(`/imports/${resource}/preview`, file);
}

export function commitImport(resource: string, file: File): Promise<ImportCommit> {
  return apiUpload<ImportCommit>(`/imports/${resource}/commit`, file);
}

export function downloadImportTemplate(resource: string): Promise<void> {
  return apiDownload(`/imports/templates/${resource}`, `template-${resource}.xlsx`);
}

export function fetchInventorySummary(): Promise<InventorySummary> {
  return apiGet<InventorySummary>("/inventory/summary");
}

export function fetchWipStatus(): Promise<WipStatus> {
  return apiGet<WipStatus>("/inventory/wip");
}

export function createTransaction(payload: RecordRow): Promise<RecordRow> {
  return apiSend<RecordRow>("POST", "/inventory/transactions", payload);
}

export function confirmReceipt(id: string): Promise<RecordRow> {
  return apiSend<RecordRow>("POST", `/inventory/receipts/${id}/confirm`);
}
