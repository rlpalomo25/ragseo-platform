"use client";

import { StatusChip } from "@/components/ui/StatusChip";
import { distinctWindows, formatPeriod } from "@/lib/reportingPeriod";
import type { AnalysisRunDetail, SourceCoverage } from "@/types/analysis";

const STATUS_VARIANT: Record<SourceCoverage["status"], "success" | "warning" | "danger" | "neutral"> = {
  ok: "success",
  empty: "neutral",
  disabled: "neutral",
  blocked: "warning",
  error: "danger",
};

function coverageEntries(run: AnalysisRunDetail | undefined): Array<{ key: string; source: string; domain: string; coverage: SourceCoverage }> {
  if (!run?.source_coverage) return [];
  return Object.entries(run.source_coverage)
    .map(([key, coverage]) => {
      const [source, domain] = key.split(":");
      return { key, source, domain, coverage };
    })
    .sort((a, b) => a.source.localeCompare(b.source) || a.domain.localeCompare(b.domain));
}

export function AnalysisCoveragePanel({ run }: { run: AnalysisRunDetail | undefined }) {
  const entries = coverageEntries(run);
  if (!entries.length) return null;

  const okCount = entries.filter((e) => e.coverage.status === "ok").length;
  const okEntries = entries.filter((e) => e.coverage.status === "ok");
  const windows = distinctWindows(okEntries.map((e) => e.coverage));
  const undated = Array.from(
    new Set(okEntries.filter((e) => !e.coverage.period_start || !e.coverage.period_end).map((e) => e.source))
  ).sort();

  return (
    <section className="panel px-5 py-5" aria-labelledby="analysis-coverage-heading">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="analysis-coverage-heading" className="text-sm font-semibold text-ink">
          Source coverage
        </h2>
        <span className="text-xs text-muted">
          {okCount} of {entries.length} source–domain pairs returned data
        </span>
      </div>
      <p className="mt-1 text-xs leading-5 text-muted">
        Every source reports whether it had data. Missing sources lower confidence; nothing is guessed.
      </p>
      {windows.length > 1 && (
        <p className="mt-2 text-xs leading-5 text-warning" role="note">
          Sources cover {windows.length} different date windows. Numbers from different sources were
          not collected over the same days, so do not compare them as if they were synchronised.
        </p>
      )}
      {undated.length > 0 && (
        <p className="mt-1 text-xs leading-5 text-muted">
          Exact dates not recorded for: {undated.join(", ")}.
        </p>
      )}
      <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
        {entries.map(({ key, source, domain, coverage }) => (
          <div key={key} className="rounded-card border border-line-soft bg-canvas px-3 py-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-ink">{source}</span>
              <StatusChip variant={STATUS_VARIANT[coverage.status]}>{coverage.status}</StatusChip>
            </div>
            <p className="mt-1 text-xs text-muted">{domain}</p>
            {coverage.status === "ok" && (
              <p className="mt-1 text-xs font-medium text-ink">{formatPeriod(coverage)}</p>
            )}
            <p className="mt-1 text-xs leading-5 text-muted">
              {coverage.period ? `${coverage.period} · ` : ""}
              {coverage.status === "ok" ? `${coverage.count} rows · ` : ""}
              {coverage.note}
            </p>
            {coverage.totals && Object.keys(coverage.totals).length > 0 && (
              <p className="mt-1 text-xs text-ink">
                {Object.entries(coverage.totals).map(([k, v]) => `${k}: ${v.toLocaleString()}`).join(" · ")}
              </p>
            )}
            {coverage.error && <p className="mt-1 text-xs font-medium text-danger">{coverage.error}</p>}
          </div>
        ))}
      </div>
    </section>
  );
}
