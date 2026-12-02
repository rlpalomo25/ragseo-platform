"use client";

import { useId, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { Tabs } from "@/components/ui/Tabs";
import {
  refreshGscSitemaps,
  refreshGscTopPages,
  useGscSitemaps,
  useGscTopPagesIndex,
} from "@/lib/hooks/useGsc";
import type { GscIndexRow, GscReportRange, GscSitemapEntry } from "@/types/ingest";

const EMPTY = "—";

function text(value: string | null | undefined): string {
  return value && value.trim() ? value : EMPTY;
}

function dateOnly(value: string | null | undefined): string {
  return value ? value.slice(0, 10) : EMPTY;
}

function count(value: number | null | undefined): string {
  return value === null || value === undefined || !Number.isFinite(value) ? EMPTY : value.toLocaleString();
}

/** A total is only shown when every contributing value is known. */
function sumOrNull(values: Array<number | null>): number | null {
  if (values.length === 0 || values.some((value) => value === null || !Number.isFinite(value))) return null;
  const known = values.filter((value): value is number => value !== null);
  return known.reduce((total, value) => total + value, 0);
}

function TopPages({ siteUrl, range }: { siteUrl: string; range: GscReportRange }) {
  const headingId = useId();
  const { data, error, isLoading, mutate } = useGscTopPagesIndex(siteUrl, range);
  const [stateFilter, setStateFilter] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [actionError, setActionError] = useState("");

  const rows = data?.rows ?? [];
  const states = Array.from(new Set(rows.map((row) => row.coverage_state).filter(Boolean) as string[])).sort();
  const shown = stateFilter ? rows.filter((row) => row.coverage_state === stateFilter) : rows;

  const refresh = async () => {
    setRefreshing(true);
    setActionError("");
    try {
      const fresh = await refreshGscTopPages(siteUrl, range);
      await mutate(fresh, { revalidate: false });
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not refresh page indexing data");
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <section aria-labelledby={headingId}>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 id={headingId} className="text-base font-semibold text-ink">Top pages · URL Inspection</h3>
          <p className="mt-1 text-xs text-muted">
            Measured per-URL index state for up to 25 top pages in the selected window.
          </p>
        </div>
        <Button variant="secondary" onClick={refresh} loading={refreshing}>Refresh data</Button>
      </div>

      {actionError && <p role="alert" className="mb-3 text-sm font-medium text-danger">{actionError}</p>}
      {error && (
        <p role="alert" className="mb-3 text-sm font-medium text-danger">
          {error instanceof Error ? error.message : "Could not load page indexing data."}
        </p>
      )}
      {isLoading && !data && <Spinner />}

      {data && (
        <>
          <dl className="metric-grid mb-4">
            <div className="metric-tile">
              <dt className="metric-label">Inspected</dt>
              <dd className="metric-value">{count(data.summary.inspected)}</dd>
            </div>
            {Object.entries(data.summary.by_coverage_state).slice(0, 3).map(([state, total]) => (
              <div key={state} className="metric-tile">
                <dt className="metric-label capitalize">{state}</dt>
                <dd className="metric-value">{count(total)}</dd>
              </div>
            ))}
          </dl>

          <div className="toolbar mb-4">
            <label htmlFor="gsc-coverage-filter" className="field-label mb-0">
              Filter by coverage
            </label>
            <select
              id="gsc-coverage-filter"
              value={stateFilter}
              onChange={(event) => setStateFilter(event.target.value)}
              className="h-11 min-w-[240px] rounded-chip border border-line bg-raised px-3 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <option value="">All coverage states</option>
              {states.map((state) => <option key={state} value={state}>{state}</option>)}
            </select>
            <Badge variant="info">URL Inspection API</Badge>
          </div>

          {shown.length === 0 ? (
            <p className="text-sm text-muted">No inspected URLs match this filter.</p>
          ) : (
            <div className="scroll-region overflow-x-auto">
              <table className="data-table min-w-[900px]">
                <caption className="sr-only">
                  URL Inspection results for top pages: coverage state, verdict, canonicals, crawl and indexing details.
                </caption>
                <thead>
                  <tr>
                    <th scope="col">URL</th>
                    <th scope="col">Coverage</th>
                    <th scope="col">Verdict</th>
                    <th scope="col">Last crawl</th>
                    <th scope="col">Canonical</th>
                    <th scope="col">Robots</th>
                    <th scope="col">Sitemaps</th>
                    <th scope="col">Report</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.map((row: GscIndexRow, index) => (
                    <tr key={`${row.url}-${index}`}>
                      <th scope="row" className="max-w-[280px] break-all font-medium text-ink">
                        {text(row.url)}
                      </th>
                      <td className="text-ink">{text(row.coverage_state)}</td>
                      <td className="text-ink">{text(row.verdict)}</td>
                      <td className="tabular-nums text-ink">{dateOnly(row.last_crawl_time)}</td>
                      <td className="text-ink">
                        {row.canonical_match === null
                          ? EMPTY
                          : row.canonical_match
                            ? "Match"
                            : "Mismatch"}
                      </td>
                      <td className="text-ink">{text(row.robots_txt_state)}</td>
                      <td className="tabular-nums text-ink">{count(row.sitemaps?.length)}</td>
                      <td className="text-ink">
                        {row.inspection_result_link ? (
                          <a
                            href={row.inspection_result_link}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="underline decoration-transparent hover:decoration-current focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                          >
                            Open in Search Console
                          </a>
                        ) : EMPTY}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="mt-3 text-xs leading-relaxed text-muted">{data.note}</p>
        </>
      )}
    </section>
  );
}

function Sitemaps({ siteUrl }: { siteUrl: string }) {
  const headingId = useId();
  const { data, error, isLoading, mutate } = useGscSitemaps(siteUrl);
  const [refreshing, setRefreshing] = useState(false);
  const [actionError, setActionError] = useState("");

  const refresh = async () => {
    setRefreshing(true);
    setActionError("");
    try {
      const fresh = await refreshGscSitemaps(siteUrl);
      await mutate(fresh, { revalidate: false });
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not refresh sitemap data");
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <section aria-labelledby={headingId}>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 id={headingId} className="text-base font-semibold text-ink">Sitemaps</h3>
          <p className="mt-1 text-xs text-muted">
            Declared feeds and submitted/indexed counts reported by Google.
          </p>
        </div>
        <Button variant="secondary" onClick={refresh} loading={refreshing}>Refresh data</Button>
      </div>

      {actionError && <p role="alert" className="mb-3 text-sm font-medium text-danger">{actionError}</p>}
      {error && (
        <p role="alert" className="mb-3 text-sm font-medium text-danger">
          {error instanceof Error ? error.message : "Could not load sitemap data."}
        </p>
      )}
      {isLoading && !data && <Spinner />}

      {data && (
        <>
          <dl className="metric-grid mb-4">
            <div className="metric-tile">
              <dt className="metric-label">Sitemaps</dt>
              <dd className="metric-value">{count(data.summary.sitemap_count)}</dd>
            </div>
            <div className="metric-tile">
              <dt className="metric-label">Submitted</dt>
              <dd className="metric-value">{count(data.summary.submitted)}</dd>
            </div>
            <div className="metric-tile">
              <dt className="metric-label">Indexed</dt>
              <dd className="metric-value">{count(data.summary.indexed)}</dd>
            </div>
            <div className="metric-tile">
              <dt className="metric-label">Captured</dt>
              <dd className="mt-1.5 text-sm tabular-nums text-ink">{dateOnly(data.summary.captured_at)}</dd>
            </div>
          </dl>

          {data.sitemaps.length === 0 ? (
            <p className="text-sm text-muted">No sitemaps are declared for this property.</p>
          ) : (
            <div className="scroll-region overflow-x-auto">
              <table className="data-table min-w-[860px]">
                <caption className="sr-only">
                  Sitemap declarations with submitted and indexed counts, warnings and errors.
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Sitemap</th>
                    <th scope="col">Type</th>
                    <th scope="col" className="text-right">Submitted</th>
                    <th scope="col" className="text-right">Indexed</th>
                    <th scope="col" className="text-right">Warnings</th>
                    <th scope="col" className="text-right">Errors</th>
                    <th scope="col">Last downloaded</th>
                  </tr>
                </thead>
                <tbody>
                  {data.sitemaps.map((entry: GscSitemapEntry, index) => {
                    const submitted = sumOrNull(entry.contents.map((item) => item.submitted));
                    const indexed = sumOrNull(entry.contents.map((item) => item.indexed));
                    return (
                      <tr key={`${entry.path}-${index}`}>
                        <th scope="row" className="max-w-[320px] break-all font-medium text-ink">
                          {text(entry.path)}
                        </th>
                        <td className="text-ink">
                          {entry.is_sitemaps_index ? "Index" : text(entry.type)}
                        </td>
                        <td className="text-right tabular-nums text-ink">{count(submitted)}</td>
                        <td className="text-right tabular-nums text-ink">{count(indexed)}</td>
                        <td className="text-right tabular-nums text-ink">{count(entry.warnings)}</td>
                        <td className="text-right tabular-nums text-ink">{count(entry.errors)}</td>
                        <td className="tabular-nums text-ink">{dateOnly(entry.last_downloaded)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
          <p className="mt-3 text-xs leading-relaxed text-muted">{data.note}</p>
        </>
      )}
    </section>
  );
}

/** Page Indexing has two source-scoped views; Core Vitals is deliberately absent. */
export function GscIndexing({ siteUrl, range }: { siteUrl: string; range: GscReportRange }) {
  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-base font-semibold text-ink">Page Indexing</h2>
          <Badge variant="success">Measured</Badge>
          <Badge variant="warning">No Core Vitals key</Badge>
        </div>
      </CardHeader>
      <CardContent>
        <Tabs
          label="Page Indexing views"
          items={[
            { id: "top-pages", label: "Top Pages", content: <TopPages siteUrl={siteUrl} range={range} /> },
            { id: "sitemaps", label: "Sitemaps", content: <Sitemaps siteUrl={siteUrl} /> },
          ]}
        />
      </CardContent>
    </Card>
  );
}
