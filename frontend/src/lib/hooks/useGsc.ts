"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type {
  GscPropertiesResponse,
  GscSummaryResponse,
  GscSyncQueued,
} from "@/types/ingest";

const propertiesFetcher = (url: string) => apiFetch<GscPropertiesResponse>(url);
const summaryFetcher = (url: string) => apiFetch<GscSummaryResponse>(url);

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
