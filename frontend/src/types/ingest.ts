export interface IngestFileStatus {
  filename: string;
  doc_number: string;
  title: string;
  series: string | null;
  doc_type: string | null;
  version: string | null;
  word_count: number;
  status: "new" | "changed" | "unchanged" | "error";
  error: string | null;
  chunk_count: number;
  embedded_chunks: number;
}

export interface IngestTotals {
  files: number;
  new: number;
  changed: number;
  unchanged: number;
  errors: number;
  chunks: number;
  embedded: number;
  embedding_coverage: number;
}

export interface IngestStatusResponse {
  doctrine_path: string;
  doctrine_folders: string[];
  totals: IngestTotals;
  files: IngestFileStatus[];
}

export interface IngestStats {
  created: number;
  updated: number;
  skipped: number;
  chunks: number;
  embedding_failures: number;
  errors: string[];
}

export interface IngestResultResponse {
  message: string;
  stats: IngestStats;
}

// --- External market-data imports ---

export interface ExternalFileStatus {
  filename: string;
  source_type: string | null;
  domain: string | null;
  brand: string | null;
  status: "new" | "imported" | "error";
  rows: number;
  error: string | null;
  deletable: boolean;
}

export interface ExternalTotals {
  files: number;
  imported: number;
  errors: number;
  rows: number;
}

export interface ExternalStatusResponse {
  external_data_path: string;
  totals: ExternalTotals;
  files: ExternalFileStatus[];
}

export interface ExternalImportItem {
  filename: string;
  source_type: string | null;
  status: string;
  rows: number;
  error: string | null;
}

export interface ExternalImportResultResponse {
  message: string;
  imported: number;
  skipped: number;
  errors: number;
  files: ExternalImportItem[];
}

export interface ExternalDeleteItem {
  filename: string;
  status: "deleted" | "baked" | "not_found";
  message: string | null;
}

export interface ExternalDeleteResultResponse {
  message: string;
  deleted: number;
  baked: number;
  not_found: number;
  files: ExternalDeleteItem[];
}

// --- Google Search Console API connector (measured data only) ---

export interface GscProperty {
  site_url: string;
  domain: string;
  enabled: boolean;
  is_canonical: boolean;
  last_finalized_day: string | null;
  last_provisional_day: string | null;
  last_success_at: string | null;
  last_error: string | null;
}

export interface GscPropertiesResponse {
  enabled: boolean;
  properties: GscProperty[];
}

export interface GscMetric {
  clicks: number;
  impressions: number;
  ctr: number;
  position: number;
  data_state: string;
  is_provisional: boolean;
  search_type: string;
  first_incomplete_date: string | null;
  is_estimate: boolean;
  signal_family: string;
}

export interface GscSummaryResponse {
  site_url: string;
  day: string;
  configured: boolean;
  finalized: GscMetric | null;
  provisional: GscMetric | null;
  note: string;
}

export interface GscSyncQueued {
  queued: boolean;
  task_id: string;
}

// --- GSC reporting view (measured, bounded ranges) ---

export interface GscReportPropertiesResponse {
  enabled: boolean;
  properties: Array<{ site_url: string; domain: string }>;
}

export type GscReportRange = "30d" | "3mo" | "6mo";

/** Values are `number | null`: an absent metric is never rendered as zero. */
export interface GscReportMetric {
  key?: string;
  clicks: number | null;
  impressions: number | null;
  ctr: number | null;
  position: number | null;
}

export interface GscReportPanel {
  rows: GscReportMetric[];
  search_type: string;
  truncated: boolean;
  captured_at: string | null;
}

export interface GscReportResponse {
  site_url: string;
  range: GscReportRange;
  range_label: string;
  start_date: string;
  end_date: string;
  data_state: string;
  search_types: { panels: string; queries: string };
  totals: GscReportMetric | null;
  panels: Record<"days" | "pages" | "devices" | "queries", GscReportPanel>;
  is_estimate: boolean;
  signal_family: string;
  captured_at: string | null;
  cache_hit: boolean;
  note: string;
}

// --- Google Analytics 4 Data API connector (daily facts; realtime isolated) ---

export interface Ga4Connection {
  property_id: string;
  domain: string;
  enabled: boolean;
  is_canonical: boolean;
  time_zone: string | null;
  currency: string | null;
  last_success_at: string | null;
  last_error: string | null;
}

export interface Ga4ConnectionsResponse {
  enabled: boolean;
  connections: Ga4Connection[];
}

export interface Ga4Metric {
  sessions: number;
  total_users: number;
  screen_page_views: number;
  event_count: number;
  key_events: number;
  data_state: string;
  is_provisional: boolean;
  sampled: boolean;
  thresholded: boolean;
  has_other_row: boolean;
  currency: string | null;
  time_zone: string | null;
  is_estimate: boolean;
  signal_family: string;
}

export interface Ga4SummaryResponse {
  property_id: string;
  day: string;
  finalized: Ga4Metric | null;
  provisional: Ga4Metric | null;
  note: string;
}

export interface Ga4SyncQueued {
  queued: boolean;
  task_id: string;
  note?: string;
}

// --- Commercial sources (code-only until written approval is recorded) ---

export interface AhrefsStatus {
  enabled: boolean;
  approved: boolean;
  monthly_unit_cap: number;
  payg_enabled: boolean;
  attribution: string;
  note: string;
}

export interface VendorTaskQueued {
  queued: boolean;
  task_id: string;
}

export interface AtpStatus {
  enabled: boolean;
  approved: boolean;
  workspace_id: string;
  note: string;
}

export interface VendorStatus {
  enabled: boolean;
  approved: boolean;
  note: string;
}

export interface UbersuggestStatus {
  enabled: boolean;
  approved: boolean;
  mcp_configured: boolean;
  daily_searches: number;
  monthly_credits: number;
  tool_count: number;
  note: string;
}

export interface VisbyStatus {
  enabled: boolean;
  approved: boolean;
  mcp_configured: boolean;
  visibility_engines: string[];
  tool_count: number;
  note: string;
}
