"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { useRunComparison, type RunComparisonData } from "@/lib/hooks/useAnalysis";
import type { AnalysisRun } from "@/types/analysis";

function formatDate(value: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? "—" : d.toLocaleDateString();
}

function Delta({ value }: { value: number }) {
  if (value === 0) return <span className="text-muted">—</span>;
  const cls = value > 0 ? "text-success" : "text-danger";
  return <span className={`font-medium ${cls}`}>{value > 0 ? "+" : ""}{value}</span>;
}

function ComparisonContent({ data }: { data: RunComparisonData }) {
  return (
    <div className="space-y-5">
      {/* Summary delta */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {(["keyword_count", "high_revenue_count", "near_page1_count", "requires_review_count"] as const).map((key) => {
          const labels: Record<string, string> = {
            keyword_count: "Keywords",
            high_revenue_count: "High revenue",
            near_page1_count: "Near page 1",
            requires_review_count: "Needs review",
          };
          return (
            <div key={key} className="rounded-card border border-line-soft bg-canvas px-4 py-3">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">{labels[key]}</p>
              <div className="mt-1 flex items-baseline gap-3">
                <span className="text-sm text-muted">{data.run_a[key]}</span>
                <span className="text-muted">→</span>
                <span className="text-sm font-semibold text-ink">{data.run_b[key]}</span>
                <Delta value={data.delta[key]} />
              </div>
            </div>
          );
        })}
      </div>

      {/* Signal changes */}
      {data.signal_changes.length > 0 && (
        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wide text-muted">
            Revenue signal changes ({data.signal_changes.length})
          </h4>
          <div className="mt-2 overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-line-soft text-left text-xs uppercase tracking-wide text-muted">
                  <th scope="col" className="px-3 py-2 font-medium">Keyword</th>
                  <th scope="col" className="px-3 py-2 font-medium">Domain</th>
                  <th scope="col" className="px-3 py-2 font-medium">Old signal</th>
                  <th scope="col" className="px-3 py-2 font-medium">New signal</th>
                  <th scope="col" className="px-3 py-2 font-medium">Score Δ</th>
                </tr>
              </thead>
              <tbody>
                {data.signal_changes.map((c) => (
                  <tr key={`${c.keyword}-${c.domain}`} className="border-b border-line-soft/60">
                    <td className="px-3 py-2 font-medium text-ink">{c.keyword}</td>
                    <td className="px-3 py-2 text-xs text-muted">{c.domain}</td>
                    <td className="px-3 py-2">
                      <Badge variant="default">{c.old_signal}</Badge>
                    </td>
                    <td className="px-3 py-2">
                      <Badge variant={c.new_signal === "high" ? "success" : c.new_signal === "conflicting" ? "warning" : "default"}>
                        {c.new_signal}
                      </Badge>
                    </td>
                    <td className="px-3 py-2 tabular-nums">
                      <Delta value={Math.round((c.new_score - c.old_score) * 10) / 10} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Added / Removed */}
      <div className="grid gap-4 lg:grid-cols-2">
        {data.keywords_added.length > 0 && (
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wide text-success">
              Keywords added ({data.keywords_added.length})
            </h4>
            <ul className="mt-2 space-y-1 text-sm">
              {data.keywords_added.map((kw) => (
                <li key={`${kw.keyword}-${kw.domain}`} className="flex items-center justify-between gap-2 rounded bg-raised px-3 py-1.5">
                  <span className="font-medium text-ink">{kw.keyword}</span>
                  <span className="text-xs text-muted">{kw.brand} · {kw.revenue_signal}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        {data.keywords_removed.length > 0 && (
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wide text-danger">
              Keywords removed ({data.keywords_removed.length})
            </h4>
            <ul className="mt-2 space-y-1 text-sm">
              {data.keywords_removed.map((kw) => (
                <li key={`${kw.keyword}-${kw.domain}`} className="flex items-center justify-between gap-2 rounded bg-raised px-3 py-1.5">
                  <span className="font-medium text-ink line-through">{kw.keyword}</span>
                  <span className="text-xs text-muted">{kw.brand} · {kw.revenue_signal}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {data.signal_changes.length === 0 && data.keywords_added.length === 0 && data.keywords_removed.length === 0 && (
        <p className="text-sm text-muted">No differences found between these runs.</p>
      )}
    </div>
  );
}

export function AnalysisRunComparison({ runs }: { runs: AnalysisRun[] }) {
  const [runA, setRunA] = useState<string>("");
  const [runB, setRunB] = useState<string>("");
  const [active, setActive] = useState(false);

  const { data, error, isLoading } = useRunComparison(
    active ? runA : null,
    active ? runB : null
  );

  if (runs.length < 2) {
    return (
      <p className="text-sm text-muted">
        At least two completed runs are needed to compare. Run another analysis to enable this.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="text-sm">
          <span className="mb-1.5 block font-medium text-ink">Run A (older)</span>
          <select
            value={runA}
            onChange={(e) => { setRunA(e.target.value); setActive(false); }}
            className="min-h-11 rounded-chip border border-line bg-canvas px-3 text-sm text-ink focus:border-accent"
          >
            <option value="">Select run</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>{formatDate(r.started_at)} · {r.status}</option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          <span className="mb-1.5 block font-medium text-ink">Run B (newer)</span>
          <select
            value={runB}
            onChange={(e) => { setRunB(e.target.value); setActive(false); }}
            className="min-h-11 rounded-chip border border-line bg-canvas px-3 text-sm text-ink focus:border-accent"
          >
            <option value="">Select run</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>{formatDate(r.started_at)} · {r.status}</option>
            ))}
          </select>
        </label>
        <Button
          onClick={() => setActive(true)}
          disabled={!runA || !runB || runA === runB}
          loading={isLoading}
        >
          Compare
        </Button>
      </div>

      {error && (
        <p role="alert" className="text-sm font-medium text-danger">
          {error instanceof Error ? error.message : "Comparison failed."}
        </p>
      )}

      {isLoading && <div className="flex justify-center py-8"><Spinner /></div>}

      {data && !isLoading && <ComparisonContent data={data} />}
    </div>
  );
}
