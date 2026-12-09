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
  refreshAhrefsReport,
  useAhrefsReport,
  useAhrefsReportStatus,
} from "@/lib/hooks/useAhrefsReport";
import type { AhrefsRun } from "@/types/ahrefsReport";
import { AhrefsRunDetail } from "./AhrefsRunDetail";
import {
  difficultyVariant,
  formatDateTime,
  formatDay,
  formatDecimal,
  formatNumber,
  prettyLabel,
  sourceLabel,
} from "./ahrefsFormat";

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "The Ahrefs report could not be read.";
}

function hasSource(run: AhrefsRun, source: string): boolean {
  if (source === "all") return true;
  if (source === "domain") return run.sources.some((item) => item.startsWith("domain:"));
  return run.sources.includes(source);
}

type SortKey = "volume" | "difficulty" | "position";

function sortRuns(runs: AhrefsRun[], sort: SortKey): AhrefsRun[] {
  const copy = [...runs];
  copy.sort((a, b) => {
    if (sort === "difficulty") {
      return (a.metrics.difficulty ?? 101) - (b.metrics.difficulty ?? 101);
    }
    if (sort === "position") {
      return (a.metrics.best_position ?? 999) - (b.metrics.best_position ?? 999);
    }
    return (b.metrics.volume ?? -1) - (a.metrics.volume ?? -1);
  });
  return copy;
}

export function AhrefsReport() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const status = useAhrefsReportStatus();
  const enabled = Boolean(status.data?.enabled);
  const configured = Boolean(status.data?.configured);
  const approved = Boolean(status.data?.approved);
  const ready = enabled && configured && approved;
  const report = useAhrefsReport(ready);

  const [query, setQuery] = useState("");
  const [source, setSource] = useState("all");
  const [sort, setSort] = useState<SortKey>("volume");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);

  const runs = useMemo(() => report.data?.runs ?? [], [report.data?.runs]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const visible = runs.filter((run) => {
      if (needle && !run.keyword.toLowerCase().includes(needle)) return false;
      return hasSource(run, source);
    });
    return sortRuns(visible, sort);
  }, [runs, query, source, sort]);

  const selected = useMemo(
    () => filtered.find((run) => run.run_id === selectedId) ?? filtered[0] ?? null,
    [filtered, selectedId]
  );

  const onRefresh = async () => {
    setRefreshError(null);
    setRefreshing(true);
    try {
      const next = await refreshAhrefsReport();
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

  const reportData = report.data;
  const summary = reportData?.summary;
  const overviewShare =
    summary && summary.keywords > 0
      ? `${Math.round((summary.ai_overviews / summary.keywords) * 100)}% of keywords`
      : "No keywords yet";

  return (
    <div className="space-y-5">
      <section className="panel" aria-labelledby="ahrefs-source-heading">
        <div className="flex flex-wrap items-start justify-between gap-4 px-5 py-4">
          <div className="min-w-0">
            <h2 id="ahrefs-source-heading" className="text-sm font-semibold text-ink">
              Ahrefs API v3
            </h2>
            <p className="mt-1 text-xs leading-5 text-muted">
              Live, read-only SERP Overview and Keywords Explorer data.{" "}
              {status.data.attribution}. Estimates, kept separate from measured GSC/GA4 KPIs.
            </p>
            <dl className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted">
              <div className="flex gap-1.5">
                <dt className="font-medium text-ink">Country</dt>
                <dd>{(status.data.country ?? "").toUpperCase() || "—"}</dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="font-medium text-ink">Domains</dt>
                <dd className="break-all">
                  {status.data.domains.length > 0 ? status.data.domains.join(", ") : "Not configured"}
                </dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="font-medium text-ink">Keyword cap</dt>
                <dd>{status.data.max_keywords}</dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="font-medium text-ink">Drive keywords</dt>
                <dd>{status.data.include_drive_keywords ? "Included" : "Excluded"}</dd>
              </div>
              {reportData && (
                <div className="flex gap-1.5">
                  <dt className="font-medium text-ink">Read</dt>
                  <dd>{formatDateTime(reportData.generated_at)}</dd>
                </div>
              )}
            </dl>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <StatusChip
              variant={
                reportData && !report.error ? "success" : ready ? "info" : "warning"
              }
            >
              {!enabled
                ? "Disabled"
                : !configured
                  ? "No API key"
                  : !approved
                    ? "Approval required"
                    : reportData && !report.error
                      ? "Connected"
                      : "Configured"}
            </StatusChip>
            {isAdmin && (
              <Button
                variant="secondary"
                size="sm"
                onClick={onRefresh}
                loading={refreshing}
                disabled={!ready}
              >
                <Icon name="retry" className="h-4 w-4" />
                Refresh
              </Button>
            )}
          </div>
        </div>

        {refreshError && (
          <p
            role="alert"
            className="border-t border-line-soft px-5 py-3 text-sm font-medium text-danger"
          >
            {refreshError}
          </p>
        )}

        {!enabled && (
          <p className="border-t border-line-soft px-5 py-4 text-sm leading-6 text-muted">
            The Ahrefs source is turned off. Enable it under Settings → Source status once the API
            key and unit budget are in place.
          </p>
        )}

        {enabled && !configured && (
          <p className="border-t border-line-soft px-5 py-4 text-sm leading-6 text-muted">
            No Ahrefs API key is configured. Add one in the backend environment before this report
            can read data.
          </p>
        )}

        {enabled && configured && !approved && (
          <p className="border-t border-line-soft px-5 py-4 text-sm leading-6 text-muted">
            Ahrefs still needs recorded mirror approval. Set AHREFS_MIRROR_APPROVED=true in the
            backend environment before this report can read data.
          </p>
        )}
      </section>

      {ready && report.error && (
        <section className="panel px-5 py-6" aria-live="polite">
          <p role="alert" className="text-sm font-medium text-danger">
            {errorMessage(report.error)}
          </p>
          <p className="mt-2 text-sm leading-6 text-muted">
            The page will fill in once the key can read Ahrefs data endpoints. No partial rows
            are shown because a report with missing metrics would be misleading.
          </p>
          <Button variant="secondary" size="sm" className="mt-3" onClick={() => void report.mutate()}>
            <Icon name="retry" className="h-4 w-4" />
            Try again
          </Button>
        </section>
      )}

      {ready && report.isLoading && !reportData && (
        <div className="panel flex flex-col items-center gap-3 px-5 py-12 text-center">
          <Spinner size="lg" />
          <p className="text-sm text-muted">
            Reading Ahrefs SERP Overview and keyword metrics. The first load can take a few seconds.
          </p>
        </div>
      )}

      {ready && reportData && summary && !report.error && (
        <>
          <div className="metric-grid">
            <div className="metric-tile">
              <p className="metric-label">Keyword runs</p>
              <p className="metric-value">{formatNumber(summary.keywords)}</p>
              <p className="mt-1 text-xs text-muted">
                {formatNumber(summary.domain_keywords)} from domains,{" "}
                {formatNumber(summary.drive_keywords)} from Drive
              </p>
            </div>
            <div className="metric-tile">
              <p className="metric-label">SERP results</p>
              <p className="metric-value">{formatNumber(summary.serp_results)}</p>
              <p className="mt-1 text-xs text-muted">
                Across {formatNumber(summary.tracked_domains)} tracked domains
              </p>
            </div>
            <div className="metric-tile">
              <p className="metric-label">AI Overviews (sampled)</p>
              <p className="metric-value">{formatNumber(summary.ai_overviews)}</p>
              <p className="mt-1 text-xs text-muted">
                {overviewShare} · Ahrefs SERP samples, {(reportData.country ?? "").toUpperCase() || "location not recorded"}, device not recorded
              </p>
            </div>
            <div className="metric-tile">
              <p className="metric-label">Avg difficulty (est.)</p>
              <p className="metric-value">{formatDecimal(summary.avg_difficulty)}</p>
              <p className="mt-1 text-xs text-muted">
                Total volume {formatNumber(summary.total_volume)} (est.)
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-muted">
            <span>
              Latest SERP update: <span className="text-ink">{formatDay(summary.latest_serp_date)}</span>
            </span>
            <span>
              Ahrefs units this read: <span className="text-ink">{formatNumber(summary.units_spent)}</span>
            </span>
            {summary.errors > 0 && (
              <span className="text-warning">
                {formatNumber(summary.errors)} keyword{summary.errors === 1 ? "" : "s"} returned no SERP
                rows
              </span>
            )}
          </div>

          {reportData.errors.length > 0 && (
            <section className="panel px-5 py-4" aria-labelledby="ahrefs-partial-heading">
              <h2 id="ahrefs-partial-heading" className="text-sm font-semibold text-ink">
                Partial results
              </h2>
              <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm leading-6 text-muted">
                {reportData.errors.map((item) => (
                  <li key={`${item.source}-${item.error}`} className="break-words">
                    <span className="font-medium text-ink">{item.source}:</span> {item.error}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {reportData.runs.length === 0 ? (
            <section className="panel px-5 py-10 text-center">
              <p className="text-sm font-medium text-ink">No keywords found</p>
              <p className="mt-1 text-sm text-muted">
                Add domains to AHREFS_DOMAINS or enable the SERP Drive source to build the keyword
                set.
              </p>
            </section>
          ) : (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.4fr)] lg:items-start">
              <section
                className="panel flex max-h-[60vh] min-w-0 flex-col lg:sticky lg:top-20 lg:max-h-[calc(100vh-7rem)]"
                aria-labelledby="ahrefs-runs-heading"
              >
                <div className="border-b border-line-soft px-5 py-4">
                  <div className="flex items-baseline justify-between gap-3">
                    <h2 id="ahrefs-runs-heading" className="text-sm font-semibold text-ink">
                      Keywords
                    </h2>
                    <span className="text-xs text-muted">{runs.length} total</span>
                  </div>
                  <p className="mt-1 text-xs leading-5 text-muted">
                    Organic keywords for the tracked domains, merged with Drive SERP keywords.
                  </p>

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
                        <label htmlFor="ahrefs-source-filter" className="field-label">
                          Source
                        </label>
                        <select
                          id="ahrefs-source-filter"
                          value={source}
                          onChange={(event) => setSource(event.target.value)}
                          className="h-11 w-full rounded-chip border border-line bg-raised px-3 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                        >
                          <option value="all">All sources</option>
                          <option value="domain">Domain organic</option>
                          <option value="drive">Drive SERP</option>
                          <option value="explicit">Configured list</option>
                        </select>
                      </div>
                      <div>
                        <label htmlFor="ahrefs-sort" className="field-label">
                          Sort
                        </label>
                        <select
                          id="ahrefs-sort"
                          value={sort}
                          onChange={(event) => setSort(event.target.value as SortKey)}
                          className="h-11 w-full rounded-chip border border-line bg-raised px-3 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                        >
                          <option value="volume">Highest volume</option>
                          <option value="difficulty">Easiest first</option>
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
                      {filtered.map((run) => {
                        const active = run.run_id === selected?.run_id;
                        return (
                          <li key={run.run_id} className="border-b border-line-soft last:border-0">
                            <button
                              type="button"
                              onClick={() => setSelectedId(run.run_id)}
                              aria-current={active ? "true" : undefined}
                              className={`flex w-full min-w-0 flex-col gap-2 px-5 py-3 text-left transition-colors duration-150 hover:bg-raised focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent motion-reduce:transition-none ${
                                active ? "bg-raised" : "bg-surface"
                              }`}
                            >
                              <span className="flex items-start justify-between gap-3">
                                <span className="min-w-0 break-words text-sm font-medium text-ink">
                                  {run.keyword}
                                </span>
                                <span className="shrink-0 text-xs tabular-nums text-muted">
                                  {formatNumber(run.metrics.volume)} vol (est.)
                                </span>
                              </span>
                              <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                                <Badge variant={difficultyVariant(run.metrics.difficulty)}>
                                  KD {formatNumber(run.metrics.difficulty)} (est.)
                                </Badge>
                                <StatusChip variant={run.serp.ai_overview.present ? "info" : "neutral"}>
                                  {run.serp.ai_overview.present ? "AI Overview (sampled)" : "No AI Overview (sampled)"}
                                </StatusChip>
                                {run.metrics.best_position !== null && (
                                  <StatusChip variant="neutral">
                                    Best #{formatNumber(run.metrics.best_position)} (est.)
                                  </StatusChip>
                                )}
                                {run.error && <StatusChip variant="warning">No SERP rows</StatusChip>}
                              </span>
                              <span className="text-xs text-muted">
                                {run.sources.map(sourceLabel).join(" · ")}
                              </span>
                            </button>
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </div>
              </section>

              <AhrefsRunDetail run={selected} country={reportData.country} />
            </div>
          )}

          <p className="text-xs leading-5 text-muted">{reportData.estimate_note}</p>
        </>
      )}
    </div>
  );
}
