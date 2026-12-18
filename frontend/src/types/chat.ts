export type ChatAgentType = "analyst" | "router" | "writer" | "auditor";

export type ChatBrand = "mastershield" | "kleangutter" | "mmgg";

export interface ChatCitation {
  doc_number: string;
  doc_title: string;
  heading_path?: string;
  version?: string | null;
  score?: number | null;
}

export interface ChatContextStatus {
  brand?: string | null;
  brand_source?: "thread" | "message" | "job" | "run" | "none";
  job_id?: string | null;
  run_id?: string | null;
  keyword?: string | null;
  domain?: string | null;
  doctrine_docs?: string[];
  market_data?: boolean;
  learning?: boolean;
  approved_plans?: number;
  insufficient_evidence?: boolean;
  action_error?: string | null;
  unsupported_citations?: string[];
  stopped?: boolean;
}

export interface ChatAction {
  type: string;
  execution_plan_id: string;
  keyword: string;
  page_type?: string;
  page_subtype?: string;
  brand?: string;
  deployment_brands?: string[];
  status?: "proposed" | "created" | "failed" | null;
  job_id?: string | null;
  error?: string | null;
}

export interface ChatMessage {
  id: string;
  thread_id: string;
  role: "user" | "assistant";
  content: string;
  citations: ChatCitation[];
  context_status: ChatContextStatus;
  action: ChatAction | null;
  action_status?: string | null;
  action_job_id?: string | null;
  model?: string | null;
  error?: string | null;
  created_at: string;
}

export interface ChatThread {
  id: string;
  agent_type: ChatAgentType;
  brand: string | null;
  job_id?: string | null;
  run_id?: string | null;
  keyword?: string | null;
  domain?: string | null;
  title: string;
  created_at: string;
  updated_at: string;
  message_count?: number;
}

export interface ChatThreadDetail {
  thread: ChatThread;
  messages: ChatMessage[];
}

export interface ChatDonePayload {
  message_id: string;
  content: string;
  citations: ChatCitation[];
  context_status: ChatContextStatus;
  action: ChatAction | null;
  error: string | null;
}

export interface ChatActionResponse {
  job_id: string;
  job_url: string;
  status: string;
  message: ChatMessage;
}

export interface ChatUsageBucket {
  messages: number;
  input_tokens: number;
  output_tokens: number;
  estimated_cost_usd?: number;
}

export interface ChatUsageDay extends ChatUsageBucket {
  date: string;
}

export interface ChatUsageModel extends ChatUsageBucket {
  model: string;
}

export interface ChatUsage {
  days: number;
  totals: ChatUsageBucket;
  by_day: ChatUsageDay[];
  by_model: ChatUsageModel[];
  prices_configured: boolean;
  budget: {
    enforced: boolean;
    daily_tokens: number;
    used_24h: number;
  };
}
