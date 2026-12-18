export type ZeusStepStatus = "done" | "active" | "pending" | "failed" | "unavailable";

export interface ZeusJobSummary {
  id: string;
  title: string;
  brand: string | null;
  content_type: string | null;
  status: string;
  source_plan_id: string | null;
  created_at: string | null;
}

export interface ZeusStage {
  id: string;
  sequence: number;
  agent_type: string;
  status: string;
  task_status: string | null;
  feedback: string | null;
  error_message: string | null;
  output_data: Record<string, unknown> | null;
}

export interface ZeusPlan {
  run_id: string | null;
  execution_plan_id: string;
  keyword: string;
  brand: string | null;
  page_type: string | null;
  page_subtype: string | null;
  plan_status: string;
  human_approval_status: string;
  page_map_status: string | null;
  page_map_confirmed: boolean;
  canonical_url: string | null;
  skeleton: {
    h1: string | null;
    win_vector: string | null;
    content_angle: string | null;
    intent_verdict: string | null;
    h2_sections: string[];
  };
  full_plan: {
    generated: boolean;
    h1: string | null;
    h2_sections: string[];
    primary_cta: Record<string, unknown> | null;
    trust_level: string | null;
    generated_at: string | null;
    validation_errors: unknown[];
  };
}

export interface ZeusAnalysis {
  run: {
    id: string;
    status: string;
    summary: string | null;
    keyword_count: number;
    started_at: string | null;
    completed_at: string | null;
  } | null;
  analyst_signal: Record<string, unknown> | null;
  intel_pack: Record<string, unknown> | null;
  router_decision: Record<string, unknown> | null;
  strategic_directive: Record<string, unknown> | null;
}

export interface ZeusStep {
  key: string;
  god: string;
  label: string;
  subtitle: string;
  status: ZeusStepStatus;
  agent: "analyst" | "router" | "writer" | "auditor";
}

export interface ZeusRecommendation {
  keyword: string;
  domain: string;
  brand: string | null;
  rank_score: number;
  revenue_signal: string;
  revenue_signal_reason: string;
  data_confidence: string;
  requires_human_review: boolean;
  recommendation_tier: "conversion_signal" | "measured_demand" | "estimated_demand";
  recommendation_reason: string;
  keyword_type: string | null;
  cluster_role: string | null;
  pillar_alignment: string | null;
  flags: string | null;
  gsc_impressions: number | null;
  gsc_clicks: number | null;
  gsc_position: number | null;
  dataforseo_volume: number | null;
  dataforseo_difficulty: number | null;
  dataforseo_cpc: number | null;
  analyst_recommendation: string | null;
  analyst_insight: string | null;
  plan: {
    execution_plan_id: string;
    run_id: string | null;
    plan_status: string;
    human_approval_status: string;
    page_map_status: string | null;
    page_map_confirmed: boolean;
    has_full_plan: boolean;
    brand: string | null;
    page_type: string | null;
  } | null;
}

export interface ZeusRecommendationsResponse {
  run: {
    id: string;
    status: string;
    keyword_count: number;
    completed_at: string | null;
    summary: string | null;
  } | null;
  recommendations: ZeusRecommendation[];
}

export interface ZeusKeywordBundleMember {
  keyword: string;
  role: "main" | "cluster";
  evidence_score: number;
  evidence: string[];
  rank_score: number | null;
  search_volume: number | null;
}

export interface ZeusKeywordBundle {
  id: string;
  domain: string;
  brand: string;
  main_keyword: string;
  intent_family: string;
  page_type: string;
  page_subtype: string;
  bundle_score: number;
  confidence: string;
  page_map_status: string;
  requires_human_review: boolean;
  method: string;
  evidence: Record<string, unknown>;
  members: ZeusKeywordBundleMember[];
}

export interface ZeusKeywordBundlesResponse {
  run: {
    id: string;
    status: string;
    keyword_count: number;
    completed_at: string | null;
  } | null;
  bundles: ZeusKeywordBundle[];
}

export interface ZeusAnalysisStage {
  key: string;
  label: string;
  status: "done" | "active" | "pending" | "failed" | "unavailable";
  detail: string;
}

export interface ZeusAnalysisProgress {
  run: {
    id: string;
    status: string;
    started_at: string | null;
    completed_at: string | null;
    started_by: string;
    keyword_count: number;
    signal_count: number;
    error_message: string | null;
    summary: string | null;
    elapsed_seconds: number | null;
  } | null;
  stages: ZeusAnalysisStage[];
  stages_done: number;
  stages_total: number;
}

export interface ZeusMission {
  job: {
    id: string;
    title: string;
    brand: string | null;
    content_type: string | null;
    status: string;
    request: string;
    notes: string | null;
    revision_count: number;
    max_revisions: number;
    source_plan_id: string | null;
    created_at: string | null;
    updated_at: string | null;
  };
  stages: ZeusStage[];
  plan: ZeusPlan | null;
  analysis: ZeusAnalysis | null;
  draft: {
    markdown: string | null;
    title: string | null;
    meta_title: string | null;
    provenance: Record<string, unknown>[];
  };
  audit: {
    verdict: string | null;
    summary: string | null;
    findings: Record<string, unknown>[];
    gate_ledger: Record<string, unknown>[];
    counts: Record<string, unknown> | null;
  };
  steps: ZeusStep[];
}
