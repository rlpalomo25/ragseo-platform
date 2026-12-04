"use client";

import useSWR from "swr";
import { apiFetch, apiUpload } from "@/lib/api";
import type {
  AhrefsStatus,
  AlsoAskedAccount,
  AlsoAskedSearchDetail,
  AlsoAskedSearchList,
  AlsoAskedStatus,
  AtpStatus,
  UbersuggestStatus,
  VendorTaskQueued,
  VisbyStatus,
} from "@/types/ingest";

const fetcher = <T>(url: string) => apiFetch<T>(url);

export function useAhrefsStatus() {
  return useSWR<AhrefsStatus>("/api/ahrefs/status", fetcher, {
    refreshInterval: 120000,
    revalidateOnFocus: false,
  });
}

export function queueAhrefsRank(domain: string): Promise<VendorTaskQueued> {
  return apiFetch<VendorTaskQueued>("/api/ahrefs/rank", {
    method: "POST",
    body: JSON.stringify({ domain }),
  });
}

export function useAtpStatus() {
  return useSWR<AtpStatus>("/api/atp/status", fetcher, {
    refreshInterval: 120000,
    revalidateOnFocus: false,
  });
}

export function queueAtpSearch(keyword: string): Promise<VendorTaskQueued> {
  return apiFetch<VendorTaskQueued>("/api/atp/search", {
    method: "POST",
    body: JSON.stringify({ keyword }),
  });
}

export function useAlsoAskedStatus() {
  return useSWR<AlsoAskedStatus>("/api/alsoasked/status", fetcher, {
    refreshInterval: 120000,
    revalidateOnFocus: false,
  });
}

export function queueAlsoAskedSearch(body: {
  terms: string[];
  language?: string;
  region?: string;
  depth?: number;
  fresh?: boolean;
}): Promise<VendorTaskQueued> {
  return apiFetch<VendorTaskQueued>("/api/alsoasked/search", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function checkAlsoAskedAccount(): Promise<AlsoAskedAccount> {
  return apiFetch<AlsoAskedAccount>("/api/alsoasked/account");
}

export function useAlsoAskedSearches() {
  return useSWR<AlsoAskedSearchList>("/api/alsoasked/searches?limit=50", fetcher, {
    refreshInterval: 30000,
    revalidateOnFocus: false,
  });
}

export function useAlsoAskedSearch(searchId: string | null) {
  return useSWR<AlsoAskedSearchDetail>(
    searchId ? `/api/alsoasked/searches/${encodeURIComponent(searchId)}` : null,
    fetcher,
    { revalidateOnFocus: false },
  );
}

export function queueVendorTask(url: string, body: Record<string, unknown>): Promise<VendorTaskQueued> {
  return apiFetch<VendorTaskQueued>(url, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function useUbersuggestStatus() {
  return useSWR<UbersuggestStatus>("/api/ubersuggest/status", fetcher, {
    refreshInterval: 120000,
    revalidateOnFocus: false,
  });
}

export function queueUbersuggestReport(body: {
  domain: string;
  report_type: string;
  lang?: string;
  loc_id?: string;
}): Promise<VendorTaskQueued> {
  return queueVendorTask("/api/ubersuggest/report", body);
}

export function uploadUbersuggestCsv(formData: FormData): Promise<{ imported: number; file_hash: string }> {
  return apiUpload("/api/ubersuggest/csv", formData);
}

export function useVisbyStatus() {
  return useSWR<VisbyStatus>("/api/visby/status", fetcher, {
    refreshInterval: 120000,
    revalidateOnFocus: false,
  });
}

export function queueVisbySummary(body: { domain: string; project_id: string }): Promise<VendorTaskQueued> {
  return queueVendorTask("/api/visby/summary", body);
}

export function uploadVisbyCsv(formData: FormData): Promise<{ imported: number; file_hash: string }> {
  return apiUpload("/api/visby/csv", formData);
}
