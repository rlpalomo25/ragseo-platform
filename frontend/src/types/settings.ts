export type SettingsSection = "general" | "reporting" | "workflow" | "accessibility";

export interface SettingsValues {
  general: {
    workspace_label: string;
    time_zone: string;
    date_format: string;
    week_start: string;
    landing_page: string;
  };
  reporting: {
    gsc_property: string;
    ga4_property: string;
    range_key: string;
    ga4_tab: string;
    data_state: string;
  };
  workflow: {
    job_mode: string;
    doctrine_search: string;
    tone: string;
    target_word_count: number;
    internal_link_target: number;
  };
  accessibility: {
    theme: "dark" | "light";
    density: string;
    font_scale: number;
    motion: string;
  };
}

export interface SourceStatus {
  key: string;
  label: string;
  enabled: boolean;
  approved: boolean;
  approval_flag: string | null;
  requires_written_approval: boolean;
  connections: Array<{
    ref: string;
    domain: string;
    enabled: boolean;
    last_success_at: string | null;
    last_error: string | null;
    is_canonical?: boolean;
    quota?: unknown;
  }>;
}

export interface SystemStatus {
  api: string;
  database: string;
  redis_configured: boolean;
  queued_jobs: number;
  active_sessions: number;
  llm_model: string;
  embedding_provider: string;
  version: string;
  note: string;
}

export interface SettingsDocument {
  product: { name: string; logo: string; version: string };
  values: SettingsValues;
  options: Record<string, Array<string | number>>;
  sources: SourceStatus[];
  system: SystemStatus;
  runtime: { llm_model: string; embedding_provider: string };
  note: string;
}
