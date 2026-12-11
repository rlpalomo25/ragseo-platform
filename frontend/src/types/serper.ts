export interface SerperStatus {
  enabled: boolean;
  approved: boolean;
  configured: boolean;
  language: string;
  region: string;
  note: string;
}

export interface SerperSearchSummary {
  id: string;
  query: string;
  language: string;
  region: string;
  status: string;
  result_count: number;
  requested_at: string | null;
  completed_at: string | null;
  provider: "serper";
}

export interface SerperResult {
  id: string;
  result_type: "people_also_ask" | "related_search";
  question: string | null;
  answer_excerpt: string | null;
  source_url: string | null;
  source_title: string | null;
  rank: number | null;
  provider: "serper";
  retrieved_at: string | null;
}

export interface SerperSearchDetail extends SerperSearchSummary {
  results: SerperResult[];
}

export interface SerperSearchList {
  searches: SerperSearchSummary[];
  total: number;
  limit: number;
  offset: number;
}
