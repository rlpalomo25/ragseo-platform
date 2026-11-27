"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type {
  Ga4ConnectionsResponse,
  Ga4SummaryResponse,
  Ga4SyncQueued,
} from "@/types/ingest";

const connectionsFetcher = (url: string) => apiFetch<Ga4ConnectionsResponse>(url);
const summaryFetcher = (url: string) => apiFetch<Ga4SummaryResponse>(url);

export function useGa4Connections() {
  return useSWR<Ga4ConnectionsResponse>("/api/ga4/connections", connectionsFetcher, {
    refreshInterval: 60000,
    revalidateOnFocus: false,
  });
}

export function useGa4Summary(propertyId: string | null, day: string | null) {
  const key = propertyId && day
    ? `/api/ga4/summary?property_id=${encodeURIComponent(propertyId)}&day=${day}`
    : null;
  return useSWR<Ga4SummaryResponse>(key, summaryFetcher, {
    refreshInterval: 30000,
    revalidateOnFocus: false,
  });
}

export async function queueGa4Sync(input: {
  property_id: string;
  day: string;
  provisional: boolean;
}): Promise<Ga4SyncQueued> {
  return apiFetch<Ga4SyncQueued>("/api/ga4/sync", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function queueGa4Realtime(propertyId: string): Promise<Ga4SyncQueued> {
  return apiFetch<Ga4SyncQueued>("/api/ga4/realtime", {
    method: "POST",
    body: JSON.stringify({ property_id: propertyId }),
  });
}
