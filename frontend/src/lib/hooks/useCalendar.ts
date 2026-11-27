import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import type {
  CalendarCreateJobResponse,
  CalendarEntry,
  CalendarEntryInput,
  CalendarListResponse,
} from "@/types/calendar";

export interface CalendarFilters {
  from?: string;
  to?: string;
  brand?: string;
  status?: string;
  content_type?: string;
}

export function useCalendar(filters?: CalendarFilters) {
  const params = new URLSearchParams();
  if (filters?.from) params.set("from", filters.from);
  if (filters?.to) params.set("to", filters.to);
  if (filters?.brand) params.set("brand", filters.brand);
  if (filters?.status) params.set("status", filters.status);
  if (filters?.content_type) params.set("content_type", filters.content_type);
  const query = params.toString();
  const { data, isLoading, mutate } = useSWR<CalendarListResponse>(
    `/api/calendar${query ? `?${query}` : ""}`,
    (url: string) => apiFetch<CalendarListResponse>(url),
    { refreshInterval: 15000 }
  );
  return { entries: data?.entries ?? [], isLoading, mutate };
}

export async function createCalendarEntry(body: CalendarEntryInput): Promise<CalendarEntry> {
  return apiFetch<CalendarEntry>("/api/calendar", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateCalendarEntry(
  id: string,
  body: Partial<CalendarEntryInput>
): Promise<CalendarEntry> {
  return apiFetch<CalendarEntry>(`/api/calendar/${id}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function createJobFromCalendarEntry(id: string): Promise<CalendarCreateJobResponse> {
  return apiFetch<CalendarCreateJobResponse>(`/api/calendar/${id}/create-job`, {
    method: "POST",
  });
}
