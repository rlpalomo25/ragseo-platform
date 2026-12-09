"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type {
  DataForSeoHistoryPoint,
  DataForSeoReport,
  DataForSeoReportStatus,
} from "@/types/dataforseoReport";

const fetcher = <T>(url: string) => apiFetch<T>(url);

export function useDataForSeoReportStatus() {
  return useSWR<DataForSeoReportStatus>("/api/dataforseo/report/status", fetcher, {
    revalidateOnFocus: false,
  });
}

/** Newest stored snapshot. Reading never calls (or pays for) DataForSEO. */
export function useDataForSeoReport(hasSnapshot: boolean) {
  return useSWR<DataForSeoReport>(hasSnapshot ? "/api/dataforseo/report" : null, fetcher, {
    revalidateOnFocus: false,
    keepPreviousData: true,
  });
}

/** One keyword's metrics across stored pulls. */
export function useDataForSeoKeywordHistory(keyword: string | null) {
  return useSWR<{ keyword: string; points: DataForSeoHistoryPoint[] }>(
    keyword ? `/api/dataforseo/keyword-history?keyword=${encodeURIComponent(keyword)}` : null,
    fetcher,
    { revalidateOnFocus: false }
  );
}

/** Admin-only: call DataForSEO (spends account balance) and store a new snapshot. */
export async function refreshDataForSeoReport(): Promise<DataForSeoReport> {
  return apiFetch<DataForSeoReport>("/api/dataforseo/report/refresh", { method: "POST" });
}
