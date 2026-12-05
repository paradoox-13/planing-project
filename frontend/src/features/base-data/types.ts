export type FieldType =
  | "text"
  | "textarea"
  | "number"
  | "decimal"
  | "boolean"
  | "select"
  | "date"
  | "datetime"
  | "time"
  | "fk";

export interface SelectOption {
  value: string;
  label: string;
}

export interface FieldMeta {
  name: string;
  label: string;
  type: FieldType;
  required: boolean;
  options: SelectOption[];
  resource: string | null;
  in_list: boolean;
  in_form: boolean;
  read_only: boolean;
  help_text: string | null;
  placeholder: string | null;
}

export interface ResourceMeta {
  name: string;
  label: string;
  singular: string;
  description: string;
  read_only: boolean;
  search_fields: string[];
  filters: string[];
  fields: FieldMeta[];
}

export interface ResourceSummary {
  name: string;
  label: string;
  description: string;
  count: number;
  read_only: boolean;
}

export type RecordRow = Record<string, unknown>;

export interface PageResponse {
  items: RecordRow[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface RecordQuery {
  search?: string;
  page?: number;
  pageSize?: number;
  sort?: string;
  order?: "asc" | "desc";
  filters?: Record<string, string | undefined>;
}

export interface RouteGraphNode {
  id: string;
  sequence: number;
  stage_code: string | null;
  stage_name: string | null;
  stage_type: string | null;
  duration_minutes: number;
  capacity_per_hour: number;
  yield_rate: number;
  is_required: boolean;
  is_parallel: boolean;
}

export interface RouteGraphEdge {
  from: string;
  to: string;
  type: string;
  lag_minutes: number;
  transfer_minutes: number;
  explicit: boolean;
}

export interface RouteGraph {
  route_id: string;
  route_code: string;
  product_label: string | null;
  nodes: RouteGraphNode[];
  edges: RouteGraphEdge[];
}

export interface ImportFieldMeta {
  key: string;
  header: string;
  required: boolean;
  type: string;
  example: string | number;
  choices: SelectOption[];
}

export interface ImportDefinition {
  resource: string;
  label: string;
  description: string;
  fields: ImportFieldMeta[];
}

export interface ImportRowResult {
  row: number;
  status: "accepted" | "rejected";
  errors: string[];
  data?: Record<string, unknown>;
}

export interface ImportPreview {
  resource: string;
  label: string;
  file_name: string;
  total_rows: number;
  accepted: number;
  rejected: number;
  rows: ImportRowResult[];
}

export interface ImportCommit extends ImportPreview {
  batch_id: string;
  status: string;
}

export interface ImportBatch {
  id: string;
  file_name: string;
  sheet_name: string | null;
  row_count: number;
  accepted_count: number;
  rejected_count: number;
  status: string;
  imported_by: string | null;
  created_at: string | null;
  notes: string | null;
}

export interface SystemMode {
  app_env: string;
  demo_mode: boolean;
  sample_data_allowed: boolean;
  data_source: "empty" | "sample" | "live" | "mixed";
  real_rows: number;
  sample_rows: number;
  resources: ResourceSummary[];
}

export interface InventorySummary {
  physical_total: number;
  quality_hold_total: number;
  balances: number;
  transactions: number;
  pending_receipts: number;
  locations: number;
  near_capacity_locations: string[];
  today: string;
}

export interface WipStatusItem {
  location_id: string;
  code: string;
  name: string;
  location_type: string;
  capacity_quantity: number;
  used_quantity: number;
  uom: string | null;
  utilization: number | null;
  is_quality_hold: boolean;
}

export interface WipStatus {
  items: WipStatusItem[];
  near_capacity: string[];
}
