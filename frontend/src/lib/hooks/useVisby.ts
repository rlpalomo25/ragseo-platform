"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type {
  VisbyModuleKey,
  VisbyModuleResponse,
  VisbyModuleRows,
  VisbyStatusResponse,
} from "@/types/visby";

const fetcher = <T>(url: string) => apiFetch<T>(url);

/** Bounded read window. Reporting never asks for an unbounded export. */
export const VISBY_LIMIT = 50;

export function useVisbyStatus() {
  return useSWR<VisbyStatusResponse>("/api/visby/status", fetcher, {
    refreshInterval: 120000,
    revalidateOnFocus: false,
  });
}

/** A disabled key means "no query": no domain, no request, no invented data. */
export function useVisbyModule<K extends VisbyModuleKey>(
  module: K,
  domain: string,
  limit = VISBY_LIMIT
) {
  const trimmed = domain.trim();
  const key = trimmed
    ? `/api/visby/${module}?domain=${encodeURIComponent(trimmed)}&limit=${limit}`
    : null;
  return useSWR<VisbyModuleResponse<VisbyModuleRows[K]>>(key, fetcher, {
    revalidateOnFocus: false,
    keepPreviousData: false,
  });
}

/** One call per module; all are unconditional so hook order stays stable. */
export function useVisbyModules(domain: string, limit = VISBY_LIMIT) {
  return {
    "prompt-visibility": useVisbyModule("prompt-visibility", domain, limit),
    competitors: useVisbyModule("competitors", domain, limit),
    citations: useVisbyModule("citations", domain, limit),
    tasks: useVisbyModule("tasks", domain, limit),
    content: useVisbyModule("content", domain, limit),
    "gap-analysis": useVisbyModule("gap-analysis", domain, limit),
    reviews: useVisbyModule("reviews", domain, limit),
  };
}

export type VisbyModules = ReturnType<typeof useVisbyModules>;
