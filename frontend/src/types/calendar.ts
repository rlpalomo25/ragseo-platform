export interface CalendarEntry {
  id: string;
  title: string;
  brief: string | null;
  brand: string | null;
  content_type: string | null;
  target_keyword: string | null;
  planned_date: string | null;
  due_date: string | null;
  status: string;
  priority: string;
  owner_user_id: string | null;
  owner_username: string | null;
  created_by: string | null;
  job_id: string | null;
  job_status: string | null;
  publication_id: string | null;
  publication_url: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface CalendarListResponse {
  entries: CalendarEntry[];
}

export interface CalendarEntryInput {
  title: string;
  brief?: string;
  brand?: string;
  content_type?: string;
  target_keyword?: string;
  planned_date?: string;
  due_date?: string;
  priority?: string;
  notes?: string;
  status?: string;
}

export interface CalendarCreateJobResponse {
  entry: CalendarEntry;
  job_id: string;
}

export function calendarStatusVariant(
  status: string
): "success" | "warning" | "danger" | "info" | "default" {
  switch (status) {
    case "approved":
    case "published":
      return "success";
    case "awaiting_approval":
      return "warning";
    case "in_progress":
      return "info";
    case "cancelled":
      return "danger";
    default:
      return "default";
  }
}
