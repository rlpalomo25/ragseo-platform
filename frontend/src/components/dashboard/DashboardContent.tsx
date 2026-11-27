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
    <div className="space-y-8">
      <SystemHealth data={data} />
      <DashboardTiles data={data} />
      <RecentJobsGrid />
      <div className="grid gap-5 lg:grid-cols-2">
        <SeriesBreakdown data={data} />
        <JobBreakdown data={data} />
      </div>
    </div>
  );
}

function StatCard({ label, value, hint, children }: {
  label: string; value: string; hint?: string; children?: React.ReactNode;
}) {
  return (
    <div className="panel p-5">
      <p className="eyebrow">{label}</p>
      <p className="mt-2 font-mono text-3xl font-semibold tracking-tight text-ink">{value}</p>
      {hint && <p className="mt-1.5 text-xs text-muted">{hint}</p>}
      {children}
    </div>
  );
}

function SystemHealth({ data }: { data: StatsResponse }) {
  const { system } = data;
  return (
    <section aria-labelledby="health-heading" className="panel p-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-chip border border-accent bg-raised text-accent" aria-hidden="true">
            <Icon name="dashboard" />
          </span>
          <div>
            <h2 id="health-heading" className="text-sm font-semibold text-ink">System status</h2>
            <p className="text-xs text-muted">Live snapshot of the content pipeline</p>
          </div>
        </div>
        <StatusChip variant={healthVariant(system.health)}>{system.health}</StatusChip>
      </div>
      <dl className="mt-5 grid gap-4 border-t border-line pt-4 sm:grid-cols-3">
        <div><dt className="eyebrow">Active users</dt><dd className="mt-1 font-mono text-lg text-ink">{system.active_users}</dd></div>
        <div><dt className="eyebrow">Queued jobs</dt><dd className="mt-1 font-mono text-lg text-ink">{system.queued_jobs}</dd></div>
        <div><dt className="eyebrow">Avg agent latency</dt><dd className="mt-1 font-mono text-lg text-ink">{formatLatency(system.avg_latency_seconds)}</dd></div>
      </dl>
      {system.health !== "healthy" && (
        <p className="mt-4 flex items-start gap-2 text-sm text-warning" role="status">
          <Icon name="alert" className="mt-0.5 h-4 w-4 shrink-0" />
          {system.health === "degraded"
            ? "Pipeline degraded — check failed stages and agent latency."
            : "Embedding coverage is below 100% — some doctrine retrieves less effectively."}
        </p>
      )}
    </section>
  );
}

function formatLatency(seconds: number | null): string {
  if (seconds == null) return "—";
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  if (seconds < 3600) return `${(seconds / 60).toFixed(1)}m`;
  return `${(seconds / 3600).toFixed(1)}h`;
}

function DashboardTiles({ data }: { data: StatsResponse }) {
  const c = data.chunks;
  const awaiting = data.jobs.by_status["awaiting_approval"] ?? 0;
  const pct = Math.round(c.coverage * 100);
  return (
    <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
      <StatCard label="Documents" value={String(data.documents.active)}
        hint={`${data.documents.total} total · ${data.documents.by_status.active ?? 0} active status`} />
      <StatCard label="Chunks indexed" value={`${c.embedded.toLocaleString()} / ${c.total.toLocaleString()}`} hint="pgvector embeddings">
        <div className="mt-3">
          <div className="h-1.5 w-full bg-raised" aria-hidden="true">
            <div className={`h-full ${pct >= 100 ? "bg-success" : pct >= 90 ? "bg-accent" : "bg-warning"}`} style={{ width: `${Math.min(100, pct)}%` }} />
          </div>
          <p className="mt-1.5 text-xs text-muted">{pct}% embedded</p>
        </div>
      </StatCard>
      <StatCard label="Awaiting review" value={String(awaiting)}
        hint={`${data.jobs.failed_stages} failed pipeline stage${data.jobs.failed_stages === 1 ? "" : "s"} on record`}>
        <span className="sr-only">Status: {awaiting > 0 ? "attention needed" : "clear"}</span>
      </StatCard>
      <StatCard label="Jobs this week" value={String(data.jobs.created_last_7d)}
        hint={`${data.jobs.created_last_30d} in the last 30 days · ${data.jobs.avg_revisions.toFixed(1)} avg revisions`} />
    </div>
  );
}

function RecentJobsGrid() {
  const { jobs, mutate } = useJobs({ limit: 4 });
  return (
    <section aria-labelledby="recent-jobs-heading">
      <div className="mb-4 flex items-center justify-between gap-4">
        <h2 id="recent-jobs-heading" className="text-base font-semibold text-ink">Recent jobs</h2>
        <Link href="/jobs" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-accent hover:underline">
          View all <Icon name="chevron-right" className="h-4 w-4" />
        </Link>
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        {jobs.map((job) => <RecentJobCard key={job.id} job={job} onMutate={mutate} />)}
        {jobs.length === 0 && (
          <p className="panel col-span-full px-5 py-6 text-sm text-muted">
            No jobs yet — start one from the Pipeline page.
          </p>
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

function RecentJobCard({ job, onMutate }: { job: JobSummary; onMutate: () => void }) {
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState("");

  const retry = useCallback(async () => {
    setRetrying(true); setRetryError("");
    try { await jobAction(job.id, "retry"); onMutate(); }
    catch (err) { setRetryError(err instanceof Error ? err.message : "Retry failed"); }
    finally { setRetrying(false); }
  }, [job.id, onMutate]);

  return (
    <article className="panel flex flex-col justify-between gap-4 p-5">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h3 className="truncate text-sm font-semibold text-ink">{job.title}</h3>
          <p className="mt-1 text-xs text-muted">{job.brand ?? "unrouted"} · {job.content_type ?? "—"} · {job.revision_count}/{job.max_revisions} revisions</p>
          <p className="mt-1 font-mono text-[11px] text-muted">{new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" }).format(new Date(job.created_at))}</p>
        </div>
        <StatusChip variant={chipVariant(job.status)}>{STATUS_LABELS[job.status] ?? job.status}</StatusChip>
      </div>
      <ProgressRail stages={railFor(job.status)} summary={railSummary(job.status)} compact />
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-3">
        {retryError ? <span className="text-xs text-danger" role="alert">{retryError}</span>
          : <span className="text-xs text-muted">Stage detail in job workspace</span>}
        <div className="flex items-center gap-2">
          {(job.status === "failed" || job.status === "cancelled") && (
            <Button size="sm" variant="secondary" loading={retrying} onClick={retry}>Retry</Button>
          )}
          <Link href={`/jobs/${job.id}`} className="inline-flex min-h-11 items-center rounded-chip px-3 text-sm font-semibold text-accent hover:bg-raised">
            Open job
          </Link>
        </div>
      </div>
    </article>
  );
}

function SeriesBreakdown({ data }: { data: StatsResponse }) {
  const entries = Object.entries(data.documents.by_series).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, n]) => n));
  return (
    <section aria-labelledby="series-heading" className="panel p-5">
      <h2 id="series-heading" className="text-sm font-semibold text-ink">Doctrine by series</h2>
      <dl className="mt-4 space-y-3">
        {entries.map(([series, count]) => (
          <div key={series} className="grid grid-cols-[4rem_1fr_2.5rem] items-center gap-3">
            <dt className="font-mono text-xs text-muted">Doc {series}</dt>
            <dd className="h-2 bg-raised" aria-hidden="true">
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
    <section aria-labelledby="pipeline-heading" className="panel p-5">
      <div className="flex items-center justify-between">
        <h2 id="pipeline-heading" className="text-sm font-semibold text-ink">Pipeline status</h2>
        <span className="font-mono text-xs text-muted">{data.jobs.total} jobs</span>
      </div>
      <table className="mt-4 w-full text-left text-sm">
        <caption className="sr-only">Jobs grouped by current status</caption>
        <thead><tr className="border-b border-line"><th scope="col" className="py-2 text-xs font-semibold text-muted">Status</th><th scope="col" className="py-2 text-right text-xs font-semibold text-muted">Count</th></tr></thead>
        <tbody>
          {byStatus.map(([status, count]) => (
            <tr key={status} className="border-b border-line last:border-0">
              <th scope="row" className="py-2 font-normal"><StatusChip variant={chipVariant(status)}>{STATUS_LABELS[status] ?? status}</StatusChip></th>
              <td className="py-2 text-right font-mono text-ink">{count}</td>
            </tr>
          ))}
          {byStatus.length === 0 && <tr><td colSpan={2} className="py-3 text-sm text-muted">No jobs yet.</td></tr>}
        </tbody>
      </table>
      {data.jobs.failed_stages > 0 && (
        <p className="mt-4 border border-danger bg-raised px-3 py-2 text-sm text-danger" role="status">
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
