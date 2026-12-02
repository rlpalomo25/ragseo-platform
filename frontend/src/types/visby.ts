/** Typed read models for the admin-only Visby reporting modules. */

export type VisbyModuleKey =
  | "prompt-visibility"
  | "competitors"
  | "citations"
  | "tasks"
  | "content"
  | "gap-analysis"
  | "reviews";

/** Every value is optional at runtime: absent values stay absent, never zero. */
export interface VisbyProvenance {
  observed_at: string | null;
  source_kind: string | null;
  methodology_version: string | null;
  is_estimate: boolean | null;
  signal_family: string | null;
}

export interface VisbyStatusResponse {
  enabled: boolean;
  approved: boolean;
  mcp_configured: boolean;
  visibility_engines: string[];
  tool_count: number;
  modules: string[];
  note: string;
  /** Present when the OAuth token has a problem; no token material is ever returned. */
  token_state?: string | null;
}

export interface VisbyModuleResponse<T> {
  module: string;
  domain: string;
  rows: T[];
  note: string;
}

export interface VisbyPromptVisibilityRow extends VisbyProvenance {
  prompt_id: string | null;
  prompt: string | null;
  /** Accepted alias when the read model names the prompt text `prompt_text`. */
  prompt_text?: string | null;
  engine: string | null;
  visibility_score: number | null;
  mentioned: boolean | null;
  answers_analyzed: number | null;
}

export interface VisbyCompetitorRow extends VisbyProvenance {
  competitor: string | null;
  /** Accepted alias when the read model uses the source identifier. */
  competitor_id?: string | null;
  engine: string | null;
  share_of_voice: number | null;
  mention_rate: number | null;
  avg_position: number | null;
  visibility_score: number | null;
}

export interface VisbyCitationRow extends VisbyProvenance {
  cited_url: string | null;
  cited_domain: string | null;
  is_own_domain: boolean | null;
  /** Accepted alias when the read model names this `citation_position`. */
  position: number | null;
  citation_position?: number | null;
  prompt_text: string | null;
  prompt?: string | null;
}

export type VisbyPriority = "high" | "medium" | "low" | "unknown";

export interface VisbyTaskRow extends VisbyProvenance {
  task_id: string | null;
  title: string | null;
  status: string | null;
  priority: string | null;
  /** Vendor-supplied sorting rank; null means the source did not rank the task. */
  priority_rank: number | null;
  impact: string | null;
  category: string | null;
  page_url: string | null;
  due_at: string | null;
}

export interface VisbyContentRow extends VisbyProvenance {
  content_id: string | null;
  title: string | null;
  status: string | null;
  url: string | null;
  funnel_stage: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface VisbyGapAnalysisRow extends VisbyProvenance {
  gap_id: string | null;
  gap_type: string | null;
  prompt: string | null;
  competitor: string | null;
  opportunity_score: number | null;
  funnel_stage: string | null;
  recommended_task_id: string | null;
  recommended_content_id: string | null;
}

export interface VisbyReviewRow extends VisbyProvenance {
  review_id: string | null;
  platform: string | null;
  rating: number | null;
  sentiment: string | null;
  reviewed_at: string | null;
  source_url: string | null;
}

export interface VisbyModuleRows {
  "prompt-visibility": VisbyPromptVisibilityRow;
  competitors: VisbyCompetitorRow;
  citations: VisbyCitationRow;
  tasks: VisbyTaskRow;
  content: VisbyContentRow;
  "gap-analysis": VisbyGapAnalysisRow;
  reviews: VisbyReviewRow;
}
