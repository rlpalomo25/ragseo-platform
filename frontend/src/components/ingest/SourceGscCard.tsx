"use client";

import { useId, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { queueGscSync, useGscProperties, useGscSummary } from "@/lib/hooks/useGsc";
import type { GscMetric, GscSummaryResponse } from "@/types/ingest";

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

function MetricRows({ label, metric, variant }: {
  label: string;
  metric: GscMetric | null | undefined;
  variant: "success" | "warning";
}) {
  return (
    <tbody>
      <tr>
        <th scope="row" className="px-3 py-2 text-left font-medium text-ink">
          {label}{" "}
          <Badge variant={variant}>{metric?.is_provisional ? "Provisional" : "Final"}</Badge>
        </th>
        <td className="px-3 py-2 text-right text-ink">{metric ? metric.clicks.toLocaleString() : "—"}</td>
        <td className="px-3 py-2 text-right text-ink">{metric ? metric.impressions.toLocaleString() : "—"}</td>
        <td className="px-3 py-2 text-right text-ink">{metric ? `${(metric.ctr * 100).toFixed(2)}%` : "—"}</td>
        <td className="px-3 py-2 text-right text-ink">{metric ? metric.position.toFixed(1) : "—"}</td>
      </tr>
    </tbody>
  );
}

function SummaryTable({ summary }: { summary: GscSummaryResponse | undefined }) {
  return (
    <div className="mt-4 overflow-x-auto">
      <table className="w-full min-w-[540px] text-sm">
        <caption className="sr-only">
          Google Search Console measured totals. Detail rows are never summed into these values.
        </caption>
        <thead>
          <tr className="border-b border-line-soft text-muted">
            <th scope="col" className="px-3 py-2 text-left font-semibold">Data state</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold">Clicks</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold">Impressions</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold">CTR</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold">Position</th>
          </tr>
        </thead>
        <MetricRows label="D-3" metric={summary?.finalized} variant="success" />
        <MetricRows label="D-1" metric={summary?.provisional} variant="warning" />
      </table>
      <p className="mt-2 text-xs text-muted">
        {summary?.note ?? "Measured one row per data state; page and query rows are directional only."}
      </p>
    </div>
  );
}

export function SourceGscCard() {
  const headingId = useId();
  const { data, error, isLoading, mutate } = useGscProperties();
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const siteUrl = selected || data?.properties[0]?.site_url || "";
  const finalDay = pacificDay(3);
  const provisionalDay = pacificDay(1);
  const { data: finalSummary } = useGscSummary(siteUrl || null, finalDay);
  const { data: provisionalSummary } = useGscSummary(siteUrl || null, provisionalDay);

  const queue = async (day: string, provisional: boolean) => {
    if (!siteUrl) return;
    setBusy(true);
    setActionError("");
    setNotice("");
    try {
      const result = await queueGscSync({ site_url: siteUrl, day, provisional });
      setNotice(`Queued ${provisional ? "provisional" : "final"} sync (task ${result.task_id}).`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not queue GSC sync");
    } finally {
      setBusy(false);
      mutate();
    }
  };

  return (
    <section className="panel p-6" aria-labelledby={headingId}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 id={headingId} className="text-lg font-semibold text-ink">Google Search Console</h3>
          <p className="mt-1 text-sm text-muted">
            Official Search Analytics API. Measured totals only; no scraped or estimated values.
          </p>
        </div>
        <Badge variant={data?.enabled ? "success" : "warning"}>
          {data?.enabled ? "Enabled" : "Disabled by kill switch"}
        </Badge>
      </div>

      {isLoading ? (
        <div className="mt-4"><Spinner size="sm" /></div>
      ) : error ? (
        <p className="mt-4 text-sm font-medium text-danger" role="alert">Could not load GSC properties.</p>
      ) : !data?.enabled || data.properties.length === 0 ? (
        <p className="mt-4 text-sm text-muted">
          Set <code className="kbd">SEO_SOURCES_ENABLED=true</code> and{" "}
          <code className="kbd">GSC_ENABLED=true</code>, provide a read-only service account and
          seed exact property URLs with <code className="kbd">GSC_PROPERTIES</code>.
        </p>
      ) : (
        <>
          <div className="mt-4 flex flex-wrap gap-3">
            <Button onClick={() => queue(finalDay, false)} loading={busy} variant="secondary">
              Queue final sync (D-3)
            </Button>
            <Button onClick={() => queue(provisionalDay, true)} loading={busy} variant="secondary">
              Queue provisional refresh (D-1)
            </Button>
          </div>

          <h4 className="mt-5 text-sm font-semibold text-ink">Properties</h4>
          <ul className="mt-2 space-y-2">
            {data.properties.map((property) => (
              <li key={property.site_url} className="rounded-chip border border-line-soft bg-raised px-3 py-2 text-sm">
                <button
                  type="button"
                  onClick={() => setSelected(property.site_url)}
                  aria-pressed={siteUrl === property.site_url}
                  className="font-medium text-ink underline decoration-transparent hover:decoration-current focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
                >
                  {property.site_url}
                </button>
                {property.is_canonical && <span className="ml-2 text-muted">(canonical)</span>}
                {siteUrl === property.site_url && (
                  <span className="ml-2 text-muted">— selected for read view</span>
                )}
              </li>
            ))}
          </ul>

          <h4 className="mt-5 text-sm font-semibold text-ink">Measured totals for {siteUrl}</h4>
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
