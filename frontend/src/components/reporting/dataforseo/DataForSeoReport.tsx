"use client";

import { useMemo, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import { StatusChip } from "@/components/ui/StatusChip";
import { useAuth } from "@/lib/hooks/useAuth";
import {
  refreshDataForSeoReport,
  useDataForSeoKeywordHistory,
  useDataForSeoReport,
  useDataForSeoReportStatus,
} from "@/lib/hooks/useDataForSeoReport";
import { formatPeriod } from "@/lib/reportingPeriod";
import type { DataForSeoKeyword } from "@/types/dataforseoReport";
import {
  difficultyVariant,
  formatDateTime,
  formatDay,
  formatDecimal,
  formatNumber,
  prettyLabel,
  safeHttpUrl,
  sourceLabel,
} from "../ahrefs/ahrefsFormat";

type SortKey = "volume" | "difficulty" | "cpc" | "position";

const selectClass =
  "h-11 w-full rounded-chip border border-line bg-raised px-3 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "The DataForSEO report could not be read.";
}

function formatUsd(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

function monthLabel(month: string): string {
  const [year, m] = month.split("-").map(Number);
  if (!year || !m) return month;
  return new Intl.DateTimeFormat("en-US", { month: "short", year: "2-digit" }).format(
    new Date(year, m - 1, 1)
  );
}

function trendVariant(trend: DataForSeoKeyword["trend"]): "success" | "warning" | "info" {
  if (trend === "rising") return "success";
  if (trend === "declining") return "warning";
  return "info";
}

function sortKeywords(rows: DataForSeoKeyword[], sort: SortKey): DataForSeoKeyword[] {
  const copy = [...rows];
  copy.sort((a, b) => {
    if (sort === "difficulty") return (a.difficulty ?? 101) - (b.difficulty ?? 101);
    if (sort === "cpc") return (b.cpc ?? -1) - (a.cpc ?? -1);
    if (sort === "position") return (a.best_position ?? 999) - (b.best_position ?? 999);
    return (b.volume ?? -1) - (a.volume ?? -1);
  });
  return copy;
}

export function DataForSeoReport() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const status = useDataForSeoReportStatus();
  const hasSnapshot = Boolean(status.data?.latest_collected_at);
  const report = useDataForSeoReport(hasSnapshot);

  const [query, setQuery] = useState("");
  const [domain, setDomain] = useState("all");
  const [sort, setSort] = useState<SortKey>("volume");
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);

  const rows = useMemo(() => report.data?.keywords ?? [], [report.data?.keywords]);
  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const visible = rows.filter((row) => {
      if (needle && !row.keyword.includes(needle)) return false;
      if (domain === "unranked") return row.positions.length === 0;
      if (domain !== "all") return row.positions.some((p) => p.domain === domain);
      return true;
    });
    return sortKeywords(visible, sort);
  }, [rows, query, domain, sort]);

  const selected = useMemo(
    () => filtered.find((row) => row.key === selectedKey) ?? filtered[0] ?? null,
    [filtered, selectedKey]
  );

  const onRefresh = async () => {
    setRefreshError(null);
    setRefreshing(true);
    try {
      const next = await refreshDataForSeoReport();
      await status.mutate();
      await report.mutate(next, { revalidate: false });
    } catch (error) {
      setRefreshError(errorMessage(error));
    } finally {
      setRefreshing(false);
    }
  };

  if (status.isLoading && !status.data) {
    return (
      <div className="flex justify-center py-12">
        <Spinner size="lg" />
      </div>
    );
  }
  if (status.error) {
    return (
      <p role="alert" className="text-sm font-medium text-danger">
        {errorMessage(status.error)}
      </p>
    );
  }
  if (!status.data) return null;

  const s = status.data;
  const data = report.data;
  const summary = data?.summary;

  return (
    <div className="space-y-5">
      <section className="panel" aria-labelledby="dfs-source-heading">
        <div className="flex flex-wrap items-start justify-between gap-4 px-5 py-4">
          <div className="min-w-0">
            <h2 id="dfs-source-heading" className="text-sm font-semibold text-ink">
              DataForSEO Labs (Google)
            </h2>
            <p className="mt-1 text-xs leading-5 text-muted">
              {s.attribution}. {s.estimate_note}
            </p>
            <dl className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted">
              <div className="flex gap-1.5">
                <dt className="font-medium text-ink">Domains</dt>
                <dd className="break-all">{s.domains.length ? s.domains.join(", ") : "Not configured"}</dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="font-medium text-ink">Market</dt>
                <dd>
                  {s.location_code === 2840 ? "United States" : `Location ${s.location_code}`} ·{" "}
                  {s.language_code.toUpperCase()}
                </dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="font-medium text-ink">Ranked keywords per domain</dt>
                <dd>{s.ranked_limit}</dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="font-medium text-ink">Spend cap per refresh</dt>
                <dd>{formatUsd(s.max_cost_per_refresh)}</dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="font-medium text-ink">Last pulled</dt>
                <dd>{s.latest_collected_at ? formatDateTime(s.latest_collected_at) : "Never"}</dd>
              </div>
            </dl>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <StatusChip variant={s.ready ? (hasSnapshot ? "success" : "info") : "warning"}>
              {!s.enabled ? "Disabled" : !s.configured ? "No credentials" : hasSnapshot ? "Connected" : "Ready"}
            </StatusChip>
            {isAdmin && (
              <Button variant="secondary" size="sm" onClick={onRefresh} loading={refreshing} disabled={!s.ready}>
                <Icon name="retry" className="h-4 w-4" />
                Pull new data
              </Button>
            )}
          </div>
        </div>
        {isAdmin && s.ready && (
          <p className="border-t border-line-soft px-5 py-3 text-xs leading-5 text-muted">
            Each pull is charged to the DataForSEO balance (about $0.01 per domain plus a small
            per-keyword fee) and is stored, so viewing this page is free.
          </p>
        )}
        {refreshError && (
          <p role="alert" className="border-t border-line-soft px-5 py-3 text-sm font-medium text-danger">
            {refreshError}
          </p>
        )}
        {!s.ready && s.reason && (
          <p className="border-t border-line-soft px-5 py-4 text-sm leading-6 text-muted">{s.reason}</p>
        )}
        {s.ready && !hasSnapshot && (
          <p className="border-t border-line-soft px-5 py-4 text-sm leading-6 text-muted">
            No data has been pulled yet.{" "}
            {isAdmin ? "Use Pull new data to run the first pull." : "An admin needs to run the first pull."}
          </p>
        )}
      </section>

      {hasSnapshot && report.error && (
        <section className="panel px-5 py-6">
          <p role="alert" className="text-sm font-medium text-danger">
            {errorMessage(report.error)}
          </p>
        </section>
      )}

      {hasSnapshot && report.isLoading && !data && (
        <div className="flex justify-center py-12">
          <Spinner size="lg" />
        </div>
      )}

      {data && summary && (
        <>
          <div className="metric-grid">
            <div className="metric-tile">
              <p className="metric-label">Keywords</p>
              <p className="metric-value">{formatNumber(summary.keywords)}</p>
              <p className="mt-1 text-xs text-muted">
                {formatNumber(summary.ranked_for_tracked_domains)} ranked by a tracked domain ·{" "}
                {formatNumber(summary.top_3)} in the top 3
              </p>
            </div>
            <div className="metric-tile">
              <p className="metric-label">Total volume (est.)</p>
              <p className="metric-value">{formatNumber(summary.total_volume)}</p>
              <p className="mt-1 text-xs text-muted">Monthly searches, 12-month average</p>
            </div>
            <div className="metric-tile">
              <p className="metric-label">Avg difficulty (est.)</p>
              <p className="metric-value">{formatDecimal(summary.avg_difficulty)}</p>
              <p className="mt-1 text-xs text-muted">DataForSEO Labs keyword difficulty, 0–100</p>
            </div>
            <div className="metric-tile">
              <p className="metric-label">Avg CPC (est.)</p>
              <p className="metric-value">{formatUsd(summary.avg_cpc)}</p>
              <p className="mt-1 text-xs text-muted">Google Ads cost per click</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-muted">
            <span>
              Volume window:{" "}
              <span className="text-ink">
                {formatPeriod({ period_start: data.period_start, period_end: data.period_end, window_type: data.window_type })}
              </span>
            </span>
            <span>
              Pulled: <span className="text-ink">{formatDateTime(data.collected_at)}</span>
            </span>
            <span>
              Vendor data updated: <span className="text-ink">{formatDay(data.data_updated_at)}</span>
            </span>
            <span>
              Cost of this pull: <span className="text-ink">{formatUsd(data.cost_usd, 4)}</span>
            </span>
          </div>

          <section className="panel overflow-x-auto" aria-labelledby="dfs-domains-heading">
            <h2 id="dfs-domains-heading" className="px-5 pt-4 text-sm font-semibold text-ink">
              Domains
            </h2>
            <table className="mt-2 w-full text-left text-sm">
              <thead className="text-xs text-muted">
                <tr>
                  <th scope="col" className="px-5 py-2 font-medium">Domain</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">Ranked keywords</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">#1</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">#2–3</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">#4–10</th>
                  <th scope="col" className="px-3 py-2 text-right font-medium">#11–20</th>
                  <th scope="col" className="px-5 py-2 text-right font-medium">Est. monthly traffic</th>
                </tr>
              </thead>
              <tbody>
                {data.domain_summaries.map((d) => (
                  <tr key={d.domain} className="border-t border-line-soft">
                    <th scope="row" className="px-5 py-2 font-medium text-ink">{d.domain}</th>
                    {d.error ? (
                      <td colSpan={6} className="px-3 py-2 text-danger">{d.error}</td>
                    ) : (
                      <>
                        <td className="px-3 py-2 text-right tabular-nums">{formatNumber(d.total_ranked)}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{formatNumber(d.pos_1)}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{formatNumber(d.pos_2_3)}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{formatNumber(d.pos_4_10)}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{formatNumber(d.pos_11_20)}</td>
                        <td className="px-5 py-2 text-right tabular-nums">{formatNumber(Math.round(d.estimated_traffic ?? 0))}</td>
                      </>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="px-5 py-3 text-xs text-muted">
              Position counts cover every keyword DataForSEO has for the domain; the keyword list below holds the
              top {s.ranked_limit} per domain by estimated traffic.
            </p>
          </section>

          {data.errors.length > 0 && (
            <section className="panel px-5 py-4" aria-labelledby="dfs-partial-heading">
              <h2 id="dfs-partial-heading" className="text-sm font-semibold text-ink">Partial results</h2>
              <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm leading-6 text-muted">
                {data.errors.map((item) => (
                  <li key={`${item.source}-${item.error}`} className="break-words">
                    <span className="font-medium text-ink">{item.source}:</span> {item.error}
                  </li>
                ))}
              </ul>
            </section>
          )}

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.3fr)] lg:items-start">
            <section
              className="panel flex max-h-[60vh] min-w-0 flex-col lg:sticky lg:top-20 lg:max-h-[calc(100vh-7rem)]"
              aria-labelledby="dfs-keywords-heading"
            >
              <div className="border-b border-line-soft px-5 py-4">
                <div className="flex items-baseline justify-between gap-3">
                  <h2 id="dfs-keywords-heading" className="text-sm font-semibold text-ink">Keywords</h2>
                  <span className="text-xs text-muted">{filtered.length} of {rows.length}</span>
                </div>
                <div className="mt-4 space-y-3">
                  <Input
                    label="Search keywords"
                    type="search"
                    placeholder="Filter by keyword"
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                    autoComplete="off"
                  />
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label htmlFor="dfs-domain-filter" className="field-label">Ranked by</label>
                      <select id="dfs-domain-filter" value={domain} onChange={(e) => setDomain(e.target.value)} className={selectClass}>
                        <option value="all">Any domain</option>
                        {data.domains.map((d) => (
                          <option key={d} value={d}>{d}</option>
                        ))}
                        <option value="unranked">Not ranked (configured list)</option>
                      </select>
                    </div>
                    <div>
                      <label htmlFor="dfs-sort" className="field-label">Sort</label>
                      <select id="dfs-sort" value={sort} onChange={(e) => setSort(e.target.value as SortKey)} className={selectClass}>
                        <option value="volume">Highest volume</option>
                        <option value="difficulty">Easiest first</option>
                        <option value="cpc">Highest CPC</option>
                        <option value="position">Best position</option>
                      </select>
                    </div>
                  </div>
                </div>
              </div>
              <div className="min-h-0 flex-1 overflow-y-auto">
                {filtered.length === 0 ? (
                  <p className="px-5 py-8 text-sm text-muted">No keywords match these filters.</p>
                ) : (
                  <ul className="list-none">
                    {filtered.map((row) => {
                      const active = row.key === selected?.key;
                      return (
                        <li key={row.key} className="border-b border-line-soft last:border-0">
                          <button
                            type="button"
                            onClick={() => setSelectedKey(row.key)}
                            aria-current={active ? "true" : undefined}
                            className={`flex w-full min-w-0 flex-col gap-2 px-5 py-3 text-left transition-colors duration-150 hover:bg-raised focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent motion-reduce:transition-none ${active ? "bg-raised" : "bg-surface"}`}
                          >
                            <span className="flex items-start justify-between gap-3">
                              <span className="min-w-0 break-words text-sm font-medium text-ink">{row.keyword}</span>
                              <span className="shrink-0 text-xs tabular-nums text-muted">{formatNumber(row.volume)} vol (est.)</span>
                            </span>
                            <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                              <Badge variant={difficultyVariant(row.difficulty)}>KD {formatNumber(row.difficulty)}</Badge>
                              <StatusChip variant="neutral">CPC {formatUsd(row.cpc)}</StatusChip>
                              {row.best_position !== null && (
                                <StatusChip variant="neutral">Best #{row.best_position}</StatusChip>
                              )}
                            </span>
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            </section>

            {selected ? <KeywordDetail row={selected} /> : null}
          </div>
        </>
      )}
    </div>
  );
}

function KeywordDetail({ row }: { row: DataForSeoKeyword }) {
  const pulls = useDataForSeoKeywordHistory(row.keyword);
  const history = row.monthly_searches;
  const peak = Math.max(1, ...history.map((p) => p.volume ?? 0));

  return (
    <section className="panel min-w-0" aria-labelledby="dfs-detail-heading">
      <div className="border-b border-line-soft px-5 py-4">
        <h2 id="dfs-detail-heading" className="break-words text-base font-semibold text-ink">{row.keyword}</h2>
        <p className="mt-1 text-xs text-muted">
          {row.sources.map(sourceLabel).join(" · ")}
          {row.intent ? ` · ${prettyLabel(row.intent)} intent` : ""}
        </p>
      </div>

      <dl className="grid grid-cols-2 gap-x-5 gap-y-3 px-5 py-4 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-xs text-muted">Volume (12-mo avg, est.)</dt>
          <dd className="font-medium tabular-nums text-ink">{formatNumber(row.volume)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">CPC (est.)</dt>
          <dd className="font-medium tabular-nums text-ink">{formatUsd(row.cpc)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Paid competition</dt>
          <dd className="font-medium text-ink">
            {row.competition_level ? prettyLabel(row.competition_level.toLowerCase()) : "—"}
            {row.competition !== null ? ` (${formatDecimal(row.competition, 2)})` : ""}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Keyword difficulty (est.)</dt>
          <dd className="font-medium tabular-nums text-ink">{formatNumber(row.difficulty)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Trend (quarter / year)</dt>
          <dd className="flex items-center gap-2 font-medium text-ink">
            {row.trend ? <Badge variant={trendVariant(row.trend)}>{prettyLabel(row.trend)}</Badge> : "—"}
            <span className="text-xs tabular-nums text-muted">
              {row.trend_pct.quarterly ?? "—"}% / {row.trend_pct.yearly ?? "—"}%
            </span>
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Vendor data updated</dt>
          <dd className="font-medium text-ink">{formatDay(row.data_updated_at)}</dd>
        </div>
      </dl>

      <div className="border-t border-line-soft px-5 py-4">
        <h3 className="text-sm font-semibold text-ink">Monthly search volume (est.)</h3>
        {history.length === 0 ? (
          <p className="mt-2 text-sm text-muted">No monthly history returned.</p>
        ) : (
          <>
            <div className="mt-3 flex h-28 items-end gap-1" aria-hidden="true">
              {history.map((p) => (
                <div key={p.month} className="flex min-w-0 flex-1 flex-col items-center justify-end" title={`${monthLabel(p.month)}: ${formatNumber(p.volume)}`}>
                  <div className="w-full rounded-t bg-accent" style={{ height: `${Math.max(2, ((p.volume ?? 0) / peak) * 100)}%` }} />
                </div>
              ))}
            </div>
            <div className="mt-1 flex justify-between text-[11px] text-muted" aria-hidden="true">
              <span>{monthLabel(history[0].month)}</span>
              <span>{monthLabel(history[history.length - 1].month)}</span>
            </div>
            <details className="mt-2 text-xs">
              <summary className="cursor-pointer text-muted">Show values</summary>
              <table className="mt-2 w-full text-left">
                <caption className="sr-only">Monthly search volume for {row.keyword}</caption>
                <thead className="text-muted">
                  <tr>
                    <th scope="col" className="py-1 font-medium">Month</th>
                    <th scope="col" className="py-1 text-right font-medium">Searches</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((p) => (
                    <tr key={p.month} className="border-t border-line-soft">
                      <td className="py-1">{monthLabel(p.month)}</td>
                      <td className="py-1 text-right tabular-nums">{formatNumber(p.volume)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          </>
        )}
      </div>

      <div className="border-t border-line-soft px-5 py-4">
        <h3 className="text-sm font-semibold text-ink">Tracked domain positions</h3>
        {row.positions.length === 0 ? (
          <p className="mt-2 text-sm text-muted">None of the tracked domains rank in the top 100 for this keyword.</p>
        ) : (
          <ul className="mt-2 space-y-2 text-sm">
            {row.positions.map((p) => {
              const href = safeHttpUrl(p.url);
              return (
                <li key={`${p.domain}-${p.url}`} className="flex flex-wrap items-baseline justify-between gap-2">
                  <span className="min-w-0">
                    <span className="font-medium text-ink">#{p.position ?? "—"}</span>{" "}
                    <span className="text-muted">{p.domain}</span>
                    {href && (
                      <a href={href} target="_blank" rel="noopener noreferrer" className="ml-2 break-all text-xs text-accent underline">
                        {p.url}
                      </a>
                    )}
                  </span>
                  <span className="text-xs tabular-nums text-muted">
                    {formatDecimal(p.estimated_traffic)} est. visits/mo
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {pulls.data && pulls.data.points.length > 1 && (
        <div className="border-t border-line-soft px-5 py-4">
          <h3 className="text-sm font-semibold text-ink">Across stored pulls</h3>
          <table className="mt-2 w-full text-left text-xs">
            <thead className="text-muted">
              <tr>
                <th scope="col" className="py-1 font-medium">Pulled</th>
                <th scope="col" className="py-1 text-right font-medium">Volume</th>
                <th scope="col" className="py-1 text-right font-medium">CPC</th>
                <th scope="col" className="py-1 text-right font-medium">KD</th>
                <th scope="col" className="py-1 text-right font-medium">Best position</th>
              </tr>
            </thead>
            <tbody>
              {pulls.data.points.map((point) => (
                <tr key={point.collected_at} className="border-t border-line-soft">
                  <td className="py-1">{formatDateTime(point.collected_at)}</td>
                  <td className="py-1 text-right tabular-nums">{formatNumber(point.volume)}</td>
                  <td className="py-1 text-right tabular-nums">{formatUsd(point.cpc)}</td>
                  <td className="py-1 text-right tabular-nums">{formatNumber(point.difficulty)}</td>
                  <td className="py-1 text-right tabular-nums">{point.best_position ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
