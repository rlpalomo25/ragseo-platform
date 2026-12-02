"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type {
  SerpCollectResponse,
  SerpFilesResponse,
  SerpReportResponse,
  SerpRunDetail,
  SerpStatus,
} from "@/types/serp";

const fetcher = <T>(url: string) => apiFetch<T>(url);

export function useSerpStatus() {
  return useSWR<SerpStatus>("/api/serp/status", fetcher, {
    refreshInterval: 120000,
    revalidateOnFocus: false,
  });
}

/** The report is a parsed Drive read; it only runs while the source is enabled. */
export function useSerpReport(enabled: boolean) {
  return useSWR<SerpReportResponse>(enabled ? "/api/serp/report" : null, fetcher, {
    revalidateOnFocus: false,
    keepPreviousData: true,
  });
}

export function useSerpRun(runId: string | null) {
  return useSWR<SerpRunDetail>(
    runId ? `/api/serp/runs/${encodeURIComponent(runId)}` : null,
    fetcher,
    { revalidateOnFocus: false, keepPreviousData: false }
  );
}

/** Admin-only: bypass the backend's short-lived parse cache and reread Drive. */
export async function refreshSerpReport(): Promise<SerpReportResponse> {
  return apiFetch<SerpReportResponse>("/api/serp/refresh", { method: "POST" });
}

/** Admin-only: dispatch keywords to the configured n8n SERP collection webhook. */
export async function collectSerpKeywords(keywords: string[]): Promise<SerpCollectResponse> {
  return apiFetch<SerpCollectResponse>("/api/serp/collect", {
    method: "POST",
    body: JSON.stringify({ keywords }),
  });
}

/** Kept for the source-inventory endpoint; the report view uses the parsed runs. */
export function useSerpFiles(enabled: boolean) {
  return useSWR<SerpFilesResponse>(enabled ? "/api/serp/files" : null, fetcher, {
    revalidateOnFocus: false,
    keepPreviousData: true,
  });
}
