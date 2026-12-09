"use client";

import { useId, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { Tabs } from "@/components/ui/Tabs";
import { GscIndexing } from "@/components/reporting/gsc/GscIndexing";
import { refreshGscReport, useGscReport, useGscReportProperties } from "@/lib/hooks/useGsc";
import type {
  GscReportMetric,
  GscReportPanel,
  GscReportRange,
  GscReportResponse,
} from "@/types/ingest";

const RANGES: Array<{ key: GscReportRange; label: string }> = [
  { key: "30d", label: "Last 30 days" },
  { key: "3mo", label: "3 months" },
  { key: "6mo", label: "6 months" },
];

type Format = "count" | "percent" | "position";

/** A missing metric stays missing. It never becomes a misleading zero. */
function display(value: number | null | undefined, format: Format): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  if (format === "percent") return `${(value * 100).toFixed(2)}%`;
  if (format === "position") return value.toFixed(1);
  return Math.round(value).toLocaleString();
}

function KpiTiles({ totals, end_date }: { totals: GscReportMetric | null; end_date?: string }) {
  const tiles: Array<{ label: string; value: string; format: Format }> = [
    { label: "Clicks", value: "clicks", format: "count" },
    { label: "Impressions", value: "impressions", format: "count" },
    { label: "CTR", value: "ctr", format: "percent" },
    { label: "Average position", value: "position", format: "position" },
  ];
  return (
    <section aria-labelledby="gsc-kpi-heading">
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <h2 id="gsc-kpi-heading" className="text-base font-semibold text-ink">Measured performance</h2>
        <Badge variant="success">Final</Badge>
        <Badge variant="info">Multimodal</Badge>
        <span className="text-xs text-muted">Through {end_date ?? "—"} (Pacific)</span>
      </div>
      <dl className="metric-grid">
        {tiles.map((tile) => {
          const raw = totals?.[tile.value as keyof GscReportMetric] as number | null | undefined;
          return (
            <div key={tile.value} className="metric-tile">
              <dt className="metric-label">{tile.label}</dt>
              <dd className="metric-value">{display(raw, tile.format)}</dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
}

function TrendStrip({ rows }: { rows: GscReportMetric[] }) {
  if (rows.length === 0) {
    return <p className="text-sm text-muted">No daily rows were returned for this range.</p>;
  }
  // Only measured days set the scale. A missing day is not a zero-click day.
  const measured = rows
    .map((row) => row.clicks)
    .filter((value): value is number => typeof value === "number" && Number.isFinite(value));
  const max = Math.max(...measured, 1);
  const missingCount = rows.length - measured.length;
  return (
    <section aria-labelledby="gsc-trend-heading">
      <h2 id="gsc-trend-heading" className="mb-1 text-base font-semibold text-ink">Daily clicks trend</h2>
      <p className="mb-3 text-xs text-muted">
        Multimodal · final data only. Bar height reflects clicks; full values are listed for screen readers.
        {missingCount > 0 && (
          <>
            {" "}
            Dashed outlines mark {missingCount} {missingCount === 1 ? "day" : "days"} with no clicks data,
            which is not the same as zero clicks.
          </>
        )}
      </p>
      <ol className="scroll-region flex min-h-28 items-end gap-1 overflow-x-auto pb-1">
        {rows.map((row, index) => (
          <li key={`${row.key ?? "day"}-${index}`} className="flex min-w-7 flex-1 flex-col items-center gap-1">
            <span className="sr-only">
              {row.key ?? "Unknown day"}:{" "}
              {typeof row.clicks === "number" && Number.isFinite(row.clicks)
                ? `${display(row.clicks, "count")} clicks`
                : "no clicks data"}
              ,{" "}
              {display(row.impressions, "count")} impressions, {display(row.ctr, "percent")} CTR,
              position {display(row.position, "position")}
            </span>
            {typeof row.clicks === "number" && Number.isFinite(row.clicks) ? (
              <div
                aria-hidden="true"
                className="w-full rounded-sm bg-accent"
                style={{ height: `${Math.max(2, (row.clicks / max) * 72)}px` }}
              />
            ) : (
              <div
                aria-hidden="true"
                title="No data"
                className="h-[72px] w-full rounded-sm border border-dashed border-muted"
              />
            )}
            <span aria-hidden="true" className="text-[10px] text-muted">
              {(row.key ?? "").slice(5)}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}

function DataTable({
  id,
  title,
  panel,
  keyLabel,
}: {
  id: string;
  title: string;
  panel: GscReportPanel | undefined;
  keyLabel: string;
}) {
  return (
    <Card>
      <CardHeader className="flex flex-wrap items-center justify-between gap-2">
        <h3 id={id} className="text-sm font-semibold text-ink">{title}</h3>
        <Badge variant="info">{panel?.search_type === "web" ? "Web" : "Multimodal"}</Badge>
      </CardHeader>
      <CardContent>
        {!panel || panel.rows.length === 0 ? (
          <p className="text-sm text-muted">No rows returned for this range.</p>
        ) : (
          <>
            <div className="scroll-region overflow-x-auto">
              <table className="data-table min-w-[400px]">
                <caption className="sr-only">
                  {title} — measured Google Search Console rows. {keyLabel} and four metrics per row.
                </caption>
                <thead>
                  <tr>
                    <th scope="col">{keyLabel}</th>
                    <th scope="col" className="text-right">Clicks</th>
                    <th scope="col" className="text-right">Impr.</th>
                    <th scope="col" className="text-right">CTR</th>
                    <th scope="col" className="text-right">Pos.</th>
                  </tr>
                </thead>
                <tbody>
                  {panel.rows.map((row, index) => (
                    <tr key={`${row.key ?? "row"}-${index}`}>
                      <th scope="row" className="max-w-[220px] break-words font-medium text-ink">
                        {row.key ?? "—"}
                      </th>
                      <td className="text-right tabular-nums text-ink">{display(row.clicks, "count")}</td>
                      <td className="text-right tabular-nums text-ink">{display(row.impressions, "count")}</td>
                      <td className="text-right tabular-nums text-ink">{display(row.ctr, "percent")}</td>
                      <td className="text-right tabular-nums text-ink">{display(row.position, "position")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {panel.truncated && (
              <p className="mt-2 text-xs font-medium text-warning" role="status">
                Google truncated this panel; values shown are the top rows only.
              </p>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}

function Provenance({ report }: { report: GscReportResponse }) {
  return (
    <Card>
      <CardHeader><h2 className="text-sm font-semibold text-ink">Data provenance</h2></CardHeader>
      <CardContent>
        <dl className="grid gap-2 text-sm sm:grid-cols-2">
          <div><dt className="text-muted">Source</dt><dd className="text-ink">Google Search Console · Search Analytics API</dd></div>
          <div><dt className="text-muted">Signal</dt><dd className="text-ink">Measured · not an estimate</dd></div>
          <div><dt className="text-muted">Window</dt><dd className="text-ink">{report.start_date} → {report.end_date}</dd></div>
          <div><dt className="text-muted">Captured</dt><dd className="text-ink">{report.captured_at ?? "—"}</dd></div>
          <div><dt className="text-muted">Cache</dt><dd className="text-ink">{report.cache_hit ? "Reused append-only snapshot" : "Fresh bounded pull"}</dd></div>
          <div><dt className="text-muted">Detail panels</dt><dd className="text-ink">Days / Pages / Devices use webMultimodal; Queries uses web</dd></div>
        </dl>
        <p className="mt-3 text-xs leading-relaxed text-muted">{report.note}</p>
      </CardContent>
    </Card>
  );
}

function PerformanceReport({ report }: { report: GscReportResponse }) {
  return (
    <>
      <KpiTiles totals={report.totals} end_date={report.end_date} />
      <Card>
        <CardHeader><h2 className="text-base font-semibold text-ink">Performance over time</h2></CardHeader>
        <CardContent><TrendStrip rows={report.panels.days?.rows ?? []} /></CardContent>
      </Card>
      <section aria-labelledby="gsc-drivers-heading" className="grid gap-4 lg:grid-cols-2">
        <h2 id="gsc-drivers-heading" className="sr-only">Dimension breakdowns</h2>
        <section aria-labelledby="gsc-queries-heading">
          <DataTable
            id="gsc-queries-heading"
            title="Queries"
            panel={report.panels.queries}
            keyLabel="Query"
          />
          <p className="mt-2 text-xs text-muted">
            Web search type — Google does not allow query grouping for multimodal.
          </p>
        </section>
        <section aria-labelledby="gsc-pages-heading">
          <DataTable id="gsc-pages-heading" title="Pages" panel={report.panels.pages} keyLabel="Page" />
        </section>
        <section aria-labelledby="gsc-devices-heading">
          <DataTable id="gsc-devices-heading" title="Search devices" panel={report.panels.devices} keyLabel="Device" />
        </section>
        <section aria-labelledby="gsc-days-heading">
          <DataTable id="gsc-days-heading" title="Days" panel={report.panels.days} keyLabel="Day" />
        </section>
      </section>
      <Provenance report={report} />
    </>
  );
}

/** A measured, source-scoped report. No estimates, no coerced zeroes. */
export function GscReport() {
  const headingId = useId();
  const { data: properties, error: propertiesError, isLoading: propertiesLoading } = useGscReportProperties();
  const [selected, setSelected] = useState("");
  const [range, setRange] = useState<GscReportRange>("30d");
  const [refreshing, setRefreshing] = useState(false);
  const [actionError, setActionError] = useState("");

  const siteUrl = selected || properties?.properties[0]?.site_url || "";
  const { data: report, error, isLoading, mutate } = useGscReport(siteUrl || null, range);

  const refresh = async () => {
    if (!siteUrl) return;
    setRefreshing(true);
    setActionError("");
    try {
      const fresh = await refreshGscReport(siteUrl, range);
      await mutate(fresh, { revalidate: false });
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not refresh GSC report");
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <AppShell
      eyebrow="Reporting"
      title="Google Search Console"
      description="Measured search performance and page indexing from official Google APIs. Final data only, no estimates."
      actions={
        <Button variant="secondary" onClick={refresh} loading={refreshing} disabled={!siteUrl}>
          Refresh performance
        </Button>
      }
    >
      <section aria-labelledby={headingId} className="space-y-5">
        <h2 id={headingId} className="sr-only">Reporting controls</h2>
        <div className="toolbar">
          <div className="toolbar-field">
            <label htmlFor="gsc-property" className="field-label">
              Property
            </label>
            <select
              id="gsc-property"
              value={siteUrl}
              onChange={(event) => setSelected(event.target.value)}
              className="h-11 w-full rounded-chip border border-line bg-raised px-3 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {!siteUrl && <option value="">Select a property</option>}
              {properties?.properties.map((property) => (
                <option key={property.site_url} value={property.site_url}>
                  {property.domain} — {property.site_url}
                </option>
              ))}
            </select>
          </div>
          <fieldset>
            <legend className="field-label mb-1">Period</legend>
            <div className="segmented">
              {RANGES.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setRange(item.key)}
                  aria-pressed={range === item.key}
                  className={`segment-button focus-visible:ring-2 focus-visible:ring-accent ${
                    range === item.key
                      ? "border-accent bg-accent text-accent-ink focus-visible:ring-accent-ink"
                      : "border-transparent text-muted hover:bg-raised hover:text-ink"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </fieldset>
        </div>

        {propertiesError && (
          <p role="alert" className="text-sm font-medium text-danger">Could not load GSC properties.</p>
        )}
        {propertiesLoading && <Spinner />}
        {!propertiesLoading && properties?.properties.length === 0 && (
          <p className="text-sm text-muted">No enabled GSC properties are configured.</p>
        )}

        {siteUrl && (
          <Tabs
            label="Google Search Console report views"
            items={[
              {
                id: "performance",
                label: "Performance",
                content: (
                  <div className="space-y-5">
                    {actionError && (
                      <p role="alert" className="rounded-chip border border-danger px-4 py-3 text-sm font-medium text-danger">
                        {actionError}
                      </p>
                    )}
                    {error ? (
                      <p role="alert" className="text-sm font-medium text-danger">
                        {error instanceof Error ? error.message : "Could not load the GSC report."}
                      </p>
                    ) : isLoading && !report ? (
                      <Spinner />
                    ) : report ? (
                      <PerformanceReport report={report} />
                    ) : (
                      <p className="text-sm text-muted">No performance data is available for this property and period.</p>
                    )}
                  </div>
                ),
              },
              {
                id: "page-indexing",
                label: "Page Indexing",
                content: <GscIndexing siteUrl={siteUrl} range={range} />,
              },
            ]}
          />
        )}
      </section>
    </AppShell>
  );
}
