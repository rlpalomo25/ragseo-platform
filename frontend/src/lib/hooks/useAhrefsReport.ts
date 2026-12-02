"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type { AhrefsReportResponse, AhrefsReportStatus } from "@/types/ahrefsReport";

const fetcher = <T>(url: string) => apiFetch<T>(url);

export function useAhrefsReportStatus() {
  return useSWR<AhrefsReportStatus>("/api/ahrefs/report/status", fetcher, {
    refreshInterval: 120000,
    revalidateOnFocus: false,
  });
}

/** The report is an on-demand Ahrefs read; it only runs while the source is enabled. */
export function useAhrefsReport(enabled: boolean) {
  return useSWR<AhrefsReportResponse>(enabled ? "/api/ahrefs/report" : null, fetcher, {
    revalidateOnFocus: false,
    keepPreviousData: true,
  });
}

/** Admin-only: bypass the backend's short-lived report cache and reread Ahrefs. */
export async function refreshAhrefsReport(): Promise<AhrefsReportResponse> {
  return apiFetch<AhrefsReportResponse>("/api/ahrefs/report/refresh", { method: "POST" });
}
