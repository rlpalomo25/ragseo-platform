import type { ReportingPeriod } from "@/lib/reportingPeriod";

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

export interface SourceCoverage extends ReportingPeriod {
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
  /** Impressions-weighted across this run's tracked keywords, not the GSC property average. */
  avg_position: number | null;
  avg_position_method?: string;
  avg_position_keyword_count?: number;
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
  source_periods?: {
    sources: Record<string, Array<ReportingPeriod & { domain: string; status: string }>>;
    /** true = all dated sources share one window; false = they differ; null = too few dated. */
    aligned: boolean | null;
    undated: string[];
  };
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

export interface FullPlanBrand {
  name: string;
  role: "authority" | "premium" | "conversion";
}

export interface FullPlanMediaRequirement {
  type: string;
  count: number;
  purpose: string;
  alt_text_direction: string;
}

export interface FullPlanSection {
  h2: string;
  h3_subsections: string[];
  purpose: string;
  word_count_range: string;
  content_direction: string;
  narrative_role: string;
  structural_layer: string;
  emotional_stage: string;
  strategic_why: string;
  voice_direction: string;
  section_priority: string;
  pays_off: string;
  opens: string;
  required_media: FullPlanMediaRequirement[];
  competitor_handling: {
    address_competitors: boolean;
    approach: string | null;
    note: string | null;
  } | null;
  schema_applicable: string[];
  field_story_required: {
    homeowner_observation: string;
    field_reality: string;
    mechanism_translation: string;
  } | null;
}

export interface FullExecutionPlan {
  plan_id: string;
  directive_id: string;
  keyword: string;
  brand_deployment: {
    mode: "multi-brand" | "single-brand";
    brands: FullPlanBrand[];
  };
  page_type: "pillar" | "cluster" | "local";
  page_subtype: string;
  page_classification: string;
  win_vector: string;
  content_angle: string;
  intent_verdict: string;
  archetype_primary: string;
  archetype_secondary: string | null;
  decision_axis: string;
  intake_override_used: boolean;
  buyer_state: {
    primary: string;
    secondary: string | null;
    bias_guardrail: string;
  };
  language_translation: {
    internal_terms_to_avoid: string[];
    preferred_homeowner_translations: Record<string, string>;
  };
  narrative_attack: {
    reader_starting_belief: string;
    reader_hidden_fear: string;
    category_misunderstanding: string;
    standard_to_install: string;
    what_not_to_overemphasize: string;
    final_belief: string;
  };
  structure: {
    h1: string;
    tldr: {
      purpose: string;
      voice_direction: string;
      bullets: string[];
      above_fold_faqs: Array<{ question: string; answer_direction: string }>;
      required_elements: string[];
      writing_direction: string;
    };
    h2_sections: FullPlanSection[];
  };
  narrative_rationale: {
    core_argument: string;
    section_progression: Array<{
      section_h2: string;
      role: string;
      what_it_must_establish: string;
    }>;
  };
  novelty_lead: { insight: string; placement_h2: string } | null;
  sequence_deviation: string | null;
  keyword_bundle_mapping: Array<{
    theme: string;
    disposition: "covered_on_this_page" | "routed_elsewhere" | "flagged_gap";
    note: string;
    strategist_added: boolean;
  }>;
  competitor_coverage_map: Array<{
    point: string;
    disposition: "cover_better" | "refute" | "omit";
    owning_section: string | null;
    signal: string | null;
    point_type: string | null;
  }>;
  existing_content_check: {
    already_owned: string[];
    must_not_contradict: string[];
    link_instead_of_explain: string[];
    summary: string;
  };
  canonical_url: string | null;
  media_plan: {
    image_budget: {
      value: number;
      target_body_words: number;
      competitor_avg_images: number;
      page_type_floor: number;
    };
    image_style_note: string;
    images_required: Array<{
      id: string;
      placement_section: string;
      type: string;
      count: number;
      purpose: string;
      alt_text_direction: string;
    }>;
  };
  citation_intent_map: {
    blocks: Array<{
      id: string;
      type: string;
      location: string;
      plain_language_statement: string;
      extractable: boolean;
    }>;
    minimum_required: number;
  };
  citation_resource_assignments: Array<{
    assignment_id: string;
    section: string;
    citation_block_id: string;
    doc_113_ref: string | null;
    usage_note: string;
  }>;
  prebuilt_citation_blocks: Array<{
    id: string;
    type: string;
    placement_section: string;
    canon_truth_ref: string | null;
    answer_format_pattern: string;
    exact_statement: string;
    doc_113_refs: string[];
    brand_applies_to: string;
  }>;
  schema_plan: {
    required_schemas: Array<{
      type: string;
      placement: string;
      key_properties: string[];
      purpose: string;
    }>;
    notes: string | null;
  };
  trust_callout_plan: {
    points: Array<{
      id: string;
      placement: string;
      purpose: string;
      type: string;
      content_direction: string;
    }>;
    minimum_required: number;
  };
  cta_plan: {
    primary_cta: {
      placement: string;
      type: string;
      intent: string;
      language_direction: string;
    };
    secondary_ctas: Array<{
      placement: string;
      type: string;
      intent: string;
    }>;
  };
  aegis_guardians: Array<{
    name: string;
    problem: string;
    mechanism: string;
    outcome: string;
  }>;
  zero_click_element: {
    type: string;
    description: string;
    placement: string;
  } | null;
  multi_version_plan: {
    required: boolean;
    versions: Array<{
      brand: string;
      role: string;
      tone_adjustment: string;
      emphasis_shift: string;
    }>;
  } | null;
  execution_targets: {
    min_citation_blocks: number;
    min_trust_points: number;
    min_ctas: number;
    trust_level: string;
    word_count_min: number;
    word_count_max: number;
    page_type_compliance: string;
  };
  internal_linking_plan: {
    links: Array<{
      placement: string;
      target_url: string;
      anchor_text: string;
      purpose: string;
    }>;
    minimum_required: number;
  };
  entity_enforcement: {
    required_entities: Array<{
      name: string;
      type: string;
      placement: string;
      reason: string;
    }>;
  };
  citation_priority: {
    primary: string | null;
    secondary: string[];
  };
  prohibited_moves: string[];
  honesty_constraints: Array<{
    topic: string;
    internal_truth: string;
    public_handling: string;
  }>;
  proof_entity_ownership: {
    target_entity: string;
    preferred_stat_block: string;
  } | null;
  faq_section: Array<{
    question: string;
    source: string;
    answer_direction: string;
    strategist_added: boolean;
  }>;
  doctrine_gaps: string[];
  created_date: string;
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
  full_plan_payload: FullExecutionPlan | null;
  full_plan_validation_errors: Array<{
    type?: string;
    loc?: Array<string | number>;
    msg?: string;
    message?: string;
  }> | null;
  full_plan_doctrine_provenance: Array<{
    doc_number?: string;
    title?: string;
    version?: string;
  }> | null;
  full_plan_generated_at: string | null;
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
    period?: ReportingPeriod | null;
  } | null;
  ga4: {
    sessions: number | null;
    conversions: number | null;
    conversion_rate: number | null;
    landing_pages: unknown;
    provenance: string | null;
    period?: ReportingPeriod | null;
  } | null;
  serp: {
    page_type: string | null;
    ai_overview: boolean | null;
    our_position: number | null;
    top_competitor: string | null;
    content_gaps: string[] | null;
    question_count: number | null;
    provenance: string | null;
    period?: ReportingPeriod | null;
  } | null;
  ahrefs: {
    volume: number | null;
    difficulty: number | null;
    traffic_potential: number | null;
    trend: string | null;
    provenance: string | null;
    period?: ReportingPeriod | null;
  } | null;
  ubersuggest: {
    volume: number | null;
    difficulty: number | null;
    trend: string | null;
    provenance: string | null;
    period?: ReportingPeriod | null;
  } | null;
  dataforseo?: {
    volume: number | null;
    difficulty: number | null;
    cpc: number | null;
    trend: string | null;
    provenance: string | null;
    period?: ReportingPeriod | null;
  } | null;
  visby: {
    ai_visibility: number | null;
    citation_count: number | null;
    provenance: string | null;
    period?: ReportingPeriod | null;
  } | null;
  leads: { count: number | null; provenance: string | null; period?: ReportingPeriod | null } | null;
  calls: { count: number | null; provenance: string | null; period?: ReportingPeriod | null } | null;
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
