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

export interface GscIndexRow {
  url: string;
  verdict: string | null;
  coverage_state: string | null;
  indexing_state: string | null;
  robots_txt_state: string | null;
  page_fetch_state: string | null;
  last_crawl_time: string | null;
  crawled_as: string | null;
  google_canonical: string | null;
  user_canonical: string | null;
  canonical_match: boolean | null;
  sitemaps: string[];
  referring_urls: number | null;
  rich_results: Array<string | null>;
  mobile_verdict: string | null;
  inspection_result_link: string | null;
  captured_at: string | null;
}

export interface GscTopPagesResponse {
  site_url: string;
  range: GscReportRange;
  start_date: string;
  end_date: string;
  rows: GscIndexRow[];
  summary: {
    inspected: number;
    cache_hits: number;
    by_coverage_state: Record<string, number>;
    by_verdict: Record<string, number>;
  };
  is_estimate: boolean;
  signal_family: string;
  note: string;
}

export interface GscSitemapEntry {
  path: string | null;
  type: string | null;
  is_sitemaps_index: boolean | null;
  is_pending: boolean | null;
  last_submitted: string | null;
  last_downloaded: string | null;
  warnings: number | null;
  errors: number | null;
  contents: Array<{ type: string | null; submitted: number | null; indexed: number | null }>;
}

export interface GscSitemapsResponse {
  site_url: string;
  sitemaps: GscSitemapEntry[];
  summary: {
    sitemap_count: number;
    submitted: number | null;
    indexed: number | null;
    cache_hit: boolean;
    captured_at: string | null;
  };
  is_estimate: boolean;
  signal_family: string;
  note: string;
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

// --- GA4 reporting view (measured, bounded ranges) ---

export type Ga4ReportRange = "30d" | "3mo" | "6mo";

/** Values are `number | null`: an absent metric is never rendered as zero. */
export interface Ga4ReportMetric {
  key?: string;
  sessions: number | null;
  total_users: number | null;
  new_users: number | null;
  engaged_sessions: number | null;
  engagement_rate: number | null;
  screen_page_views: number | null;
  screen_page_views_per_session: number | null;
  average_session_duration: number | null;
  key_events: number | null;
}

export interface Ga4ReportPanel {
  rows: Ga4ReportMetric[];
  dimensions: string[];
  metrics: string[];
  sampled: boolean;
  thresholded: boolean;
  has_other_row: boolean;
  captured_at: string | null;
}

export interface Ga4ReportPropertiesResponse {
  enabled: boolean;
  properties: Array<{ property_id: string; domain: string; time_zone: string | null }>;
}

export interface Ga4ReportResponse {
  property_id: string;
  domain: string;
  time_zone: string;
  range: Ga4ReportRange;
  range_label: string;
  start_date: string;
  end_date: string;
  data_state: string;
  is_provisional: boolean;
  totals: Ga4ReportMetric | null;
  panels: Record<
    "totals" | "days" | "channels" | "landing_pages" | "devices" | "countries",
    Ga4ReportPanel
  >;
  is_estimate: boolean;
  signal_family: string;
  captured_at: string | null;
  cache_hit: boolean;
  note: string;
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

export interface AlsoAskedStatus {
  enabled: boolean;
  approved: boolean;
  configured: boolean;
  sandbox: boolean;
  language: string;
  region: string;
  depth: number;
  note: string;
}

export interface AlsoAskedAccount {
  ok: boolean;
  skipped?: string;
  status?: string;
  message?: string;
  account?: Record<string, unknown>;
}

export interface AlsoAskedQuestion {
  id: string;
  term: string;
  question: string;
  position: number[];
  level: number;
  answer_excerpt: string | null;
  answer_href: string | null;
  answer_page_title: string | null;
  ai_overview: boolean;
  ai_overview_hrefs: string[];
  ai_overview_page_titles: string[];
}

export interface AlsoAskedSearchSummary {
  id: string;
  search_id: string;
  terms: string[];
  status: string;
  language: string;
  region: string;
  depth: number;
  cached: boolean | null;
  cached_at?: string | null;
  credits_remaining: number | null;
  question_count: number;
  ai_overview_count: number;
  requested_at: string | null;
  completed_at: string | null;
}

export interface AlsoAskedSearchDetail extends AlsoAskedSearchSummary {
  questions: AlsoAskedQuestion[];
}

export interface AlsoAskedSearchList {
  searches: AlsoAskedSearchSummary[];
  total: number;
  limit: number;
  offset: number;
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
