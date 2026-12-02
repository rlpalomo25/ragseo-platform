"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type {
  Ga4ReportPropertiesResponse,
  Ga4ReportRange,
  Ga4ReportResponse,
} from "@/types/ingest";

/** Property picker data for Reporting readers (read-only, no sync controls). */
export function useGa4ReportProperties() {
  return useSWR<Ga4ReportPropertiesResponse>(
    "/api/ga4/report/properties",
    (url: string) => apiFetch<Ga4ReportPropertiesResponse>(url),
    { revalidateOnFocus: false }
  );
}

/** On-demand, cached reporting read. SWR de-dupes range switches and refreshes. */
export function useGa4Report(propertyId: string | null, range: Ga4ReportRange) {
  const key = propertyId
    ? `/api/ga4/report?property_id=${encodeURIComponent(propertyId)}&range=${range}`
    : null;
  return useSWR<Ga4ReportResponse>(
    key,
    (url: string) => apiFetch<Ga4ReportResponse>(url),
    {
      revalidateOnFocus: false,
      keepPreviousData: true,
    }
  );
}

/** Force a fresh bounded pull; caller can push the result into the SWR cache. */
export async function refreshGa4Report(
  propertyId: string,
  range: Ga4ReportRange
): Promise<Ga4ReportResponse> {
  return apiFetch<Ga4ReportResponse>(
    `/api/ga4/report?property_id=${encodeURIComponent(propertyId)}&range=${range}&force=true`
  );
}
