"use client";

import useSWR from "swr";
import { apiFetch } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";

interface AuditEntry {
  id: string;
  username: string;
  action: string;
  route: string | null;
  detail: string | null;
  status_code: number | null;
  created_at: string;
}

interface AuditList {
  entries: AuditEntry[];
  total: number;
}

function displayDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value || "—";
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

/** Read-only audit trail; settings writes are the newest entries by default. */
export function AuditLogPanel() {
  const { data, error, isLoading } = useSWR<AuditList>(
    "/api/audit?limit=50",
    (url: string) => apiFetch<AuditList>(url),
    { revalidateOnFocus: false }
  );

  if (isLoading) return <Spinner />;
  if (error) {
    return <p role="alert" className="text-sm font-medium text-danger">Could not load the audit log.</p>;
  }

  return (
    <Card>
      <CardHeader className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold text-ink">Audit trail</h2>
        <Badge variant="info">Read-only</Badge>
      </CardHeader>
      <CardContent>
        {!data || data.entries.length === 0 ? (
          <p className="text-sm text-muted">No audit entries recorded.</p>
        ) : (
          <div className="scroll-region overflow-x-auto">
            <table className="data-table min-w-[760px]">
              <caption className="sr-only">Recent administrative actions, newest first</caption>
              <thead>
                <tr>
                  <th scope="col">When</th>
                  <th scope="col">User</th>
                  <th scope="col">Action</th>
                  <th scope="col">Route</th>
                  <th scope="col">Detail</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {data.entries.map((entry) => (
                  <tr key={entry.id}>
                    <td className="whitespace-nowrap text-ink">{displayDate(entry.created_at)}</td>
                    <th scope="row" className="whitespace-nowrap font-medium text-ink">{entry.username}</th>
                    <td className="text-ink">{entry.action}</td>
                    <td className="max-w-[220px] break-words text-ink">{entry.route || "—"}</td>
                    <td className="max-w-[320px] break-words text-ink">{entry.detail || "—"}</td>
                    <td className="text-ink">{entry.status_code ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
