export interface AnalysisRun {
  id: string;
  status: "queued" | "running" | "completed" | "failed";
  started_at: string | null;
  completed_at: string | null;
  started_by: string;
  summary: string | null;
  keyword_count: number;
  high_revenue_count: number;
  near_page1_count: number;
  requires_review_count: number;
}

export interface AnalysisRunDetail extends AnalysisRun {
  error_message: string | null;
  source_coverage: Record<string, SourceCoverage>;
  context_snapshot_id: string | null;
  analyst_summary: string | null;
  analyst_top_actions: string[] | null;
}

export interface SourceCoverage {
  status: "ok" | "empty" | "disabled" | "blocked" | "error";
  period: string | null;
  count: number;
  note: string;
  error: string | null;
  totals?: Record<string, number> | null;
}

export interface AnalysisKeyword {
  id: string;
  keyword: string;
  domain: string;
  brand: string;
  revenue_signal: "high" | "medium" | "low" | "conflicting";
  data_confidence: "high" | "medium" | "low";
  requires_human_review: boolean;
  flags: string[];
  rank_score: number;
  gsc_impressions: number | null;
  gsc_clicks: number | null;
  gsc_ctr: number | null;
  gsc_position: number | null;
  ga4_conversions: number | null;
  serp_our_position: number | null;
  ahrefs_volume: number | null;
}

export interface AnalysisStats {
  revenue_distribution: Record<string, number>;
  confidence_distribution: Record<string, number>;
  flag_counts: Record<string, number>;
  domain_breakdown: Array<{
    domain: string;
    brand: string;
    count: number;
    high_revenue: number;
    near_page1: number;
  }>;
  top_opportunities: Array<{
    id: string;
    keyword: string;
    domain: string;
    brand: string;
    rank_score: number;
    revenue_signal: string;
    data_confidence: string;
    flags: string[];
  }>;
  avg_position: number | null;
  total_impressions: number;
  total_clicks: number;
  sources_present: string[];
  sources_with_data: string[];
  source_statuses: Record<string, string>;
  domain_measurements: Array<{
    domain: string;
    period: string | null;
    sessions: number;
    key_events: number;
    days: number;
  }>;
}

export interface RunComparisonData {
  run_a: { id: string; started_at: string | null; status: string; keyword_count: number; high_revenue_count: number; near_page1_count: number; requires_review_count: number };
  run_b: { id: string; started_at: string | null; status: string; keyword_count: number; high_revenue_count: number; near_page1_count: number; requires_review_count: number };
  delta: { keyword_count: number; high_revenue_count: number; near_page1_count: number; requires_review_count: number };
  keywords_added: Array<{ keyword: string; domain: string; brand: string; revenue_signal: string; rank_score: number }>;
  keywords_removed: Array<{ keyword: string; domain: string; brand: string; revenue_signal: string; rank_score: number }>;
  signal_changes: Array<{ keyword: string; domain: string; old_signal: string; new_signal: string; old_score: number; new_score: number }>;
}

export interface AnalystReport {
  run_id: string;
  status: "complete" | "partial";
  analyst_keywords: number;
  total_keywords: number;
  text: string;
}

export interface IntelPack {
  intel_pack_id: string;
  keyword: string;
  keyword_type: "brand" | "category" | "feature" | "cost" | "mechanism";
  win_vector: string;
  pillar_alignment: string;
  cluster_role: "pillar_support" | "comparison" | "core" | "problem";
  revenue_signal: "high" | "medium" | "low";
  revenue_justification: string;
  search_volume: string;
  volume_trend: "up" | "down" | "stable";
  competitive_gap: string;
  top_competitor: string;
  data_confidence: "high" | "medium" | "low";
  brand_deployment_recommendation: {
    mode: "multi-brand" | "single-brand";
    reason: string;
  };
  requires_human_review: boolean;
  created_date: string;
}

export interface IntelPackBatch {
  batch_id: string;
  batch_priority: "revenue" | "strategic" | "growth";
  schema_version: "1.0";
  created_date: string;
  intel_packs: IntelPack[];
}

export interface IntelPackResponse {
  run_id: string;
  status: "generated" | "partial" | "rejected" | "approved" | "unavailable";
  batch: IntelPackBatch | null;
  validation_errors: Array<{ loc?: Array<string | number>; msg?: string; message?: string }>;
  doctrine_provenance: Array<{ doc_number?: string; title?: string; version?: string }>;
  source_snapshot: Record<string, unknown>;
}

export interface RouterDecision {
  intel_pack_id: string;
  keyword: string;
  intent: string;
  buyer_state: string;
  evaluation_state: string;
  brand: string;
  page_type: string;
  deployment_mode: "multi-brand" | "single-brand";
  deployment_reason: string;
  routing_signal_group: string;
  canonical_url: string;
  cannibalization_status: "clear" | "review_required" | "conflict";
  next_agent: string;
  confidence: number;
  reasoning: string;
  requires_human_review: boolean;
}

export interface RouterDecisionResponse {
  run_id: string;
  status: "generated" | "partial" | "rejected" | "unavailable";
  batch: {
    router_schema_version: "1.0";
    decisions: RouterDecision[];
  } | null;
  validation_errors: Array<{ loc?: Array<string | number>; msg?: string; message?: string }>;
  doctrine_provenance: Array<{ doc_number?: string; title?: string; version?: string }>;
}

export interface StrategicDirective {
  router_decision_id: string;
  strategic_directive_id: string;
  keyword: string;
  directive_type: "create_new_page" | "improve_existing_page" | "consolidate_pages" | "review_required";
  priority: number;
  business_objective: string;
  content_angle: string;
  target_audience: string;
  recommended_asset: string;
  evidence_requirements: string[];
  prohibited_claims: string[];
  handoff_agent: "architect" | "writer" | "human-review";
  confidence: number;
  requires_human_review: boolean;
}

export interface StrategicDirectiveResponse {
  run_id: string;
  status: "generated" | "partial" | "rejected" | "unavailable";
  batch: {
    strategist_schema_version: "1.0";
    directives: StrategicDirective[];
  } | null;
  validation_errors: Array<{ loc?: Array<string | number>; msg?: string; message?: string }>;
  doctrine_provenance: Array<{ doc_number?: string; title?: string; version?: string }>;
  source_snapshot: Record<string, unknown>;
}

export interface H2Skeleton {
  h2: string;
  h3_subsections: string[];
  narrative_role: string;
  keyword_target: string | null;
  strategic_why: string;
}

export interface ExecutionPlanSkeleton {
  intent_verdict: string;
  page_type: "pillar" | "cluster" | "local";
  page_subtype: string;
  archetype_primary: string;
  archetype_secondary: string | null;
  h1: string;
  meta_title: string;
  win_vector: string;
  content_angle: string;
  key_takeaways: string[];
  above_fold_faqs: string[];
  h2_sections: H2Skeleton[];
  primary_keyword: string;
  secondary_keywords: string[];
  existing_content_check: string;
  canonical_url?: string | null;
  page_map_status?: PageMapMatchStatus | null;
  page_map_match?: PageMapMatch | null;
  open_questions: string[];
}

export type PageMapMatchStatus =
  | "matched"
  | "new_page"
  | "cannibalization_risk"
  | "review_required";

export interface PageMapCandidate {
  entry_id: string;
  url: string;
  url_path: string;
  status: string;
  score: number;
  anchor_keyword: string | null;
  clicks: number | null;
  impressions: number | null;
}

export interface PageMapMatch {
  keyword: string;
  domain: string | null;
  status: PageMapMatchStatus;
  canonical_url: string | null;
  canonical_url_valid: boolean;
  canonical_url_issues: string[];
  matched_entry_id: string | null;
  matched_url: string | null;
  matched_title: string | null;
  matched_entry_status: string | null;
  page_type: string | null;
  parent_pillar: string | null;
  existing_content_check: string;
  already_owned: Array<Record<string, string>>;
  must_not_contradict: string[];
  link_instead_of_explain: Array<Record<string, string>>;
  candidates: PageMapCandidate[];
  page_map_available: boolean;
  page_map_entry_count: number;
  confidence: number;
  requires_human_review: boolean;
  provenance: string;
  evidence: Record<string, unknown>;
}

export interface PageMapMatchResponse {
  run_id: string;
  domain_summary: Record<string, number>;
  matches: PageMapMatch[];
  status_counts: Record<string, number>;
}

export interface ExecutionPlanItem {
  strategic_directive_id: string;
  execution_plan_id: string;
  keyword: string;
  plan_status: "skeleton" | "skeleton_approved" | "generated" | "partial" | "rejected" | "pending_sot" | "approved";
  page_type: "pillar" | "cluster" | "local";
  page_subtype: string;
  brand: string;
  brand_deployment_mode: "multi-brand" | "single-brand";
  skeleton: ExecutionPlanSkeleton | null;
  full_plan_payload: Record<string, unknown> | null;
  canonical_url?: string | null;
  page_map_status?: PageMapMatchStatus | null;
  page_map_match?: PageMapMatch | null;
  page_map_confirmed?: boolean;
  requires_human_review: boolean;
  human_approval_status: "pending" | "approved" | "rejected" | "not_required";
  confidence: number;
  rejection_reasons: string[];
}

export interface ExecutionPlanResponse {
  run_id: string;
  status: "generated" | "partial" | "rejected" | "unavailable";
  batch: {
    execution_plan_schema_version: "1.0";
    plans: ExecutionPlanItem[];
  } | null;
  validation_errors: Array<{ loc?: Array<string | number>; msg?: string; message?: string }>;
  doctrine_provenance: Array<{ doc_number?: string; title?: string; version?: string }>;
  source_snapshot: Record<string, unknown>;
}

export interface KeywordList {
  keywords: AnalysisKeyword[];
  total: number;
  limit: number;
  offset: number;
}

export interface AnalysisContext {
  id: string | null;
  version: number;
  updated_at?: string;
  updated_by?: string;
  build_phase: number;
  active_roster: Array<{ keyword: string; brand?: string; status?: string }>;
  priority_keywords: Array<{ keyword: string; reason?: string; priority?: number }>;
  priority_notes: string | null;
}

export interface KeywordDetail {
  id: string;
  keyword: string;
  domain: string;
  brand: string;
  gsc: {
    clicks: number | null;
    impressions: number | null;
    ctr: number | null;
    position: number | null;
    pages: string[] | null;
    provenance: string | null;
  } | null;
  ga4: {
    sessions: number | null;
    conversions: number | null;
    conversion_rate: number | null;
    landing_pages: unknown;
    provenance: string | null;
  } | null;
  serp: {
    page_type: string | null;
    ai_overview: boolean | null;
    our_position: number | null;
    top_competitor: string | null;
    content_gaps: string[] | null;
    question_count: number | null;
    provenance: string | null;
  } | null;
  ahrefs: {
    volume: number | null;
    difficulty: number | null;
    traffic_potential: number | null;
    trend: string | null;
    provenance: string | null;
  } | null;
  ubersuggest: {
    volume: number | null;
    difficulty: number | null;
    trend: string | null;
    provenance: string | null;
  } | null;
  visby: {
    ai_visibility: number | null;
    citation_count: number | null;
    provenance: string | null;
  } | null;
  leads: { count: number | null; provenance: string | null } | null;
  calls: { count: number | null; provenance: string | null } | null;
  revenue_signal: string;
  revenue_signal_reason: string;
  data_confidence: string;
  requires_human_review: boolean;
  flags: string[];
  rank_score: number;
  already_on_roster: boolean;
  analyst_recommendation: string | null;
  analyst_insight: string | null;
}
