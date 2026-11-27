"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useRef, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Spinner } from "@/components/ui/Spinner";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { StatusChip, type ChipVariant } from "@/components/ui/StatusChip";
import { ProgressRail } from "@/components/ui/ProgressRail";
import { Icon } from "@/components/ui/Icon";
import { useJobs, createJob, jobAction } from "@/lib/hooks/useJobs";
import type { JobSummary } from "@/types/job";

const BRANDS = [
  { value: "", label: "Auto-detect" },
  { value: "mastershield", label: "MasterShield" },
  { value: "klean_gutter", label: "Klean Gutter" },
  { value: "mmgg", label: "MMGG" },
];

const CONTENT_TYPES = [
  { value: "", label: "Auto-detect" },
  { value: "comparison", label: "Comparison" },
  { value: "local_page", label: "Local Page" },
  { value: "blog_post", label: "Blog Post" },
  { value: "service_page", label: "Service Page" },
  { value: "faq_page", label: "FAQ Page" },
];

const JOB_STATUSES = [
  { value: "", label: "All statuses" },
  { value: "running", label: "Running" },
  { value: "awaiting_approval", label: "Awaiting review" },
  { value: "approved", label: "Approved" },
  { value: "failed", label: "Failed" },
  { value: "cancelled", label: "Cancelled" },
];

const STATUS_LABELS: Record<string, string> = Object.fromEntries(JOB_STATUSES.map((s) => [s.value, s.label]));

const selectClass = "h-11 w-full rounded-chip border border-line bg-canvas px-3 text-sm text-ink";

function chipVariant(status: string): ChipVariant {
  switch (status) {
    case "approved": return "success";
    case "awaiting_approval": return "warning";
    case "running": return "info";
    case "failed": return "danger";
    default: return "neutral";
  }
}

function railFor(status: string) {
  const states = {
    approved: ["done", "done", "done"],
    awaiting_approval: ["done", "done", "done"],
    running: ["done", "active", "pending"],
    failed: ["done", "failed", "pending"],
  }[status] ?? ["pending", "pending", "pending"];
  return ["Router", "Writer", "Auditor"].map((label, i) => ({
    label,
    state: states[i] as "done" | "active" | "pending" | "failed",
  }));
}

export default function JobsPage() {
  return (
    <AppShell
      eyebrow="Production"
      title="Pipeline"
      description="Content jobs run through the router → writer → auditor pipeline."
    >
      <Suspense fallback={<div className="flex justify-center py-12"><Spinner size="lg" /></div>}>
        <JobsContent />
      </Suspense>
    </AppShell>
  );
}

function JobsContent() {
  const params = useSearchParams();
  const rewriteMode = params.get("view") === "rewrite";
  const [status, setStatus] = useState("");
  const [brand, setBrand] = useState("");
  const [contentType, setContentType] = useState("");
  const { jobs, isLoading, mutate } = useJobs({
    status: status || undefined,
    brand: brand || undefined,
    content_type: contentType || undefined,
  });
  const [showCreate, setShowCreate] = useState(params.get("new") === "1");
  const [rewriting, setRewriting] = useState<string | null>(null);
  const [rewriteError, setRewriteError] = useState("");
  const filtersActive = Boolean(status || brand || contentType);

  const rewrite = useCallback(async (job: JobSummary) => {
    setRewriting(job.id);
    setRewriteError("");
    try {
      await createJob({
        request: `Rewrite the existing article "${job.title}" for ${job.brand ?? "the same brand"}. Preserve its intent and improve it against current doctrine.`,
        title: `${job.title} — rewrite`,
        brand: job.brand ?? undefined,
        content_type: job.content_type ?? undefined,
      });
      mutate();
    } catch (err) {
      setRewriteError(err instanceof Error ? err.message : "Could not start the rewrite");
    } finally {
      setRewriting(null);
    }
  }, [mutate]);

  return (
    <div className="space-y-6">
      {rewriteMode && (
        <section aria-labelledby="rewrite-heading" className="panel border-accent p-4">
          <h2 id="rewrite-heading" className="font-semibold text-ink">Rewrite an old article</h2>
          <p className="mt-1 text-sm text-muted">
            Pick an existing article below. “Rewrite” starts a fresh pipeline run seeded from that article.
          </p>
          {rewriteError && <p className="mt-2 text-sm font-medium text-danger" role="alert">{rewriteError}</p>}
        </section>
      )}
      <section aria-labelledby="filters-heading" className="panel p-4">
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2 id="filters-heading" className="eyebrow">Filters</h2>
          {filtersActive && (
            <button
              type="button"
              onClick={() => { setStatus(""); setBrand(""); setContentType(""); }}
              className="min-h-11 text-xs font-semibold text-accent hover:underline"
            >
              Clear filters
            </button>
          )}
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="filter-status" className="mb-1.5 block text-xs font-medium text-muted">Status</label>
            <select id="filter-status" className={selectClass} value={status} onChange={(e) => setStatus(e.target.value)}>
              {JOB_STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="filter-brand" className="mb-1.5 block text-xs font-medium text-muted">Brand</label>
            <select id="filter-brand" className={selectClass} value={brand} onChange={(e) => setBrand(e.target.value)}>
              {BRANDS.map((b) => <option key={b.value} value={b.value}>{b.label}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="filter-type" className="mb-1.5 block text-xs font-medium text-muted">Content type</label>
            <select id="filter-type" className={selectClass} value={contentType} onChange={(e) => setContentType(e.target.value)}>
              {CONTENT_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
          </div>
        </div>
      </section>

      <div className="flex items-center justify-between gap-3">
        <p className="text-sm text-muted" role="status">
          {isLoading ? "Loading jobs…" : `${jobs.length} job${jobs.length === 1 ? "" : "s"}`}
        </p>
        <Button onClick={() => setShowCreate(true)}><Icon name="plus" className="h-4 w-4" /> New job</Button>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-12"><Spinner size="lg" /></div>
      ) : jobs.length === 0 ? (
        <p className="panel px-5 py-8 text-sm text-muted">No jobs match these filters. Start one with “New job”.</p>
      ) : (
        <ul className="space-y-3">
          {jobs.map((job) => (
            <li key={job.id}>
              <JobRow
                job={job}
                onMutate={mutate}
                rewriteMode={rewriteMode}
                rewriting={rewriting === job.id}
                onRewrite={() => rewrite(job)}
              />
            </li>
          ))}
        </ul>
      )}

      {showCreate && (
        <CreateJobModal
          onClose={() => setShowCreate(false)}
          onCreated={() => { setShowCreate(false); mutate(); }}
        />
      )}
    </div>
  );
}

function JobRow({
  job,
  onMutate,
  rewriteMode,
  rewriting,
  onRewrite,
}: {
  job: JobSummary;
  onMutate: () => void;
  rewriteMode?: boolean;
  rewriting?: boolean;
  onRewrite?: () => void;
}) {
  const [acting, setActing] = useState<string | null>(null);
  const [actionError, setActionError] = useState("");
  const [confirmCancel, setConfirmCancel] = useState(false);
  const errorRef = useRef<HTMLParagraphElement>(null);

  const act = useCallback(async (action: "approve" | "cancel" | "retry") => {
    setActing(action); setActionError("");
    try { await jobAction(job.id, action); onMutate(); }
    catch (err) { setActionError(err instanceof Error ? err.message : "Action failed"); requestAnimationFrame(() => errorRef.current?.focus()); }
    finally { setActing(null); setConfirmCancel(false); }
  }, [job.id, onMutate]);

  return (
    <article className="panel p-4 sm:p-5">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <Link href={`/jobs/${job.id}`} className="text-sm font-semibold text-ink hover:text-accent hover:underline">
              {job.title}
            </Link>
            <StatusChip variant={chipVariant(job.status)}>{STATUS_LABELS[job.status] ?? job.status}</StatusChip>
          </div>
          <p className="mt-1 text-xs text-muted">
            {job.brand ?? "unrouted"} · {job.content_type ?? "—"} · {job.revision_count}/{job.max_revisions} revisions
          </p>
          <p className="mt-1 font-mono text-[11px] text-muted">
            {new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" }).format(new Date(job.created_at))}
          </p>
          <div className="mt-3"><ProgressRail stages={railFor(job.status)} summary={`${job.revision_count} revision${job.revision_count === 1 ? "" : "s"}`} compact /></div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {rewriteMode && onRewrite && (
            <Button size="sm" loading={rewriting} onClick={onRewrite}>
              <Icon name="rewrite" className="h-4 w-4" /> Rewrite
            </Button>
          )}
          {job.status === "awaiting_approval" && (
            <Button size="sm" loading={acting === "approve"} onClick={() => act("approve")}><Icon name="check" className="h-4 w-4" /> Approve</Button>
          )}
          {(job.status === "running" || job.status === "awaiting_approval") && (
            <Button size="sm" variant="secondary" onClick={() => setConfirmCancel(true)}><Icon name="stop" className="h-4 w-4" /> Cancel</Button>
          )}
          {(job.status === "failed" || job.status === "cancelled") && (
            <Button size="sm" variant="secondary" loading={acting === "retry"} onClick={() => act("retry")}><Icon name="retry" className="h-4 w-4" /> Retry</Button>
          )}
          <Link href={`/jobs/${job.id}`} className="inline-flex min-h-11 items-center rounded-chip border border-line px-3 text-xs font-semibold text-ink hover:bg-raised">
            Open
          </Link>
        </div>
      </div>
      {actionError && (
        <p ref={errorRef} tabIndex={-1} className="mt-3 text-sm font-medium text-danger" role="alert">{actionError}</p>
      )}
      {confirmCancel && (
        <Modal open onClose={() => setConfirmCancel(false)} title="Cancel this job?">
          <p className="text-sm text-muted">The current pipeline run will stop. You can retry the job later.</p>
          <div className="mt-5 flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setConfirmCancel(false)}>Keep running</Button>
            <Button variant="danger" loading={acting === "cancel"} onClick={() => act("cancel")}>Cancel job</Button>
          </div>
        </Modal>
      )}
    </article>
  );
}

function CreateJobModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const [request, setRequest] = useState("");
  const [title, setTitle] = useState("");
  const [brand, setBrand] = useState("");
  const [contentType, setContentType] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const briefRef = useRef<HTMLTextAreaElement>(null);

  const handleSubmit = useCallback(async (e: React.FormEvent) => {
    e.preventDefault();
    if (request.trim().length < 10) {
      setError("Content brief: enter at least 10 characters.");
      requestAnimationFrame(() => briefRef.current?.focus());
      return;
    }
    setLoading(true); setError("");
    try {
      await createJob({ request, title: title || undefined, brand: brand || undefined, content_type: contentType || undefined });
      onCreated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create job");
    } finally { setLoading(false); }
  }, [request, title, brand, contentType, onCreated]);

  return (
    <Modal open onClose={onClose} title="New content job">
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        <div>
          <label htmlFor="job-request" className="block text-sm font-medium text-ink">Content brief <span className="text-danger" aria-hidden="true">*</span></label>
          <p id="job-request-hint" className="mt-1 text-xs text-muted">Describe the page you want produced. Minimum 10 characters.</p>
          <textarea
            ref={briefRef}
            id="job-request"
            rows={5}
            value={request}
            onChange={(e) => setRequest(e.target.value)}
            aria-invalid={Boolean(error)}
            aria-describedby={error ? "job-request-error" : "job-request-hint"}
            placeholder="e.g. Write a MasterShield vs LeafFilter comparison page"
            className="mt-2 block w-full rounded-chip border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-muted"
            required
          />
          {error && <p id="job-request-error" className="mt-1.5 text-sm font-medium text-danger" role="alert">{error}</p>}
        </div>
        <Input id="job-title" label="Title" hint="Optional — defaults to the first line of the brief" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Job title" />
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="job-brand" className="mb-1.5 block text-sm font-medium text-ink">Brand</label>
            <select id="job-brand" className={selectClass} value={brand} onChange={(e) => setBrand(e.target.value)}>
              {BRANDS.map((b) => <option key={b.value} value={b.value}>{b.label}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="job-type" className="mb-1.5 block text-sm font-medium text-ink">Content type</label>
            <select id="job-type" className={selectClass} value={contentType} onChange={(e) => setContentType(e.target.value)}>
              {CONTENT_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
          </div>
        </div>
        <div className="flex justify-end gap-2 border-t border-line pt-4">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={loading}>Start pipeline</Button>
        </div>
      </form>
    </Modal>
  );
}
