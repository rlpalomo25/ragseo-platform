"use client";

import { useEffect, useState } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { StatusChip } from "@/components/ui/StatusChip";
import { Tabs } from "@/components/ui/Tabs";
import { useAuth } from "@/lib/hooks/useAuth";
import {
  exportAnalysisCsv,
  startAnalysisRun,
  useAnalysisKeywords,
  useAnalysisRun,
  useAnalysisRuns,
  useAnalysisStats,
  useAnalystReport,
  type KeywordFilters,
} from "@/lib/hooks/useAnalysis";

import { AnalysisCharts } from "./AnalysisCharts";
import { AnalysisContextForm } from "./AnalysisContextForm";
import { AnalysisCoveragePanel } from "./AnalysisCoveragePanel";
import { AnalysisKeywordDetail } from "./AnalysisKeywordDetail";
import { AnalysisKeywordTable } from "./AnalysisKeywordTable";
import { AnalysisRunComparison } from "./AnalysisRunComparison";
import { AnalysisIntelPack } from "./AnalysisIntelPack";
import { AnalysisRouterDecision } from "./AnalysisRouterDecision";
import { AnalysisStrategicDirectives } from "./AnalysisStrategicDirectives";
import { AnalysisExecutionPlans } from "./AnalysisExecutionPlans";

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "The analysis could not be loaded.";
}

function formatDate(value: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function duration(start: string | null, end: string | null): string {
  if (!start || !end) return "";
  const ms = new Date(end).getTime() - new Date(start).getTime();
  if (Number.isNaN(ms) || ms < 0) return "";
  if (ms < 60_000) return `${Math.round(ms / 1000)}s`;
  return `${Math.round(ms / 60_000)}m ${Math.round((ms % 60_000) / 1000)}s`;
}

function SummaryTiles({ run }: { run: { keyword_count: number; high_revenue_count: number; near_page1_count: number; requires_review_count: number } | undefined }) {
  const tiles = [
    { label: "Keywords analysed", value: run?.keyword_count ?? 0 },
    { label: "High revenue", value: run?.high_revenue_count ?? 0 },
    { label: "Near page 1", value: run?.near_page1_count ?? 0 },
    { label: "Needs review", value: run?.requires_review_count ?? 0 },
  ];
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {tiles.map((tile) => (
        <div key={tile.label} className="panel px-4 py-4">
          <p className="text-xs font-medium uppercase tracking-wide text-muted">{tile.label}</p>
          <p className="mt-1 text-2xl font-semibold text-ink">{tile.value.toLocaleString()}</p>
        </div>
      ))}
    </div>
  );
}

function AnalystSummaryPanel({
  run,
  runId,
}: {
  run: ReturnType<typeof useAnalysisRun>["data"];
  runId: string | null;
}) {
  const report = useAnalystReport(runId);
  if (!run) return null;
  return (
    <section className="panel border-l-4 border-accent px-5 py-5" aria-labelledby="analyst-summary-heading">
      <h2 id="analyst-summary-heading" className="text-sm font-semibold text-accent">
        Analyst bot report
      </h2>
      {report.isLoading && !report.data ? (
        <div className="mt-3 flex justify-center py-5"><Spinner /></div>
      ) : report.error ? (
        <p role="alert" className="mt-2 text-sm text-danger">
          Analyst report could not be loaded.
        </p>
      ) : report.data ? (
        <>
          <div className="mt-2 flex items-center gap-2 text-xs text-muted">
            <span className={`rounded-full px-2 py-1 font-semibold ${
              report.data.status === "complete"
                ? "bg-success/10 text-success"
                : "bg-warning/10 text-warning"
            }`}>
              {report.data.status === "complete" ? "Complete" : "Partial"}
            </span>
            <span>{report.data.analyst_keywords} of {report.data.total_keywords} keywords enriched</span>
          </div>
          <label htmlFor="analyst-report-text" className="sr-only">Analyst report</label>
          <textarea
            id="analyst-report-text"
            readOnly
            value={report.data.text}
            rows={14}
            className="mt-3 block w-full resize-y rounded-card border border-line bg-canvas px-3 py-3 text-sm leading-6 text-ink"
          />
        </>
      ) : null}
    </section>
  );
}

function OverviewTab({ runId, run }: { runId: string | null; run: ReturnType<typeof useAnalysisRun>["data"] }) {
  const stats = useAnalysisStats(runId);

  return (
    <div className="space-y-6">
      <SummaryTiles run={run ?? undefined} />
      <AnalystSummaryPanel run={run ?? undefined} runId={runId} />
      {stats.data && <AnalysisCharts stats={stats.data} />}
      {stats.isLoading && !stats.data && (
        <div className="flex justify-center py-8"><Spinner /></div>
      )}
      <AnalysisCoveragePanel run={run ?? undefined} />
    </div>
  );
}

function KeywordsTab({ runId, stats }: { runId: string | null; stats: ReturnType<typeof useAnalysisStats>["data"] }) {
  const [filters, setFilters] = useState<KeywordFilters>({});
  const [selected, setSelected] = useState<{ keyword: string; domain: string } | null>(null);
  const keywords = useAnalysisKeywords(runId, filters);

  const domains = stats?.domain_breakdown.map((d) => d.domain) ?? [];
  const flagOptions = Object.keys(stats?.flag_counts ?? {});

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,420px)]">
      <AnalysisKeywordTable
        keywords={keywords.data?.keywords ?? []}
        total={keywords.data?.total ?? 0}
        isLoading={keywords.isLoading && !keywords.data}
        error={keywords.error}
        filters={filters}
        onFiltersChange={setFilters}
        onSelect={setSelected}
        selected={selected}
        domains={domains}
        flagOptions={flagOptions}
      />
      <AnalysisKeywordDetail runId={runId} selected={selected} />
    </div>
  );
}

export function AnalysisReport() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const searchParams = useSearchParams();
  const router = useRouter();

  const runs = useAnalysisRuns();
  const [runId, setRunId] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    const requestedRun = searchParams.get("run");
    if (requestedRun && runs.data?.runs.some((item) => item.id === requestedRun)) {
      setRunId(requestedRun);
      return;
    }
    if (!runId && runs.data?.runs?.length) {
      setRunId(runs.data.runs[0].id);
    }
  }, [runs.data, runId, searchParams]);

  const run = useAnalysisRun(runId);
  const stats = useAnalysisStats(runId);

  const onStart = async () => {
    setStartError(null);
    setStarting(true);
    try {
      await startAnalysisRun();
      await runs.mutate();
    } catch (error) {
      setStartError(errorMessage(error));
    } finally {
      setStarting(false);
    }
  };

  const onExport = async () => {
    if (!runId) return;
    setExporting(true);
    try {
      await exportAnalysisCsv(runId);
    } catch {
      // silent — the browser will show a download error naturally
    } finally {
      setExporting(false);
    }
  };

  if (runs.isLoading && !runs.data) {
    return (
      <div className="flex justify-center py-12">
        <Spinner size="lg" />
      </div>
    );
  }

  if (runs.error) {
    return (
      <p role="alert" className="text-sm font-medium text-danger">
        {errorMessage(runs.error)}
      </p>
    );
  }

  const runList = runs.data?.runs ?? [];
  const activeRun = runList.find((item) => item.id === runId) ?? runList[0] ?? null;

  return (
    <div className="space-y-6">
      {/* Run header */}
      <section className="panel px-5 py-5" aria-labelledby="analysis-run-heading">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 id="analysis-run-heading" className="text-sm font-semibold text-ink">
              Latest run
            </h2>
            {activeRun ? (
              <>
                <p className="mt-1 text-sm text-muted">
                  {activeRun.summary ?? "Run in progress."} · Started {formatDate(activeRun.started_at)} by{" "}
                  {activeRun.started_by}
                  {activeRun.completed_at && activeRun.started_at && (
                    <span className="ml-1 text-xs text-muted">
                      ({duration(activeRun.started_at, activeRun.completed_at)})
                    </span>
                  )}
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <StatusChip
                    variant={
                      activeRun.status === "completed"
                        ? "success"
                        : activeRun.status === "failed"
                          ? "danger"
                          : "info"
                    }
                  >
                    {activeRun.status}
                  </StatusChip>
                  {activeRun.error_message && (
                    <span role="alert" className="text-xs font-medium text-danger">
                      {activeRun.error_message}
                    </span>
                  )}
                </div>
              </>
            ) : (
              <p className="mt-1 text-sm text-muted">
                No analysis has run yet. Start one to collect data from every source.
              </p>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {runList.length > 0 && (
              <label className="text-xs text-muted">
                <span className="sr-only">Choose a run</span>
                <select
                   value={runId ?? ""}
                   onChange={(event) => {
                     const nextRun = event.target.value;
                     setRunId(nextRun);
                     router.replace(`/analysis?run=${encodeURIComponent(nextRun)}`);
                   }}
                  className="min-h-11 rounded-chip border border-line bg-canvas px-3 text-sm text-ink focus:border-accent"
                >
                  {runList.map((item) => (
                    <option key={item.id} value={item.id}>
                      {formatDate(item.started_at)} · {item.status}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {activeRun && (
              <Button onClick={onExport} loading={exporting} className="text-xs">
                Export CSV
              </Button>
            )}
            {isAdmin && (
              <Button onClick={onStart} loading={starting}>
                Run analysis
              </Button>
            )}
          </div>
        </div>
        {startError && (
          <p role="alert" className="mt-3 text-sm font-medium text-danger">
            {startError}
          </p>
        )}
      </section>

      {/* Pipeline stages stay visible inside the selected Analysis Run. */}
      {activeRun && (
        <div className="space-y-6">
          <AnalysisIntelPack runId={runId} />
          <AnalysisRouterDecision runId={runId} />
          <AnalysisStrategicDirectives runId={runId} />
          <AnalysisExecutionPlans runId={runId} />
        </div>
      )}

      {activeRun && (
        <Tabs
          label="Analysis detail views"
          items={[
            {
              id: "overview",
              label: "Overview",
              content: <OverviewTab runId={runId} run={run.data ?? activeRun ?? undefined} />,
            },
            {
              id: "keywords",
              label: `Keywords (${activeRun.keyword_count.toLocaleString()})`,
              content: <KeywordsTab runId={runId} stats={stats.data} />,
            },
            {
              id: "compare",
              label: "Compare runs",
              content: <AnalysisRunComparison runs={runList} />,
            },
          ]}
        />
      )}

      <AnalysisContextForm isAdmin={isAdmin} />
    </div>
  );
}
