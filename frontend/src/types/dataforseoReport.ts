export interface DataForSeoReportStatus {
  enabled: boolean;
  configured: boolean;
  ready: boolean;
  reason: string | null;
  domains: string[];
  keywords: string[];
  location_code: number;
  language_code: string;
  ranked_limit: number;
  max_cost_per_refresh: number;
  latest_collected_at: string | null;
  attribution: string;
  estimate_note: string;
}

export interface DataForSeoPosition {
  domain: string;
  position: number | null;
  rank_absolute: number | null;
  url: string | null;
  type: string | null;
  estimated_traffic: number | null;
}

export interface DataForSeoKeyword {
  key: string;
  keyword: string;
  volume: number | null;
  cpc: number | null;
  competition: number | null;
  competition_level: string | null;
  difficulty: number | null;
  intent: string | null;
  monthly_searches: { month: string; volume: number | null }[];
  trend_pct: { monthly: number | null; quarterly: number | null; yearly: number | null };
  trend: "rising" | "stable" | "declining" | null;
  data_updated_at: string | null;
  positions: DataForSeoPosition[];
  sources: string[];
  best_position: number | null;
}

export interface DataForSeoDomainSummary {
  domain: string;
  error: string | null;
  total_ranked?: number | null;
  fetched?: number;
  estimated_traffic?: number | null;
  pos_1?: number | null;
  pos_2_3?: number | null;
  pos_4_10?: number | null;
  pos_11_20?: number | null;
  cost_usd?: number;
}

export interface DataForSeoReport {
  snapshot_id: string;
  collected_at: string;
  cost_usd: number;
  status: "ok" | "partial";
  provider: string;
  attribution: string;
  estimate_note: string;
  volume_note: string;
  location_code: number;
  language_code: string;
  domains: string[];
  period_start: string | null;
  period_end: string | null;
  window_type: "range" | "snapshot";
  history_start: string | null;
  history_end: string | null;
  data_updated_at: string | null;
  summary: {
    keywords: number;
    total_volume: number | null;
    avg_difficulty: number | null;
    avg_cpc: number | null;
    ranked_for_tracked_domains: number;
    top_3: number;
    errors: number;
    api_calls: number;
    cost_usd: number;
  };
  domain_summaries: DataForSeoDomainSummary[];
  errors: { source: string; error: string }[];
  keywords: DataForSeoKeyword[];
}

export interface DataForSeoHistoryPoint {
  collected_at: string;
  volume: number | null;
  cpc: number | null;
  competition: number | null;
  difficulty: number | null;
  best_position: number | null;
}
