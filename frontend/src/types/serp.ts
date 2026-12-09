export interface SerpStatus {
  enabled: boolean;
  configured: boolean;
  folder_id: string | null;
  folder_url: string | null;
}

export interface SerpFolder {
  id: string;
  name: string;
  url: string;
}

export interface SerpPageType {
  primary_type: string;
  confidence: string;
  evidence: string[];
}

export interface SerpTopUrl {
  rank: number | null;
  url: string | null;
  domain: string | null;
  title: string | null;
  page_type: string | null;
  content_format: string | null;
  authority_signatures: string | null;
  key_points: string[];
  snippet: string | null;
}

export interface SerpCitation {
  title: string;
  url: string;
}

export interface SerpAiOverview {
  present: boolean;
  summary: string;
  cited_sources: string[];
  citations: SerpCitation[];
}

export interface SerpCompetitorCoverage {
  point: string;
  made_by: string[];
  frequency: number | null;
}

export interface SerpDominantFormat {
  format: string;
  count: number | null;
  example_urls: string[];
}

export interface SerpRelatedQuestion {
  question: string;
  type: string | null;
  snippet: string | null;
  title: string | null;
  link: string | null;
}

export interface SerpTrackedPosition {
  domain: string;
  found: boolean | null;
  position: number | null;
  page_found: string | null;
}

export type SerpParseStatus = "parsed" | "unparsed" | "empty" | "not_provided";
export type SerpDataSource = "analysis" | "search_exports" | "files_only";

export interface SerpRunSummary {
  run_id: string;
  keyword: string;
  analysis_date: string | null;
  folder: string;
  parse_status: SerpParseStatus;
  parse_error: string | null;
  page_type: SerpPageType;
  ai_overview_present: boolean;
  /** Where/when this SERP was sampled; unknown fields are null. */
  sample?: {
    provider: string;
    location: string | null;
    language: string | null;
    device: string | null;
    observed_at: string | null;
  } | null;
  top_url_count: number;
  content_gap_count: number;
  question_count: number;
  requires_human_review: boolean | null;
  file_count: number;
  data_source: SerpDataSource;
  serp_intel_id: string | null;
}

export interface SerpRunDetail extends SerpRunSummary {
  ranking_patterns: Record<string, string>;
  dominant_formats: SerpDominantFormat[];
  top_urls: SerpTopUrl[];
  content_gaps: string[];
  ai_overview: SerpAiOverview;
  competitor_coverage: SerpCompetitorCoverage[];
  serp_features_targeted: string[];
  notes: string;
  related_questions: SerpRelatedQuestion[];
  tracked_positions: SerpTrackedPosition[];
  source_files: string[];
}

export interface SerpSummary {
  runs: number;
  keywords: number;
  analyses: number;
  files: number;
  needs_review: number;
  ai_overviews: number;
  unparsed: number;
  empty: number;
  missing_analysis: number;
  latest_date: string | null;
  earliest_date: string | null;
}

export interface SerpPageTypeCount {
  type: string;
  count: number;
}

export interface SerpReportResponse {
  folder: SerpFolder;
  generated_at: string;
  summary: SerpSummary;
  dates: string[];
  page_types: SerpPageTypeCount[];
  runs: SerpRunSummary[];
  refreshed?: boolean;
}

export interface SerpFile {
  id: string;
  name: string;
  path: string;
  folder?: string;
  mime_type: string;
  size: number | null;
  modified_time: string | null;
}

export interface SerpFilesResponse {
  folder: SerpFolder;
  files: SerpFile[];
}

export interface SerpCollectResponse {
  delivered: boolean;
  keywords: string[];
}
