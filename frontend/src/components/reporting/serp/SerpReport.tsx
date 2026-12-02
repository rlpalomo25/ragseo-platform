"use client";

import { useMemo, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import { StatusChip } from "@/components/ui/StatusChip";
import { useAuth } from "@/lib/hooks/useAuth";
import {
  collectSerpKeywords,
  refreshSerpReport,
  useSerpReport,
  useSerpRun,
  useSerpStatus,
} from "@/lib/hooks/useSerp";
import { SerpRunDetailPanel } from "./SerpRunDetail";
import { SerpRunList } from "./SerpRunList";
import { formatDateTime, formatDay } from "./serpFormat";

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "The Drive folder could not be read.";
}

function number(value: number): string {
  return new Intl.NumberFormat("en-US").format(value);
}

export function SerpReport() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const status = useSerpStatus();
  const enabled = Boolean(status.data?.enabled);
  const report = useSerpReport(enabled);

  const [query, setQuery] = useState("");
  const [date, setDate] = useState("all");
  const [pageType, setPageType] = useState("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);
  const [keywordDraft, setKeywordDraft] = useState("");
  const [collecting, setCollecting] = useState(false);
  const [collectError, setCollectError] = useState<string | null>(null);
  const [collectMessage, setCollectMessage] = useState<string | null>(null);

  const runs = useMemo(() => report.data?.runs ?? [], [report.data?.runs]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return runs.filter((run) => {
      if (
        needle &&
        !run.keyword.toLowerCase().includes(needle) &&
        !run.folder.toLowerCase().includes(needle)
      ) {
        return false;
      }
      if (date !== "all" && run.analysis_date !== date) return false;
      if (pageType !== "all" && run.page_type.primary_type !== pageType) return false;
      return true;
    });
  }, [runs, query, date, pageType]);

  const selected = useMemo(
    () =>
      filtered.find((run) => run.run_id === selectedId) ??
      filtered.find((run) => run.parse_status === "parsed") ??
      filtered[0] ??
      null,
    [filtered, selectedId]
  );
  const detail = useSerpRun(selected?.run_id ?? null);

  const resetFilters = () => {
    setQuery("");
    setDate("all");
    setPageType("all");
  };

  const onRefresh = async () => {
    setRefreshError(null);
    setRefreshing(true);
    try {
      const next = await refreshSerpReport();
      await report.mutate(next, { revalidate: false });
      if (selected?.run_id) {
        await detail.mutate();
      }
    } catch (error) {
      setRefreshError(errorMessage(error));
    } finally {
      setRefreshing(false);
    }
  };

  const onCollect = async () => {
    const keywords = keywordDraft
      .split(/[\n,]+/)
      .map((value) => value.trim())
      .filter(Boolean);
    if (keywords.length === 0) {
      setCollectError("Enter at least one keyword before sending.");
      setCollectMessage(null);
      return;
    }
    setCollectError(null);
    setCollecting(true);
    try {
      const result = await collectSerpKeywords(keywords);
      setCollectMessage(
        `Sent ${result.keywords.length} keyword${result.keywords.length === 1 ? "" : "s"} to the SERP collection webhook.`
      );
      setKeywordDraft("");
    } catch (error) {
      setCollectError(errorMessage(error));
    } finally {
      setCollecting(false);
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
    summary && summary.runs > 0
      ? `${Math.round((summary.ai_overviews / summary.runs) * 100)}% of runs`
      : "No runs yet";

  return (
    <div className="space-y-5">
      <section className="panel" aria-labelledby="serp-source-heading">
        <div className="flex flex-wrap items-start justify-between gap-4 px-5 py-4">
          <div className="min-w-0">
            <h2 id="serp-source-heading" className="text-sm font-semibold text-ink">
              Google Drive source
            </h2>
            <p className="mt-1 text-xs leading-5 text-muted">
              Read-only from{" "}
              {status.data.folder_url ? (
                <a
                  href={status.data.folder_url}
                  target="_blank"
                  rel="noreferrer"
                  className="underline decoration-line-soft underline-offset-4 hover:decoration-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  {reportData?.folder.name ?? "the shared SERP folder"}
                  <Icon name="external" className="ml-1 inline h-3 w-3" />
                  <span className="sr-only"> (opens in a new tab)</span>
                </a>
              ) : (
                "the shared SERP folder"
              )}
              {reportData && <> · Read {formatDateTime(reportData.generated_at)}</>}
            </p>
            {summary && (
              <p className="mt-1 text-xs text-muted">
                {number(summary.files)} files across {number(summary.keywords)} keywords. Latest
                run {formatDay(summary.latest_date)}.
              </p>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <StatusChip variant={enabled ? "success" : "neutral"}>
              {enabled ? "Connected" : "Disabled"}
            </StatusChip>
            {isAdmin && (
              <Button
                variant="secondary"
                size="sm"
                onClick={onRefresh}
                loading={refreshing}
                disabled={!enabled}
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
            The SERP source is turned off. Enable it under Settings → Source status once Drive
            access is granted.
          </p>
        )}

        {isAdmin && (
          <form
            className="border-t border-line-soft px-5 py-4"
            onSubmit={(event) => {
              event.preventDefault();
              void onCollect();
            }}
          >
            <Input
              id="serp-collect-keywords"
              label="SERP keywords"
              placeholder="gutter guards, micro mesh gutter guard"
              value={keywordDraft}
              onChange={(event) => setKeywordDraft(event.target.value)}
              autoComplete="off"
            />
            <p className="mt-2 text-xs leading-5 text-muted">
              Send these keywords to the n8n SERP data-collection webhook.
            </p>
            <div className="mt-3">
              <Button type="submit" variant="secondary" size="sm" loading={collecting}>
                Send to n8n
              </Button>
            </div>
            {collectError && (
              <p role="alert" className="mt-3 text-sm font-medium text-danger">
                {collectError}
              </p>
            )}
            {collectMessage && (
              <p className="mt-3 text-sm font-medium text-ink">{collectMessage}</p>
            )}
          </form>
        )}
      </section>

      {enabled && report.error && (
        <section className="panel px-5 py-6">
          <p role="alert" className="text-sm font-medium text-danger">
            {errorMessage(report.error)}
          </p>
          <Button variant="secondary" size="sm" className="mt-3" onClick={() => void report.mutate()}>
            <Icon name="retry" className="h-4 w-4" />
            Try again
          </Button>
        </section>
      )}

      {enabled && report.isLoading && !reportData && (
        <div className="panel flex flex-col items-center gap-3 px-5 py-12 text-center">
          <Spinner size="lg" />
          <p className="text-sm text-muted">
            Reading the shared Drive folder. The first load can take a few seconds.
          </p>
        </div>
      )}

      {enabled && reportData && summary && !report.error && (
        <>
          <div className="metric-grid">
            <div className="metric-tile">
              <p className="metric-label">Keyword runs</p>
              <p className="metric-value">{number(summary.runs)}</p>
              <p className="mt-1 text-xs text-muted">
                {number(summary.keywords)} unique keywords
              </p>
            </div>
            <div className="metric-tile">
              <p className="metric-label">Structured analyses</p>
              <p className="metric-value">{number(summary.analyses)}</p>
              <p className="mt-1 text-xs text-muted">
                {number(summary.runs - summary.analyses)} runs have no usable analysis
              </p>
            </div>
            <div className="metric-tile">
              <p className="metric-label">AI Overviews</p>
              <p className="metric-value">{number(summary.ai_overviews)}</p>
              <p className="mt-1 text-xs text-muted">{overviewShare}</p>
            </div>
            <div className="metric-tile">
              <p className="metric-label">Needs review</p>
              <p className="metric-value">{number(summary.needs_review)}</p>
              <p className="mt-1 text-xs text-muted">
                {number(summary.unparsed + summary.empty)} unreadable or empty
              </p>
            </div>
          </div>

          {reportData.runs.length === 0 ? (
            <section className="panel px-5 py-10 text-center">
              <p className="text-sm font-medium text-ink">No keyword runs found</p>
              <p className="mt-1 text-sm text-muted">
                The shared folder is connected, but it does not contain any SERP exports yet.
              </p>
            </section>
          ) : (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.35fr)] lg:items-start">
              <SerpRunList
                runs={filtered}
                total={runs.length}
                dates={reportData.dates}
                pageTypes={reportData.page_types}
                query={query}
                onQueryChange={setQuery}
                date={date}
                onDateChange={setDate}
                pageType={pageType}
                onPageTypeChange={setPageType}
                selectedId={selected?.run_id ?? null}
                onSelect={setSelectedId}
                onReset={resetFilters}
              />
              <SerpRunDetailPanel
                summary={selected}
                detail={detail.data}
                error={detail.error}
                isLoading={detail.isLoading}
                onRetry={() => void detail.mutate()}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
}
