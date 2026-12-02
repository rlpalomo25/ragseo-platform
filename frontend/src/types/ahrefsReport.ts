export interface AhrefsReportStatus {
  enabled: boolean;
  configured: boolean;
  approved: boolean;
  country: string;
  domains: string[];
  include_drive_keywords: boolean;
  max_keywords: number;
  attribution: string;
  estimate_note: string;
}

export interface AhrefsMetrics {
  volume: number | null;
  difficulty: number | null;
  traffic_potential: number | null;
  global_volume: number | null;
  cpc: number | null;
  traffic: number | null;
  best_position: number | null;
}

export interface AhrefsSerpResult {
  position: number | null;
  url: string | null;
  title: string | null;
  domain: string | null;
  type: string[];
  page_type: string | null;
  domain_rating: number | null;
  url_rating: number | null;
  backlinks: number | null;
  refdomains: number | null;
  traffic: number | null;
  top_keyword: string | null;
  top_keyword_volume: number | null;
  value: number | null;
  update_date: string | null;
  is_target: boolean;
}

export interface AhrefsTargetPosition {
  domain: string;
  position: number | null;
  url: string | null;
  in_top_positions: boolean;
}

export interface AhrefsFeatureCount {
  feature: string;
  count: number;
}

export interface AhrefsPageType {
  primary_type: string;
  confidence: string;
  evidence: string[];
}

export interface AhrefsRun {
  run_id: string;
  keyword: string;
  sources: string[];
  metrics: AhrefsMetrics;
  serp: {
    results: AhrefsSerpResult[];
    features: AhrefsFeatureCount[];
    ai_overview: { present: boolean; urls: string[] };
    page_type: AhrefsPageType;
    target_positions: AhrefsTargetPosition[];
    updated_at: string | null;
  };
  error: string | null;
}

export interface AhrefsSummary {
  keywords: number;
  serp_results: number;
  ai_overviews: number;
  tracked_domains: number;
  avg_difficulty: number | null;
  total_volume: number | null;
  domain_keywords: number;
  drive_keywords: number;
  errors: number;
  units_spent: number;
  latest_serp_date: string | null;
}

export interface AhrefsReportError {
  source: string;
  error: string;
}

export interface AhrefsReportResponse {
  generated_at: string;
  country: string;
  domains: string[];
  attribution: string;
  estimate_note: string;
  summary: AhrefsSummary;
  errors: AhrefsReportError[];
  runs: AhrefsRun[];
  refreshed?: boolean;
}
