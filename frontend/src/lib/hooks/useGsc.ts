"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type {
  GscPropertiesResponse,
  GscReportPropertiesResponse,
  GscReportRange,
  GscReportResponse,
  GscSummaryResponse,
  GscSyncQueued,
} from "@/types/ingest";

const propertiesFetcher = (url: string) => apiFetch<GscPropertiesResponse>(url);
const summaryFetcher = (url: string) => apiFetch<GscSummaryResponse>(url);
const reportFetcher = (url: string) => apiFetch<GscReportResponse>(url);

export function useGscProperties() {
  return useSWR<GscPropertiesResponse>("/api/gsc/properties", propertiesFetcher, {
    refreshInterval: 60000,
    revalidateOnFocus: false,
  });
}

export function useGscSummary(siteUrl: string | null, day: string | null) {
  const key = siteUrl && day ? `/api/gsc/summary?site_url=${encodeURIComponent(siteUrl)}&day=${day}` : null;
  return useSWR<GscSummaryResponse>(key, summaryFetcher, {
    refreshInterval: 30000,
    revalidateOnFocus: false,
  });
}

/** Property picker data for Reporting readers (read-only, no sync controls). */
export function useGscReportProperties() {
  return useSWR<GscReportPropertiesResponse>(
    "/api/gsc/report/properties",
    (url: string) => apiFetch<GscReportPropertiesResponse>(url),
    { revalidateOnFocus: false }
  );
}

/** On-demand, cached reporting read. SWR de-dupes range switches and refreshes. */
export function useGscReport(siteUrl: string | null, range: GscReportRange) {
  const key = siteUrl
    ? `/api/gsc/report?site_url=${encodeURIComponent(siteUrl)}&range=${range}`
    : null;
  return useSWR<GscReportResponse>(key, reportFetcher, {
    revalidateOnFocus: false,
    keepPreviousData: true,
  });
}

/** Force a fresh bounded pull; caller can push the result into the SWR cache. */
export async function refreshGscReport(siteUrl: string, range: GscReportRange): Promise<GscReportResponse> {
  return apiFetch<GscReportResponse>(
    `/api/gsc/report?site_url=${encodeURIComponent(siteUrl)}&range=${range}&force=true`
  );
}

export async function queueGscSync(input: {
  site_url: string;
  day: string;
  provisional: boolean;
}): Promise<GscSyncQueued> {
  return apiFetch<GscSyncQueued>("/api/gsc/sync", {
    method: "POST",
    body: JSON.stringify({ ...input, search_type: "web" }),
  });
}
