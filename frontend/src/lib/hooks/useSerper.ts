"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type {
  SerperSearchDetail,
  SerperSearchList,
  SerperStatus,
} from "@/types/serper";

const fetcher = <T,>(url: string) => apiFetch<T>(url);

export function useSerperStatus() {
  return useSWR<SerperStatus>("/api/serper/status", fetcher, {
    refreshInterval: 120000,
    revalidateOnFocus: false,
  });
}

export function queueSerperSearch(body: {
  query: string;
  language?: string;
  region?: string;
}) {
  return apiFetch<{ queued: boolean; task_id: string; query: string }>(
    "/api/serper/search",
    { method: "POST", body: JSON.stringify(body) },
  );
}

export function useSerperSearches() {
  return useSWR<SerperSearchList>("/api/serper/searches?limit=50", fetcher, {
    refreshInterval: 30000,
    revalidateOnFocus: false,
  });
}

export function useSerperSearch(searchId: string | null) {
  return useSWR<SerperSearchDetail>(
    searchId ? `/api/serper/searches/${encodeURIComponent(searchId)}` : null,
    fetcher,
    { revalidateOnFocus: false },
  );
}
