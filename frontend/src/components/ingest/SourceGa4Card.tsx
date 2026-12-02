"use client";

import { useId, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import {
  queueGa4Realtime,
  queueGa4Sync,
  useGa4Connections,
  useGa4Summary,
} from "@/lib/hooks/useGa4";
import type { Ga4Metric, Ga4SummaryResponse } from "@/types/ingest";

function pacificDay(offset: number): string {
  const date = new Date(Date.now() - offset * 86_400_000);
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Los_Angeles",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(date);
  const value = (type: string) => parts.find((part) => part.type === type)?.value ?? "";
  return `${value("year")}-${value("month")}-${value("day")}`;
}

function MetricRow({ label, metric }: { label: string; metric: Ga4Metric | null | undefined }) {
  return (
    <tbody>
      <tr>
        <th scope="row" className="px-3 py-2 text-left font-medium text-ink">
          {label}{" "}
          <Badge variant={metric?.is_provisional ? "warning" : "success"}>
            {metric?.is_provisional ? "Provisional" : "Final"}
          </Badge>
        </th>
        <td className="px-3 py-2 text-right text-ink">{metric ? metric.sessions.toLocaleString() : "—"}</td>
        <td className="px-3 py-2 text-right text-ink">{metric ? metric.total_users.toLocaleString() : "—"}</td>
        <td className="px-3 py-2 text-right text-ink">
          {metric ? metric.screen_page_views.toLocaleString() : "—"}
        </td>
        <td className="px-3 py-2 text-right text-ink">{metric ? metric.key_events.toLocaleString() : "—"}</td>
      </tr>
    </tbody>
  );
}

function SummaryTable({ summary }: { summary: Ga4SummaryResponse | undefined }) {
  const flags = [summary?.finalized, summary?.provisional].filter(Boolean) as Ga4Metric[];
  return (
    <div className="mt-4 overflow-x-auto">
      <table className="w-full min-w-[600px] text-sm">
        <caption className="sr-only">
          Google Analytics 4 daily facts. Realtime snapshots are excluded from this table.
        </caption>
        <thead>
          <tr className="border-b border-line-soft text-muted">
            <th scope="col" className="px-3 py-2 text-left font-semibold">Data state</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold">Sessions</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold">Users</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold">Page views</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold">Key events</th>
          </tr>
        </thead>
        <MetricRow label="D-3" metric={summary?.finalized} />
        <MetricRow label="D-1" metric={summary?.provisional} />
      </table>
      <div className="mt-2 flex flex-wrap gap-2">
        {flags.some((metric) => metric.sampled) && <Badge variant="warning">Sampled</Badge>}
        {flags.some((metric) => metric.thresholded) && <Badge variant="warning">Thresholded</Badge>}
        {flags.some((metric) => metric.has_other_row) && <Badge variant="warning">(other) row present</Badge>}
        <Badge variant="info">Key events are not leads</Badge>
      </div>
      <p className="mt-2 text-xs text-muted">
        {summary?.note ?? "Daily reports only; realtime data is never counted as a historical KPI."}
      </p>
    </div>
  );
}

export function SourceGa4Card() {
  const headingId = useId();
  const { data, error, isLoading, mutate } = useGa4Connections();
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const propertyId = selected || data?.connections[0]?.property_id || "";
  const finalDay = pacificDay(3);
  const provisionalDay = pacificDay(1);
  const { data: finalSummary } = useGa4Summary(propertyId || null, finalDay);
  const { data: provisionalSummary } = useGa4Summary(propertyId || null, provisionalDay);

  const run = async (kind: "final" | "provisional" | "realtime") => {
    if (!propertyId) return;
    setBusy(true);
    setActionError("");
    setNotice("");
    try {
      const result = kind === "realtime"
        ? await queueGa4Realtime(propertyId)
        : await queueGa4Sync({
            property_id: propertyId,
            day: kind === "final" ? finalDay : provisionalDay,
            provisional: kind === "provisional",
          });
      setNotice(`Queued ${kind} request (task ${result.task_id}).`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : `Could not queue ${kind} request`);
    } finally {
      setBusy(false);
      mutate();
    }
  };

  return (
    <section className="panel p-6" aria-labelledby={headingId}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 id={headingId} className="text-lg font-semibold text-ink">Google Analytics 4</h3>
          <p className="mt-1 text-sm text-muted">
            Official Data API. Daily facts are measured; realtime snapshots stay separate.
          </p>
        </div>
        <Badge variant={data?.enabled ? "success" : "warning"}>
          {data?.enabled ? "Enabled" : "Disabled by kill switch"}
        </Badge>
      </div>

      {isLoading ? (
        <div className="mt-4"><Spinner size="sm" /></div>
      ) : error ? (
        <p className="mt-4 text-sm font-medium text-danger" role="alert">Could not load GA4 connections.</p>
      ) : !data?.enabled || data.connections.length === 0 ? (
        <p className="mt-4 text-sm text-muted">
          Set <code className="kbd">SEO_SOURCES_ENABLED=true</code> and{" "}
          <code className="kbd">GA4_ENABLED=true</code>, provide a read-only service account and
          seed numeric property IDs with <code className="kbd">GA4_PROPERTY_IDS</code>.
        </p>
      ) : (
        <>
          <div className="mt-4 flex flex-wrap gap-3">
            <Button onClick={() => run("final")} loading={busy} variant="secondary">
              Queue final sync (D-3)
            </Button>
            <Button onClick={() => run("provisional")} loading={busy} variant="secondary">
              Queue provisional refresh (D-1)
            </Button>
            <Button onClick={() => run("realtime")} loading={busy} variant="secondary">
              Queue realtime snapshot
            </Button>
          </div>

          <h4 className="mt-5 text-sm font-semibold text-ink">Properties</h4>
          <ul className="mt-2 space-y-2">
            {data.connections.map((connection) => (
              <li key={connection.property_id} className="rounded-chip border border-line-soft bg-raised px-3 py-2 text-sm">
                <button
                  type="button"
                  onClick={() => setSelected(connection.property_id)}
                  aria-pressed={propertyId === connection.property_id}
                  className="font-medium text-ink underline decoration-transparent hover:decoration-current focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
                >
                  {connection.property_id}
                </button>
                <span className="ml-2 text-muted">{connection.domain}</span>
                {connection.time_zone && <span className="ml-2 text-muted">· {connection.time_zone}</span>}
                {propertyId === connection.property_id && (
                  <span className="ml-2 text-muted">— selected for read view</span>
                )}
              </li>
            ))}
          </ul>

          <h4 className="mt-5 text-sm font-semibold text-ink">Daily facts for {propertyId}</h4>
          <SummaryTable summary={finalSummary && provisionalSummary ? {
            ...finalSummary,
            finalized: finalSummary.finalized,
            provisional: provisionalSummary.provisional,
          } : undefined} />

          {actionError && <p className="mt-3 text-sm font-medium text-danger" role="alert">{actionError}</p>}
          {notice && <p className="mt-3 text-sm text-success" role="status">{notice}</p>}
        </>
      )}
    </section>
  );
}
