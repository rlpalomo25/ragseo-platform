"use client";

import useSWR from "swr";
import { apiFetch, apiDownload } from "@/lib/api";
import type {
  AnalysisContext,
  AnalysisRunDetail,
  AnalysisStats,
  AnalystReport,
  IntelPackResponse,
  RouterDecisionResponse,
  StrategicDirectiveResponse,
  ExecutionPlanResponse,
  PageMapMatchResponse,
  KeywordDetail,
  KeywordList,
  RunComparisonData,
} from "@/types/analysis";

export type { RunComparisonData };

const fetcher = <T>(url: string) => apiFetch<T>(url);

export interface KeywordFilters {
  domain?: string;
  brand?: string;
  revenue_signal?: string;
  data_confidence?: string;
  requires_review?: boolean;
  flag?: string;
  search?: string;
  sort_by?: string;
  offset?: number;
}

function keywordQuery(filters: KeywordFilters): string {
  const params = new URLSearchParams();
  if (filters.domain) params.set("domain", filters.domain);
  if (filters.brand) params.set("brand", filters.brand);
  if (filters.revenue_signal) params.set("revenue_signal", filters.revenue_signal);
  if (filters.data_confidence) params.set("data_confidence", filters.data_confidence);
  if (filters.requires_review) params.set("requires_review", "true");
  if (filters.flag) params.set("flag", filters.flag);
  if (filters.search) params.set("search", filters.search);
  if (filters.sort_by) params.set("sort_by", filters.sort_by);
  if (filters.offset) params.set("offset", String(filters.offset));
  params.set("limit", "50");
  return params.toString();
}

export function useAnalysisRuns() {
  return useSWR<{ runs: AnalysisRunDetail[]; total: number }>(
    "/api/analysis/runs",
    fetcher,
    { refreshInterval: 5000, revalidateOnFocus: false }
  );
}

export function useAnalysisRun(runId: string | null) {
  return useSWR<AnalysisRunDetail>(
    runId ? `/api/analysis/runs/${runId}` : null,
    fetcher,
    { refreshInterval: 5000, revalidateOnFocus: false }
  );
}

export function useAnalysisStats(runId: string | null) {
  return useSWR<AnalysisStats>(
    runId ? `/api/analysis/runs/${runId}/stats` : null,
    fetcher,
    { revalidateOnFocus: false }
  );
}

export function useAnalystReport(runId: string | null) {
  return useSWR<AnalystReport>(
    runId ? `/api/analysis/runs/${runId}/analyst-report` : null,
    fetcher,
    { revalidateOnFocus: false },
  );
}

export function useIntelPack(runId: string | null) {
  return useSWR<IntelPackResponse>(
    runId ? `/api/analysis/runs/${runId}/intel-pack` : null,
    fetcher,
    { revalidateOnFocus: false },
  );
}

export function useRouterDecision(runId: string | null) {
  return useSWR<RouterDecisionResponse>(
    runId ? `/api/analysis/runs/${runId}/router-decision` : null,
    fetcher,
    { revalidateOnFocus: false },
  );
}

export function useStrategicDirectives(runId: string | null) {
  return useSWR<StrategicDirectiveResponse>(
    runId ? `/api/analysis/runs/${runId}/strategic-directives` : null,
    fetcher,
    { revalidateOnFocus: false },
  );
}

export function useExecutionPlans(runId: string | null) {
  return useSWR<ExecutionPlanResponse>(
    runId ? `/api/analysis/runs/${runId}/execution-plans` : null,
    fetcher,
    { revalidateOnFocus: false },
  );
}

export function useRunPageMap(runId: string | null) {
  return useSWR<PageMapMatchResponse>(
    runId ? `/api/analysis/runs/${runId}/page-map` : null,
    fetcher,
    { revalidateOnFocus: false },
  );
}

export async function approveExecutionPlanSkeleton(
  runId: string,
  planId: string,
  action: "approve" | "reject",
  options: { reasons?: string[]; page_map_confirmed?: boolean } = {},
) {
  return apiFetch<{
    plan_id: string;
    action: string;
    plan_status: string;
    human_approval_status: string;
    page_map_status: string | null;
    canonical_url: string | null;
    page_map_confirmed: boolean;
  }>(`/api/analysis/runs/${runId}/execution-plans/${planId}/approve-skeleton`, {
    method: "POST",
    body: JSON.stringify({ action, ...options }),
  });
}

export async function generateExecutionPlanFull(runId: string, planId: string) {
  return apiFetch<{
    plan_id: string;
    outcome: "generated" | "rejected" | "unavailable";
    plan_status: string;
    human_approval_status: string;
    errors: Array<{ type?: string; loc?: Array<string | number>; msg?: string; message?: string }>;
    full_plan_generated_at: string | null;
  }>(`/api/analysis/runs/${runId}/execution-plans/${planId}/generate-full-plan`, {
    method: "POST",
  });
}

export async function approveExecutionPlanFull(
  runId: string,
  planId: string,
  action: "approve" | "reject",
  options: { reasons?: string[] } = {},
) {
  return apiFetch<{
    plan_id: string;
    action: string;
    plan_status: string;
    human_approval_status: string;
  }>(`/api/analysis/runs/${runId}/execution-plans/${planId}/approve-full`, {
    method: "POST",
    body: JSON.stringify({ action, ...options }),
  });
}

export async function createJobFromExecutionPlan(runId: string, planId: string) {
  return apiFetch<{
    job_id: string;
    title: string;
    status: string;
    source_plan_id: string | null;
    plan_status: string;
  }>(`/api/analysis/runs/${runId}/execution-plans/${planId}/create-job`, {
    method: "POST",
  });
}

export function useAnalysisKeywords(runId: string | null, filters: KeywordFilters) {
  const query = keywordQuery(filters);
  return useSWR<KeywordList>(
    runId ? `/api/analysis/runs/${runId}/keywords?${query}` : null,
    fetcher,
    { revalidateOnFocus: false, keepPreviousData: true }
  );
}

export function useKeywordDetail(
  runId: string | null,
  keyword: string | null,
  domain: string | null
) {
  const params = domain ? `?domain=${encodeURIComponent(domain)}` : "";
  return useSWR<KeywordDetail>(
    runId && keyword
      ? `/api/analysis/runs/${runId}/keywords/${encodeURIComponent(keyword)}${params}`
      : null,
    fetcher,
    { revalidateOnFocus: false }
  );
}

export function useRunComparison(runA: string | null, runB: string | null) {
  return useSWR<RunComparisonData>(
    runA && runB
      ? `/api/analysis/compare?run_a=${runA}&run_b=${runB}`
      : null,
    fetcher,
    { revalidateOnFocus: false }
  );
}

export function useAnalysisContext() {
  return useSWR<AnalysisContext>("/api/analysis/context", fetcher, {
    revalidateOnFocus: false,
  });
}

export async function startAnalysisRun(): Promise<{ task_id: string; status: string }> {
  return apiFetch("/api/analysis/runs", { method: "POST" });
}

export async function saveAnalysisContext(body: {
  build_phase: number;
  active_roster: Array<{ keyword: string }>;
  priority_keywords: Array<{ keyword: string }>;
  priority_notes: string | null;
}): Promise<AnalysisContext> {
  return apiFetch("/api/analysis/context", {
    method: "PUT",
    body: JSON.stringify(body),
  });
}

export async function exportAnalysisCsv(runId: string): Promise<void> {
  return apiDownload(`/api/analysis/runs/${runId}/export`, `analysis-${runId}.csv`);
}
