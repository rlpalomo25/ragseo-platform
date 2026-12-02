"use client";

import { Badge } from "@/components/ui/Badge";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { useSettings } from "@/lib/hooks/useSettings";

function valueOrDash(value: string | null | undefined): string {
  return value || "—";
}

export function SourceStatus() {
  const { data, error, isLoading } = useSettings();
  if (isLoading) return <Spinner />;
  if (error) return <p role="alert" className="text-sm font-medium text-danger">Could not load source status.</p>;
  const sources = data?.sources ?? [];

  return (
    <div className="space-y-5">
      <p className="text-sm text-muted">
        Read-only status from backend config and connection registries. Credentials and kill switches are never
        exposed here; paused paid sources require written approval before anyone can enable them in config.
      </p>
      {sources.length === 0 && <p className="text-sm text-muted">No source registrations are available.</p>}
      {sources.map((source) => (
        <Card key={source.key}>
          <CardHeader className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-ink">{source.label}</h2>
            <div className="flex flex-wrap gap-2">
              <Badge variant={source.enabled ? "success" : "default"}>
                {source.enabled ? "Enabled" : "Paused"}
              </Badge>
              {source.requires_written_approval && (
                <Badge variant={source.approved ? "success" : "warning"}>
                  {source.approved ? "Approved" : "Approval required"}
                </Badge>
              )}
              <Badge variant="info">Read-only</Badge>
            </div>
          </CardHeader>
          <CardContent>
            {source.approval_flag && (
              <p className="mb-3 text-xs text-muted">
                Written approval flag: <span className="font-semibold text-ink">{source.approval_flag}</span>
                {" "}({source.approved ? "set" : "not set"})
              </p>
            )}
            {source.connections.length === 0 ? (
              <p className="text-sm text-muted">No registered connections.</p>
            ) : (
              <div className="scroll-region overflow-x-auto">
                <table className="data-table min-w-[640px]">
                  <caption className="sr-only">
                    {source.label} connection health. No credentials are shown.
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">Reference</th>
                      <th scope="col">Domain</th>
                      <th scope="col">Connection</th>
                      <th scope="col">Canonical</th>
                      <th scope="col">Last success</th>
                      <th scope="col">Last error</th>
                    </tr>
                  </thead>
                  <tbody>
                    {source.connections.map((connection) => (
                      <tr key={`${source.key}-${connection.ref}`}>
                        <th scope="row" className="max-w-[260px] break-words font-medium text-ink">
                          {connection.ref}
                        </th>
                        <td className="text-ink">{valueOrDash(connection.domain)}</td>
                        <td className="text-ink">{connection.enabled ? "Enabled" : "Paused"}</td>
                        <td className="text-ink">
                          {connection.is_canonical === undefined ? "—" : connection.is_canonical ? "Yes" : "No"}
                        </td>
                        <td className="text-ink">{valueOrDash(connection.last_success_at)}</td>
                        <td className="max-w-[320px] text-ink">{valueOrDash(connection.last_error)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
