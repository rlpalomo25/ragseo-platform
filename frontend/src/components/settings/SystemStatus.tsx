"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import { Spinner } from "@/components/ui/Spinner";
import { useSettings } from "@/lib/hooks/useSettings";

export function SystemStatus() {
  const { data, error, isLoading, mutate } = useSettings();
  const [message, setMessage] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  if (isLoading) return <Spinner />;
  if (error) return <p role="alert" className="text-sm font-medium text-danger">Could not load system status.</p>;
  const system = data?.system;
  if (!system) return <p className="text-sm text-muted">No system status is available.</p>;

  const refresh = async () => {
    setRefreshing(true);
    setMessage("");
    try {
      await mutate();
      setMessage("Status refreshed.");
    } catch {
      setMessage("Could not refresh status.");
    } finally {
      setRefreshing(false);
    }
  };

  const items = [
    { label: "API", value: system.api },
    { label: "Database", value: system.database },
    { label: "Redis configured", value: system.redis_configured ? "Yes" : "No" },
    { label: "Queued jobs", value: String(system.queued_jobs) },
    { label: "Active sessions", value: String(system.active_sessions) },
    { label: "Model", value: system.llm_model },
    { label: "Embedding provider", value: system.embedding_provider },
    { label: "Build version", value: system.version },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="secondary" onClick={refresh} loading={refreshing}>
          <Icon name="retry" className="h-4 w-4" /> Refresh status
        </Button>
        {message && <p role="status" className="text-sm text-success">{message}</p>}
      </div>
      <Card>
        <CardHeader className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-ink">Runtime</h2>
          <Badge variant="info">Read-only</Badge>
        </CardHeader>
        <CardContent>
          <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((item) => (
              <div key={item.label} className="rounded-chip border border-line-soft bg-raised px-4 py-3">
                <dt className="text-xs font-medium text-muted">{item.label}</dt>
                <dd className="mt-1 break-words text-sm font-medium text-ink">{item.value}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-4 text-xs leading-relaxed text-muted">{system.note}</p>
        </CardContent>
      </Card>
    </div>
  );
}
