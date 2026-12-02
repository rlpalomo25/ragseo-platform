"use client";

import { useId, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { Tabs } from "@/components/ui/Tabs";
import { refreshGa4Report, useGa4Report, useGa4ReportProperties } from "@/lib/hooks/useGa4Report";
import type {
  Ga4ReportMetric,
  Ga4ReportPanel,
  Ga4ReportRange,
  Ga4ReportResponse,
} from "@/types/ingest";

const RANGES: Array<{ key: Ga4ReportRange; label: string }> = [
  { key: "30d", label: "Last 30 days" },
  { key: "3mo", label: "3 months" },
  { key: "6mo", label: "6 months" },
];

type Format = "count" | "percent" | "seconds" | "decimal";
type MetricKey = Exclude<keyof Ga4ReportMetric, "key">;

interface Column {
  key: MetricKey;
  label: string;
  format: Format;
}

/** A missing metric stays missing. It never becomes a misleading zero. */
function display(value: number | null | undefined, format: Format): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  if (format === "percent") return `${(value * 100).toFixed(2)}%`;
  if (format === "seconds") return `${Math.round(value).toLocaleString()}s`;
  if (format === "decimal") return value.toFixed(2);
  return Math.round(value).toLocaleString();
}

/** Chart geometry is only drawn for measured values; absence stays absent. */
function isMetric(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

/** GA4 `date` is YYYYMMDD; render a compact MM-DD label without changing the value. */
function dayLabel(key: string | undefined): string {
  if (!key) return "";
  if (/^\d{8}$/.test(key)) return `${key.slice(4, 6)}-${key.slice(6, 8)}`;
  return key.slice(5);
}

function QualityBadges({ panel }: { panel: Ga4ReportPanel | undefined }) {
  if (!panel) return null;
  return (
    <div className="flex flex-wrap gap-2">
      {panel.sampled && <Badge variant="warning">Sampled</Badge>}
      {panel.thresholded && <Badge variant="warning">Thresholded</Badge>}
      {panel.has_other_row && <Badge variant="info">(other) row</Badge>}
    </div>
  );
}

function KpiTiles({ totals, end_date }: { totals: Ga4ReportMetric | null; end_date?: string }) {
  const tiles: Column[] = [
    { key: "sessions", label: "Sessions", format: "count" },
    { key: "total_users", label: "Users", format: "count" },
    { key: "new_users", label: "New users", format: "count" },
    { key: "engaged_sessions", label: "Engaged sessions", format: "count" },
    { key: "engagement_rate", label: "Engagement rate", format: "percent" },
    { key: "screen_page_views", label: "Page views", format: "count" },
    { key: "key_events", label: "Key events", format: "count" },
  ];
  return (
    <section aria-labelledby="ga4-kpi-heading">
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <h2 id="ga4-kpi-heading" className="text-base font-semibold text-ink">Measured activity</h2>
        <span className="text-xs text-muted">Through {end_date ?? "—"}</span>
      </div>
      <dl className="metric-grid">
        {tiles.map((tile) => (
          <div key={tile.key} className="metric-tile">
            <dt className="metric-label">{tile.label}</dt>
            <dd className="metric-value">{display(totals?.[tile.key], tile.format)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function TrendStrip({
  rows,
  id = "ga4-trend-heading",
  title = "Daily sessions trend",
}: {
  rows: Ga4ReportMetric[];
  id?: string;
  title?: string;
}) {
  if (rows.length === 0) {
    return <p className="text-sm text-muted">No daily rows were returned for this range.</p>;
  }
  const max = Math.max(...rows.map((row) => (isMetric(row.sessions) ? row.sessions : 0)), 0);
  return (
    <section aria-labelledby={id}>
      <h2 id={id} className="mb-1 text-base font-semibold text-ink">{title}</h2>
      <p className="mb-3 text-xs text-muted">
        Bar height reflects sessions; full values are listed for screen readers.
      </p>
      <ol className="scroll-region flex min-h-28 items-end gap-1 overflow-x-auto pb-1">
        {rows.map((row, index) => {
          const sessions = row.sessions;
          const height = isMetric(sessions) && max > 0 ? `${Math.max(2, (sessions / max) * 72)}px` : null;
          return (
            <li key={`${row.key ?? "day"}-${index}`} className="flex min-w-7 flex-1 flex-col items-center gap-1">
              <span className="sr-only">
                {row.key ?? "Unknown day"}: {display(sessions, "count")} sessions,{" "}
                {display(row.engaged_sessions, "count")} engaged sessions,{" "}
                {display(row.engagement_rate, "percent")} engagement rate
              </span>
              {height && <div aria-hidden="true" className="w-full rounded-sm bg-accent" style={{ height }} />}
              <span aria-hidden="true" className="text-[10px] text-muted">
                {dayLabel(row.key)}
              </span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

function ChannelShareChart({
  rows,
  totalSessions,
}: {
  rows: Ga4ReportMetric[];
  totalSessions: number | null | undefined;
}) {
  if (rows.length === 0) {
    return <p className="text-sm text-muted">No channel rows were returned for this range.</p>;
  }
  const max = Math.max(...rows.map((row) => (isMetric(row.sessions) ? row.sessions : 0)), 0);
  return (
    <section aria-labelledby="ga4-channel-share-heading">
      <h3 id="ga4-channel-share-heading" className="mb-1 text-sm font-semibold text-ink">Session share by channel</h3>
      <p className="mb-3 text-xs text-muted">
        Bar length and label both show measured sessions; share uses total measured sessions.
      </p>
      <ol className="space-y-3">
        {rows.map((row, index) => {
          const name = row.key ?? "Unknown channel";
          const sessions = row.sessions;
          const share =
            isMetric(sessions) && isMetric(totalSessions) && totalSessions > 0
              ? `${((sessions / totalSessions) * 100).toFixed(1)}%`
              : "—";
          const width =
            isMetric(sessions) && max > 0
              ? `${Math.max(0, Math.min(100, (sessions / max) * 100))}%`
              : null;
          return (
            <li key={`${name}-${index}`}>
              <div className="mb-1 flex flex-wrap items-baseline justify-between gap-2 text-sm">
                <span className="font-medium text-ink">{name}</span>
                <span className="tabular-nums text-muted">{display(sessions, "count")} sessions · {share}</span>
              </div>
              <span className="sr-only">
                {name}: {display(sessions, "count")} sessions, {share} of total sessions.
              </span>
              <div aria-hidden="true" className="h-2 rounded-sm bg-raised">
                {width && <div className="h-2 rounded-sm bg-accent" style={{ width }} />}
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

function ChannelEngagementChart({ rows }: { rows: Ga4ReportMetric[] }) {
  if (rows.length === 0) {
    return <p className="text-sm text-muted">No channel rows were returned for this range.</p>;
  }
  return (
    <section aria-labelledby="ga4-channel-engagement-heading">
      <h3 id="ga4-channel-engagement-heading" className="mb-1 text-sm font-semibold text-ink">Engagement rate by channel</h3>
      <p className="mb-3 text-xs text-muted">
        Bar length and label both show the measured engagement rate.
      </p>
      <ol className="space-y-3">
        {rows.map((row, index) => {
          const name = row.key ?? "Unknown channel";
          const rate = row.engagement_rate;
          const width = isMetric(rate) ? `${Math.max(0, Math.min(100, rate * 100))}%` : null;
          return (
            <li key={`${name}-${index}`}>
              <div className="mb-1 flex flex-wrap items-baseline justify-between gap-2 text-sm">
                <span className="font-medium text-ink">{name}</span>
                <span className="tabular-nums text-muted">{display(rate, "percent")}</span>
              </div>
              <span className="sr-only">
                {name}: {display(rate, "percent")} engagement rate.
              </span>
              <div aria-hidden="true" className="h-2 rounded-sm bg-raised">
                {width && <div className="h-2 rounded-sm bg-accent" style={{ width }} />}
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

function DataTable({
  id,
  title,
  panel,
  keyLabel,
  columns,
}: {
  id: string;
  title: string;
  panel: Ga4ReportPanel | undefined;
  keyLabel: string;
  columns: Column[];
}) {
  return (
    <Card>
      <CardHeader className="flex flex-wrap items-center justify-between gap-2">
        <h3 id={id} className="text-sm font-semibold text-ink">{title}</h3>
        <QualityBadges panel={panel} />
      </CardHeader>
      <CardContent>
        {!panel || panel.rows.length === 0 ? (
          <p className="text-sm text-muted">No rows returned for this range.</p>
        ) : (
          <div className="scroll-region overflow-x-auto">
            <table className="data-table min-w-[520px]">
              <caption className="sr-only">
                {title} — measured Google Analytics 4 rows. {keyLabel} and {columns.length} metrics per row.
              </caption>
              <thead>
                <tr>
                  <th scope="col">{keyLabel}</th>
                  {columns.map((column) => (
                    <th key={column.key} scope="col" className="text-right">{column.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {panel.rows.map((row, index) => (
                  <tr key={`${row.key ?? "row"}-${index}`}>
                    <th scope="row" className="max-w-[240px] break-words font-medium text-ink">
                      {row.key ?? "—"}
                    </th>
                    {columns.map((column) => (
                      <td key={column.key} className="text-right tabular-nums text-ink">
                        {display(row[column.key], column.format)}
                      </td>
                    ))}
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

function Provenance({ report }: { report: Ga4ReportResponse }) {
  return (
    <Card>
      <CardHeader><h2 className="text-sm font-semibold text-ink">Data provenance</h2></CardHeader>
      <CardContent>
        <dl className="grid gap-2 text-sm sm:grid-cols-2">
          <div><dt className="text-muted">Source</dt><dd className="text-ink">Google Analytics 4 · Data API v1beta</dd></div>
          <div><dt className="text-muted">Signal</dt><dd className="text-ink">Measured · not an estimate</dd></div>
          <div><dt className="text-muted">Window</dt><dd className="text-ink">{report.start_date} → {report.end_date}</dd></div>
          <div><dt className="text-muted">Time zone</dt><dd className="text-ink">{report.time_zone}</dd></div>
          <div><dt className="text-muted">Captured</dt><dd className="text-ink">{report.captured_at ?? "—"}</dd></div>
          <div><dt className="text-muted">Cache</dt><dd className="text-ink">{report.cache_hit ? "Reused append-only snapshot" : "Fresh bounded pull"}</dd></div>
        </dl>
        <p className="mt-3 text-xs leading-relaxed text-muted">{report.note}</p>
      </CardContent>
    </Card>
  );
}

const CHANNEL_COLUMNS: Column[] = [
  { key: "sessions", label: "Sessions", format: "count" },
  { key: "engaged_sessions", label: "Engaged", format: "count" },
  { key: "engagement_rate", label: "Engagement", format: "percent" },
  { key: "screen_page_views", label: "Page views", format: "count" },
  { key: "key_events", label: "Key events", format: "count" },
];

const LANDING_COLUMNS: Column[] = [
  { key: "sessions", label: "Sessions", format: "count" },
  { key: "engaged_sessions", label: "Engaged", format: "count" },
  { key: "engagement_rate", label: "Engagement", format: "percent" },
  { key: "screen_page_views_per_session", label: "Views / session", format: "decimal" },
  { key: "key_events", label: "Key events", format: "count" },
];

const AUDIENCE_COLUMNS: Column[] = [
  { key: "sessions", label: "Sessions", format: "count" },
  { key: "engaged_sessions", label: "Engaged", format: "count" },
  { key: "engagement_rate", label: "Engagement", format: "percent" },
  { key: "average_session_duration", label: "Avg. duration", format: "seconds" },
  { key: "key_events", label: "Key events", format: "count" },
];

function TrafficAcquisitionPanel({ report }: { report: Ga4ReportResponse }) {
  const channels = report.panels.channels?.rows ?? [];
  return (
    <div className="space-y-5">
      <Card>
        <CardHeader className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-ink">Traffic acquisition mix</h2>
          <QualityBadges panel={report.panels.channels} />
        </CardHeader>
        <CardContent>
          <div className="grid gap-6 lg:grid-cols-2">
            <ChannelShareChart rows={channels} totalSessions={report.totals?.sessions} />
            <ChannelEngagementChart rows={channels} />
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><h2 className="text-base font-semibold text-ink">Acquisition over time</h2></CardHeader>
        <CardContent>
          <TrendStrip
            id="ga4-acquisition-trend-heading"
            title="Daily sessions by acquisition date"
            rows={report.panels.days?.rows ?? []}
          />
        </CardContent>
      </Card>
      <DataTable
        id="ga4-acquisition-channels-heading"
        title="Acquisition detail"
        panel={report.panels.channels}
        keyLabel="Channel"
        columns={CHANNEL_COLUMNS}
      />
      <Provenance report={report} />
    </div>
  );
}

function OverviewPanel({ report }: { report: Ga4ReportResponse }) {
  return (
    <div className="space-y-5">
      <KpiTiles totals={report.totals} end_date={report.end_date} />
      <Card>
        <CardHeader><h2 className="text-base font-semibold text-ink">Performance over time</h2></CardHeader>
        <CardContent><TrendStrip rows={report.panels.days?.rows ?? []} /></CardContent>
      </Card>
      <DataTable
        id="ga4-channels-heading"
        title="Acquisition channels"
        panel={report.panels.channels}
        keyLabel="Channel"
        columns={CHANNEL_COLUMNS}
      />
      <Provenance report={report} />
    </div>
  );
}

function LandingPagesPanel({ report }: { report: Ga4ReportResponse }) {
  return (
    <div className="space-y-5">
      <DataTable
        id="ga4-landing-heading"
        title="Landing pages"
        panel={report.panels.landing_pages}
        keyLabel="Landing page"
        columns={LANDING_COLUMNS}
      />
      <p className="text-xs text-muted">
        Range-aggregated entry pages. Key events are counted but are not mapped to leads.
      </p>
      <Provenance report={report} />
    </div>
  );
}

function AudiencePanel({ report }: { report: Ga4ReportResponse }) {
  const headingId = useId();
  const [dimension, setDimension] = useState<"devices" | "countries">("devices");
  const panel = dimension === "devices" ? report.panels.devices : report.panels.countries;
  return (
    <div className="space-y-5">
      <section aria-labelledby={headingId}>
        <h2 id={headingId} className="sr-only">Audience dimension</h2>
        <fieldset>
          <legend className="field-label mb-1">Break down by</legend>
          <div className="segmented">
            {([
              { key: "devices", label: "Device" },
              { key: "countries", label: "Country" },
            ] as const).map((item) => (
              <button
                key={item.key}
                type="button"
                onClick={() => setDimension(item.key)}
                aria-pressed={dimension === item.key}
                className={`segment-button focus-visible:ring-2 focus-visible:ring-accent ${
                  dimension === item.key
                    ? "border-accent bg-accent text-accent-ink focus-visible:ring-accent-ink"
                    : "border-transparent text-muted hover:bg-raised hover:text-ink"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </fieldset>
      </section>
      <DataTable
        id="ga4-audience-heading"
        title={dimension === "devices" ? "Device quality" : "Country quality"}
        panel={panel}
        keyLabel={dimension === "devices" ? "Device" : "Country"}
        columns={AUDIENCE_COLUMNS}
      />
      <Provenance report={report} />
    </div>
  );
}

/** A measured, source-scoped report. No estimates, no coerced zeroes. */
export function Ga4Report() {
  const headingId = useId();
  const { data: properties, error: propertiesError, isLoading: propertiesLoading } = useGa4ReportProperties();
  const [selected, setSelected] = useState("");
  const [range, setRange] = useState<Ga4ReportRange>("30d");
  const [refreshing, setRefreshing] = useState(false);
  const [actionError, setActionError] = useState("");
  const [actionMessage, setActionMessage] = useState("");

  const propertyId = selected || properties?.properties[0]?.property_id || "";
  const { data: report, error, isLoading, mutate } = useGa4Report(propertyId || null, range);

  const refresh = async () => {
    if (!propertyId) return;
    setRefreshing(true);
    setActionError("");
    setActionMessage("");
    try {
      const fresh = await refreshGa4Report(propertyId, range);
      await mutate(fresh, { revalidate: false });
      setActionMessage("Fresh GA4 snapshot captured.");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not refresh GA4 report");
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <AppShell
      eyebrow="Reporting"
      title="Google Analytics"
      description="Measured GA4 acquisition, landing pages and engagement from official Google APIs. Realtime snapshots stay separate from history."
      actions={
        <Button variant="secondary" onClick={refresh} loading={refreshing} disabled={!propertyId}>
          Refresh report
        </Button>
      }
    >
      <section aria-labelledby={headingId} className="space-y-5">
        <h2 id={headingId} className="sr-only">Reporting controls</h2>
        <div className="toolbar">
          <div className="toolbar-field">
            <label htmlFor="ga4-property" className="field-label">Property</label>
            <select
              id="ga4-property"
              value={propertyId}
              onChange={(event) => setSelected(event.target.value)}
              className="h-11 w-full rounded-chip border border-line bg-raised px-3 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {!propertyId && <option value="">Select a property</option>}
              {properties?.properties.map((property) => (
                <option key={property.property_id} value={property.property_id}>
                  {property.domain} — {property.property_id}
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
          <p role="alert" className="text-sm font-medium text-danger">Could not load GA4 properties.</p>
        )}
        {propertiesLoading && <Spinner />}
        {!propertiesLoading && properties?.properties.length === 0 && (
          <p className="text-sm text-muted">No enabled GA4 properties are configured.</p>
        )}
        {actionError && (
          <p role="alert" className="rounded-chip border border-danger px-4 py-3 text-sm font-medium text-danger">
            {actionError}
          </p>
        )}
        {actionMessage && <p role="status" className="text-sm text-success">{actionMessage}</p>}

        {propertyId && (
          <Tabs
            label="Google Analytics report views"
            items={[
              {
                id: "overview",
                label: "Overview",
                content: (
                  <div className="space-y-5">
                    {error ? (
                      <p role="alert" className="text-sm font-medium text-danger">
                        {error instanceof Error ? error.message : "Could not load the GA4 report."}
                      </p>
                    ) : isLoading && !report ? (
                      <Spinner />
                    ) : report ? (
                      <>
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant={report.is_provisional ? "warning" : "success"}>
                            {report.is_provisional ? "Provisional" : "Final"}
                          </Badge>
                          <Badge variant="info">Measured</Badge>
                        </div>
                        <OverviewPanel report={report} />
                      </>
                    ) : (
                      <p className="text-sm text-muted">No GA4 data is available for this property and period.</p>
                    )}
                  </div>
                ),
              },
              {
                id: "traffic-acquisition",
                label: "Traffic acquisition",
                content: (
                  <div className="space-y-5">
                    {error ? (
                      <p role="alert" className="text-sm font-medium text-danger">
                        {error instanceof Error ? error.message : "Could not load the GA4 report."}
                      </p>
                    ) : isLoading && !report ? (
                      <Spinner />
                    ) : report ? (
                      <TrafficAcquisitionPanel report={report} />
                    ) : (
                      <p className="text-sm text-muted">No GA4 data is available for this property and period.</p>
                    )}
                  </div>
                ),
              },
              {
                id: "landing-pages",
                label: "Landing pages",
                content: report ? <LandingPagesPanel report={report} /> : (
                  <p className="text-sm text-muted">No GA4 data is available for this property and period.</p>
                ),
              },
              {
                id: "audience-device",
                label: "Audience & device",
                content: report ? <AudiencePanel report={report} /> : (
                  <p className="text-sm text-muted">No GA4 data is available for this property and period.</p>
                ),
              },
            ]}
          />
        )}
      </section>
    </AppShell>
  );
}
