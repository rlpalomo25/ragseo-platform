"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type {
  IngestStatusResponse,
  IngestResultResponse,
} from "@/types/ingest";

const ingestFetcher = (url: string) => apiFetch<IngestStatusResponse>(url);

export function useIngestStatus() {
  return useSWR<IngestStatusResponse>("/api/ingest/status", ingestFetcher, {
    refreshInterval: 30000,
    revalidateOnFocus: false,
  });
}

export async function runReingest(): Promise<IngestResultResponse> {
  return apiFetch<IngestResultResponse>("/api/ingest/reingest", {
    method: "POST",
  });
}

{}
