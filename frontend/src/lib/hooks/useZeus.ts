"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type {
  ZeusAnalysisProgress,
  ZeusKeywordBundlesResponse,
  ZeusJobSummary,
  ZeusMission,
  ZeusRecommendationsResponse,
} from "@/types/zeus";

const fetcher = <T,>(url: string) => apiFetch<T>(url);

export function useZeusJobs(limit = 30) {
  const { data, isLoading, mutate } = useSWR<{ jobs: ZeusJobSummary[] }>(
    `/api/zeus/jobs?limit=${limit}`,
    fetcher,
    { refreshInterval: 15000, revalidateOnFocus: false }
  );
  return { jobs: data?.jobs ?? [], isLoading, mutate };
}

export function useZeusMission(jobId: string | null) {
  const { data, isLoading, mutate } = useSWR<ZeusMission>(
    jobId ? `/api/zeus/jobs/${jobId}` : null,
    fetcher,
    {
      revalidateOnFocus: false,
      refreshInterval: (mission) => {
        if (!mission) return 0;
        const active =
          ["running", "awaiting_approval"].includes(mission.job.status) ||
          mission.plan?.plan_status === "skeleton_approved";
        return active ? 4000 : 0;
      },
    }
  );
  return { mission: data, isLoading, mutate };
}

export function useZeusRecommendations(limit = 10) {
  const { data, isLoading, mutate } = useSWR<ZeusRecommendationsResponse>(
    `/api/zeus/recommendations?limit=${limit}`,
    fetcher,
    { refreshInterval: 30000, revalidateOnFocus: false }
  );
  return { run: data?.run ?? null, recommendations: data?.recommendations ?? [], isLoading, mutate };
}

export function useZeusAnalysisProgress() {
  const { data, isLoading, mutate } = useSWR<ZeusAnalysisProgress>(
    `/api/zeus/analysis-progress`,
    fetcher,
    {
      revalidateOnFocus: false,
      refreshInterval: (progress) => {
        const status = progress?.run?.status;
        return status === "running" || status === "queued" ? 4000 : 30000;
      },
    }
  );
  return { progress: data ?? null, isLoading, mutate };
}

export function useZeusKeywordBundles(runId?: string | null) {
  const query = runId ? `?run_id=${encodeURIComponent(runId)}` : "";
  const { data, isLoading, mutate } = useSWR<ZeusKeywordBundlesResponse>(
    `/api/zeus/keyword-bundles${query}`,
    fetcher,
    { refreshInterval: 30000, revalidateOnFocus: false }
  );
  return { run: data?.run ?? null, bundles: data?.bundles ?? [], isLoading, mutate };
}

export async function zeusCreateJobFromPlan(
  runId: string,
  planId: string
): Promise<{ job_id: string }> {
  return apiFetch<{ job_id: string }>(
    `/api/analysis/runs/${runId}/execution-plans/${planId}/create-job`,
    { method: "POST", body: JSON.stringify({}) }
  );
}

export async function zeusApproveSkeleton(
  runId: string,
  planId: string,
  pageMapConfirmed: boolean
): Promise<unknown> {
  return apiFetch(`/api/analysis/runs/${runId}/execution-plans/${planId}/approve-skeleton`, {
    method: "POST",
    body: JSON.stringify({ action: "approve", page_map_confirmed: pageMapConfirmed }),
  });
}

export async function zeusRejectSkeleton(runId: string, planId: string): Promise<unknown> {
  return apiFetch(`/api/analysis/runs/${runId}/execution-plans/${planId}/approve-skeleton`, {
    method: "POST",
    body: JSON.stringify({ action: "reject", reasons: ["Rejected from Zeus mission view"] }),
  });
}

export async function zeusGenerateFullPlan(runId: string, planId: string): Promise<unknown> {
  return apiFetch(`/api/analysis/runs/${runId}/execution-plans/${planId}/generate-full-plan`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export async function zeusApproveFullPlan(
  runId: string,
  planId: string,
  action: "approve" | "reject"
): Promise<unknown> {
  return apiFetch(`/api/analysis/runs/${runId}/execution-plans/${planId}/approve-full`, {
    method: "POST",
    body: JSON.stringify({ action }),
  });
}
