"use client";

import Link from "next/link";
import { useState, useCallback } from "react";
import { Spinner } from "@/components/ui/Spinner";
import { Button } from "@/components/ui/Button";
import { StatusChip, type ChipVariant } from "@/components/ui/StatusChip";
import { Icon } from "@/components/ui/Icon";
import { ProgressRail } from "@/components/ui/ProgressRail";
import { useStats } from "@/lib/hooks/useStats";
import { useJobs, jobAction } from "@/lib/hooks/useJobs";
import type { StatsResponse } from "@/types/stats";
import type { JobSummary } from "@/types/job";

const STATUS_LABELS: Record<string, string> = {
  running: "Running",
  awaiting_approval: "Awaiting review",
  approved: "Approved",
  failed: "Failed",
  cancelled: "Cancelled",
  abandoned: "Abandoned",
};

const DOC_TYPE_LABELS: Record<string, string> = {
  doctrine: "Doctrine", agent: "Agents", playbook: "Playbooks", brand_module: "Brand",
  schema: "Schema", system: "System", sop: "SOP", misc: "Other",
};

function chipVariant(status: string): ChipVariant {
  switch (status) {
    case "approved": return "success";
    case "awaiting_approval": return "warning";
    case "running": return "info";
    case "failed": return "danger";
    default: return "neutral";
  }
}

function healthVariant(health: StatsResponse["system"]["health"]): ChipVariant {
  return health === "healthy" ? "success" : health === "warning" ? "warning" : "danger";
}

function healthCopy(health: StatsResponse["system"]["health"]): string {
  if (health === "healthy") return "All pipeline stages responding.";
  if (health === "degraded") return "Pipeline degraded — check failed stages and agent latency.";
  return "Embedding coverage is incomplete — some doctrine retrieves less effectively.";
}

export function DashboardContent() {
  const { data, isLoading, error } = useStats();

  if (isLoading) return <div className="flex justify-center py-16"><Spinner size="lg" /></div>;
  if (error || !data) {
    return (
      <p className="panel px-5 py-8 text-center text-sm text-danger" role="alert">
        Failed to load dashboard statistics.
      </p>
    );
  }

  return (
    <div className="space-y-10">
      <OverviewBand data={data} />
      <RecentJobsGrid />
      <div className="grid gap-10 lg:grid-cols-2">
        <SeriesBreakdown data={data} />
        <JobBreakdown data={data} />
      </div>
    </div>
  );
}

function OverviewBand({ data }: { data: StatsResponse }) {
  const { system } = data;
  const c = data.chunks;
  const awaiting = data.jobs.by_status["awaiting_approval"] ?? 0;
  const pct = Math.round(c.coverage * 100);

  return (
    <section aria-labelledby="overview-heading">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line-soft pb-4">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <h2 id="overview-heading" className="sr-only">System overview</h2>
          <StatusChip variant={healthVariant(system.health)}>{system.health}</StatusChip>
          <p className="text-sm text-muted">{healthCopy(system.health)}</p>
        </div>
        <dl className="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs">
          <div className="flex gap-1.5"><dt className="text-muted">Active users</dt><dd className="font-mono text-ink">{system.active_users}</dd></div>
          <div className="flex gap-1.5"><dt className="text-muted">Queued</dt><dd className="font-mono text-ink">{system.queued_jobs}</dd></div>
          <div className="flex gap-1.5"><dt className="text-muted">Avg latency</dt><dd className="font-mono text-ink">{formatLatency(system.avg_latency_seconds)}</dd></div>
        </dl>
      </div>

      <dl className="metric-grid mt-5">
        <div className="metric-tile">
          <dt className="metric-label">Documents</dt>
          <dd className="metric-value font-mono">{data.documents.active}</dd>
          <p className="mt-1.5 text-xs text-muted">{data.documents.total} total · {data.documents.by_status.active ?? 0} active status</p>
        </div>
        <div className="metric-tile">
          <dt className="metric-label">Chunks indexed</dt>
          <dd className="metric-value font-mono">{c.embedded.toLocaleString()} <span className="text-base font-normal text-muted">/ {c.total.toLocaleString()}</span></dd>
          <div className="mt-3 h-0.5 w-full bg-line-soft" aria-hidden="true">
            <div className={`h-full ${pct >= 100 ? "bg-success" : pct >= 90 ? "bg-accent" : "bg-warning"}`} style={{ width: `${Math.min(100, pct)}%` }} />
          </div>
          <p className="mt-1.5 text-xs text-muted">{pct}% embedded</p>
        </div>
        <div className="metric-tile">
          <dt className="metric-label">Awaiting review</dt>
          <dd className="metric-value font-mono">{awaiting}</dd>
          <p className="mt-1.5 text-xs text-muted">{data.jobs.failed_stages} failed stage{data.jobs.failed_stages === 1 ? "" : "s"} on record</p>
        </div>
        <div className="metric-tile">
          <dt className="metric-label">Jobs this week</dt>
          <dd className="metric-value font-mono">{data.jobs.created_last_7d}</dd>
          <p className="mt-1.5 text-xs text-muted">{data.jobs.created_last_30d} in 30 days · {data.jobs.avg_revisions.toFixed(1)} avg revisions</p>
        </div>
      </dl>
    </section>
  );
}

function formatLatency(seconds: number | null): string {
  if (seconds == null) return "—";
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  if (seconds < 3600) return `${(seconds / 60).toFixed(1)}m`;
  return `${(seconds / 3600).toFixed(1)}h`;
}

function RecentJobsGrid() {
  const { jobs, mutate } = useJobs({ limit: 4 });
  return (
    <section aria-labelledby="recent-jobs-heading">
      <div className="mb-4 flex items-center justify-between gap-4">
        <h2 id="recent-jobs-heading" className="text-sm font-semibold text-ink">Recent jobs</h2>
        <Link href="/jobs" className="inline-flex min-h-11 items-center gap-1 text-xs font-medium text-muted hover:text-ink">
          All jobs <Icon name="chevron-right" className="h-3.5 w-3.5" />
        </Link>
      </div>
      <div className="overflow-hidden rounded-card border border-line-soft bg-surface">
        {jobs.length > 0 ? (
          <ul className="divide-y divide-line-soft">
            {jobs.map((job) => <RecentJobRow key={job.id} job={job} onMutate={mutate} />)}
          </ul>
        ) : (
          <p className="px-5 py-6 text-sm text-muted">No jobs yet — start one from the Pipeline page.</p>
        )}
      </div>
    </section>
  );
}

function railSummary(status: string): string {
  switch (status) {
    case "running": return "Stage 2 of 3 — Writer";
    case "awaiting_approval": return "Stage 3 of 3 — Audit passed";
    case "approved": return "Complete — approved";
    case "failed": return "Pipeline halted";
    default: return "Pipeline stopped";
  }
}

function railFor(status: string) {
  const states = {
    approved: ["done", "done", "done"],
    awaiting_approval: ["done", "done", "done"],
    running: ["done", "active", "pending"],
    failed: ["done", "failed", "pending"],
  }[status] ?? ["pending", "pending", "pending"];
  const labels = ["Router", "Writer", "Auditor"];
  return labels.map((label, i) => ({ label, state: states[i] as "done" | "active" | "pending" | "failed" }));
}

function RecentJobRow({ job, onMutate }: { job: JobSummary; onMutate: () => void }) {
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState("");

  const retry = useCallback(async () => {
    setRetrying(true); setRetryError("");
    try { await jobAction(job.id, "retry"); onMutate(); }
    catch (err) { setRetryError(err instanceof Error ? err.message : "Retry failed"); }
    finally { setRetrying(false); }
  }, [job.id, onMutate]);

  return (
    <li className="flex flex-col gap-3 px-5 py-4 lg:flex-row lg:items-center lg:justify-between">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="truncate text-sm font-medium text-ink">{job.title}</h3>
          <StatusChip variant={chipVariant(job.status)}>{STATUS_LABELS[job.status] ?? job.status}</StatusChip>
        </div>
        <p className="mt-1 text-xs text-muted">
          {job.brand ?? "unrouted"} · {job.content_type ?? "—"} · {job.revision_count}/{job.max_revisions} revisions
        </p>
        <p className="mt-1 font-mono text-xs text-muted">
          {new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" }).format(new Date(job.created_at))}
        </p>
        {retryError && <p className="mt-1.5 text-xs text-danger" role="alert">{retryError}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 lg:justify-end">
        <ProgressRail stages={railFor(job.status)} summary={railSummary(job.status)} compact />
        <div className="flex items-center gap-3">
          {(job.status === "failed" || job.status === "cancelled") && (
            <Button size="sm" variant="secondary" loading={retrying} onClick={retry}>Retry</Button>
          )}
          <Link href={`/jobs/${job.id}`} className="inline-flex min-h-11 items-center rounded-chip px-2 text-xs font-medium text-muted hover:text-ink">
            Open <Icon name="chevron-right" className="ml-1 h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </li>
  );
}

function SeriesBreakdown({ data }: { data: StatsResponse }) {
  const entries = Object.entries(data.documents.by_series).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, n]) => n));
  return (
    <section aria-labelledby="series-heading" className="border-t border-line-soft pt-5">
      <h2 id="series-heading" className="text-sm font-semibold text-ink">Doctrine by series</h2>
      <dl className="mt-4 space-y-3">
        {entries.map(([series, count]) => (
          <div key={series} className="grid grid-cols-[4rem_1fr_2.5rem] items-center gap-3">
            <dt className="font-mono text-xs text-muted">Doc {series}</dt>
            <dd className="h-px bg-line-soft" aria-hidden="true">
              <div className="h-full bg-accent" style={{ width: `${(count / max) * 100}%` }} />
            </dd>
            <dd className="text-right font-mono text-xs text-ink">{count}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function JobBreakdown({ data }: { data: StatsResponse }) {
  const byStatus = Object.entries(data.jobs.by_status).sort((a, b) => b[1] - a[1]);
  return (
    <section aria-labelledby="pipeline-heading" className="border-t border-line-soft pt-5">
      <div className="flex items-center justify-between">
        <h2 id="pipeline-heading" className="text-sm font-semibold text-ink">Pipeline status</h2>
        <span className="font-mono text-xs text-muted">{data.jobs.total} job{data.jobs.total === 1 ? "" : "s"}</span>
      </div>
      <table className="data-table mt-3">
        <caption className="sr-only">Jobs grouped by current status</caption>
        <thead><tr><th scope="col">Status</th><th scope="col" className="text-right">Count</th></tr></thead>
        <tbody>
          {byStatus.map(([status, count]) => (
            <tr key={status}>
              <th scope="row" className="font-normal"><StatusChip variant={chipVariant(status)}>{STATUS_LABELS[status] ?? status}</StatusChip></th>
              <td className="text-right font-mono text-ink">{count}</td>
            </tr>
          ))}
          {byStatus.length === 0 && <tr><td colSpan={2} className="py-3 text-sm text-muted">No jobs yet.</td></tr>}
        </tbody>
      </table>
      {data.jobs.failed_stages > 0 && (
        <p className="mt-4 text-sm text-danger" role="status">
          {data.jobs.failed_stages} failed pipeline stage{data.jobs.failed_stages === 1 ? "" : "s"} on record.
        </p>
      )}
      <dl className="mt-4 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted">
        {Object.entries(data.documents.by_doc_type).filter(([t]) => t !== "misc").map(([type, count]) => (
          <div key={type} className="flex gap-1"><dt className="text-ink">{DOC_TYPE_LABELS[type] ?? type}</dt><dd>{count}</dd></div>
        ))}
      </dl>
    </section>
  );
}
