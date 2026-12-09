"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useState } from "react";
import ReactMarkdown from "react-markdown";
import { AppShell } from "@/components/layout/AppShell";
import { Spinner } from "@/components/ui/Spinner";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { StatusChip, type ChipVariant } from "@/components/ui/StatusChip";
import { ProgressRail } from "@/components/ui/ProgressRail";
import { Tabs, type TabItem } from "@/components/ui/Tabs";
import { Icon } from "@/components/ui/Icon";
import { useJob, jobAction } from "@/lib/hooks/useJobs";
import { registerPublication, usePublications } from "@/lib/hooks/useLearning";
import { apiDownload } from "@/lib/api";
import type { JobDetail, StageDetail } from "@/types/job";
import { FLAG_LABELS, flagBadgeVariant, type Publication } from "@/types/learning";

const AGENT_LABELS: Record<string, string> = { router: "Router", writer: "Writer", auditor: "Auditor" };

function chipVariant(status: string): ChipVariant {
  switch (status) {
    case "completed": case "approved": case "pass": return "success";
    case "running": case "dispatched": case "pass_with_notes": return "info";
    case "pending": case "awaiting_approval": case "warn": case "major": return "warning";
    case "failed": case "fail": case "critical": return "danger";
    default: return "neutral";
  }
}

export default function JobDetailPage() {
  return (
    <AppShell
      eyebrow="Pipeline / Job workspace"
      title="Job detail"
      description="Stage-by-stage execution, draft review, audit findings and publication tracking."
      actions={
        <Link href="/jobs" className="inline-flex min-h-11 items-center gap-2 rounded-chip border border-line-soft px-3 text-xs font-semibold text-muted hover:bg-raised hover:text-ink">
          <Icon name="arrow-left" className="h-4 w-4" /> Back to pipeline
        </Link>
      }
    >
      <JobDetailContent />
    </AppShell>
  );
}

function JobDetailContent() {
  const params = useParams<{ jobId: string }>();
  const jobId = typeof params?.jobId === "string" ? params.jobId : null;
  const { job, isLoading, mutate } = useJob(jobId);
  const [actionError, setActionError] = useState("");
  const [acting, setActing] = useState(false);
  const [exporting, setExporting] = useState(false);

  const runAction = useCallback(async (action: "approve" | "cancel" | "retry") => {
    if (!job) return;
    setActing(true); setActionError("");
    try { await jobAction(job.id, action); mutate(); }
    catch (err) { setActionError(err instanceof Error ? err.message : `Failed to ${action} job`); }
    finally { setActing(false); }
  }, [job, mutate]);

  const exportMarkdown = useCallback(async () => {
    if (!job) return;
    setExporting(true); setActionError("");
    try { await apiDownload(`/api/jobs/${job.id}/export.md`, `${job.title || "draft"}.md`); }
    catch (err) { setActionError(err instanceof Error ? err.message : "Failed to export draft"); }
    finally { setExporting(false); }
  }, [job]);

  if (isLoading || !job) return <div className="flex justify-center py-16"><Spinner size="lg" /></div>;

  const writer = [...job.stages].reverse().find((s) => s.agent_type === "writer");
  const auditor = [...job.stages].reverse().find((s) => s.agent_type === "auditor");
  const stageStates = ["router", "writer", "auditor"].map((type) => {
    const stage = job.stages.filter((s) => s.agent_type === type).at(-1);
    const state = !stage ? "pending" : stage.status === "completed" ? "done"
      : stage.status === "failed" ? "failed"
      : stage.status === "running" || stage.status === "dispatched" ? "active" : "pending";
    return { label: AGENT_LABELS[type], state } as const;
  });

  const tabs: TabItem[] = [
    { id: "overview", label: "Overview", content: <OverviewPanel job={job} /> },
    { id: "stages", label: `Stages (${job.stages.length})`, content: <StagesPanel stages={job.stages} /> },
    { id: "draft", label: "Draft", content: writer?.output_data ? <DraftPreview stage={writer} /> : <EmptyPanel message="No writer draft yet." /> },
    { id: "audit", label: "Audit", content: auditor?.output_data ? <AuditSummary stage={auditor} /> : <EmptyPanel message="No audit result yet." /> },
    { id: "publication", label: "Publication", content: <PublishedContentPanel job={job} /> },
  ];

  return (
    <div className="space-y-5">
      <section aria-label="Job summary" className="panel p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="text-xl font-semibold tracking-tight text-ink">{job.title}</h2>
            <p className="mt-1 text-xs text-muted">{job.brand ?? "unrouted"} · {job.content_type ?? "—"} · {job.revision_count}/{job.max_revisions} revisions</p>
          </div>
          <StatusChip variant={chipVariant(job.status)}>{job.status.replace(/_/g, " ")}</StatusChip>
        </div>
        <div className="mt-4"><ProgressRail stages={[...stageStates]} summary={`${stageStates.filter((s) => s.state === "done").length} of 3 stages complete`} /></div>
        <dl className="mt-4 grid gap-4 border-t border-line-soft pt-4 sm:grid-cols-2">
          <div><dt className="eyebrow">Request</dt><dd className="mt-1 whitespace-pre-wrap text-sm text-ink">{job.request}</dd></div>
          {job.notes && <div><dt className="eyebrow">Notes</dt><dd className="mt-1 whitespace-pre-wrap text-sm text-ink">{job.notes}</dd></div>}
        </dl>
      </section>

      {actionError && <p className="text-sm font-medium text-danger" role="alert">{actionError}</p>}

      <div className="sticky top-16 z-10 flex flex-wrap items-center justify-between gap-3 border border-line-soft bg-surface px-4 py-3">
        <p className="text-xs text-muted">Actions apply to this job immediately.</p>
        <div className="flex flex-wrap gap-2">
          {job.status === "awaiting_approval" && (
            <>
              <Button variant="secondary" loading={acting} onClick={() => runAction("cancel")}>Reject &amp; cancel</Button>
              <Button loading={acting} onClick={() => runAction("approve")}><Icon name="check" className="h-4 w-4" /> Approve</Button>
            </>
          )}
          {(job.status === "failed" || job.status === "cancelled") && (
            <Button variant="secondary" loading={acting} onClick={() => runAction("retry")}><Icon name="retry" className="h-4 w-4" /> Retry job</Button>
          )}
          {(job.status === "running" || job.status === "failed") && (
            <Button variant="danger" loading={acting} onClick={() => runAction("cancel")}>Cancel job</Button>
          )}
          {job.status === "approved" && (
            <Button variant="secondary" loading={exporting} onClick={exportMarkdown}><Icon name="download" className="h-4 w-4" /> Export Markdown</Button>
          )}
        </div>
      </div>

      <Tabs items={tabs} label="Job workspace sections" />
    </div>
  );
}

function EmptyPanel({ message }: { message: string }) {
  return <p className="panel px-5 py-8 text-sm text-muted">{message}</p>;
}

function OverviewPanel({ job }: { job: JobDetail }) {
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <section className="panel p-5" aria-labelledby="timeline-heading">
        <h2 id="timeline-heading" className="text-sm font-semibold text-ink">Execution timeline</h2>
        <ol className="mt-4 space-y-3">
          {job.stages.map((stage) => (
            <li key={stage.id} className="flex items-start gap-3 border-b border-line-soft pb-3 last:border-0 last:pb-0">
              <span aria-hidden="true" className={`mt-1 h-2.5 w-2.5 shrink-0 rounded-full ${
                stage.status === "completed" ? "bg-success" : stage.status === "failed" ? "bg-danger" : "bg-muted"
              }`} />
              <div className="min-w-0">
                <p className="text-sm font-medium text-ink">{stage.sequence}. {AGENT_LABELS[stage.agent_type] ?? stage.agent_type}</p>
                <p className="text-xs text-muted">Task status: {stage.task_status ?? "not dispatched"}</p>
              </div>
              <StatusChip variant={chipVariant(stage.status)}>{stage.status}</StatusChip>
            </li>
          ))}
        </ol>
      </section>
      <section className="panel p-5" aria-labelledby="facts-heading">
        <h2 id="facts-heading" className="text-sm font-semibold text-ink">Job facts</h2>
        <dl className="mt-4 space-y-3 text-sm">
          <div className="flex justify-between gap-4"><dt className="text-muted">ID</dt><dd className="truncate font-mono text-xs text-ink">{job.id}</dd></div>
          <div className="flex justify-between gap-4"><dt className="text-muted">Brand</dt><dd className="text-ink">{job.brand ?? "Auto"}</dd></div>
          <div className="flex justify-between gap-4"><dt className="text-muted">Content type</dt><dd className="text-ink">{job.content_type ?? "Auto"}</dd></div>
          <div className="flex justify-between gap-4"><dt className="text-muted">Revisions</dt><dd className="font-mono text-ink">{job.revision_count} / {job.max_revisions}</dd></div>
          <div className="flex justify-between gap-4"><dt className="text-muted">Created</dt><dd className="font-mono text-xs text-ink">{new Date(job.created_at).toLocaleString()}</dd></div>
        </dl>
      </section>
    </div>
  );
}

function StagesPanel({ stages }: { stages: StageDetail[] }) {
  return (
    <ol className="space-y-3">
      {stages.map((stage) => <StageCard key={stage.id} stage={stage} />)}
    </ol>
  );
}

function StageCard({ stage }: { stage: StageDetail }) {
  const [expanded, setExpanded] = useState(false);
  const detailsId = `stage-details-${stage.id}`;
  return (
    <li className="panel">
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        aria-expanded={expanded}
        aria-controls={detailsId}
        className="flex min-h-11 w-full flex-wrap items-center justify-between gap-3 px-5 py-4 text-left hover:bg-raised"
      >
        <span className="flex items-center gap-3">
          <span className="text-sm font-medium text-ink">{stage.sequence}. {AGENT_LABELS[stage.agent_type] ?? stage.agent_type}</span>
          <StatusChip variant={chipVariant(stage.status)}>{stage.status}</StatusChip>
        </span>
        <span className="flex items-center gap-2 text-xs text-muted">
          {expanded ? "Hide" : "Details"}
          <Icon name="chevron-down" className={`h-4 w-4 transition-transform ${expanded ? "rotate-180" : ""}`} />
        </span>
      </button>
      {expanded && (
        <div id={detailsId} className="space-y-4 border-t border-line-soft px-5 py-4">
          {stage.feedback && (
            <section><h3 className="eyebrow">Revision feedback</h3><pre className="scroll-region mt-2 max-h-48 border border-line-soft bg-raised p-3 text-xs text-warning" tabIndex={0}>{stage.feedback}</pre></section>
          )}
          {stage.error_message && (
            <section><h3 className="eyebrow text-danger">Error</h3><pre className="scroll-region mt-2 max-h-48 border border-danger bg-raised p-3 text-xs text-danger" tabIndex={0}>{stage.error_message}</pre></section>
          )}
          {stage.output_data && (
            <section>
              <h3 className="eyebrow">Output</h3>
              <pre aria-label={`Output from ${AGENT_LABELS[stage.agent_type] ?? stage.agent_type} stage`} className="scroll-region mt-2 max-h-64 border border-line-soft bg-raised p-3 font-mono text-xs text-ink" tabIndex={0}>
                {JSON.stringify(stage.output_data, null, 2)}
              </pre>
            </section>
          )}
          {!stage.feedback && !stage.error_message && !stage.output_data && <p className="text-sm text-muted">No details recorded for this stage.</p>}
        </div>
      )}
    </li>
  );
}

function DraftPreview({ stage }: { stage: StageDetail }) {
  const [raw, setRaw] = useState(false);
  const output = (stage.output_data?.output ?? {}) as Record<string, unknown>;
  const content = output.content_markdown as string | undefined;
  const provenance = (stage.output_data?.provenance ?? []) as Array<Record<string, unknown>>;
  if (!content) return <EmptyPanel message="No markdown was produced by the writer." />;

  return (
    <section className="panel" aria-labelledby="draft-heading">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line-soft px-5 py-4">
        <div>
          <h2 id="draft-heading" className="text-sm font-semibold text-ink">Latest draft</h2>
          <p className="text-xs text-muted">{provenance.length} doctrine source{provenance.length === 1 ? "" : "s"}</p>
        </div>
        <Button size="sm" variant="secondary" aria-pressed={raw} onClick={() => setRaw(!raw)}>
          {raw ? "Rendered view" : "Raw markdown"}
        </Button>
      </div>
      <div className="px-5 py-6">
        {raw ? (
          <pre aria-label="Raw markdown draft" tabIndex={0} className="scroll-region max-h-[32rem] border border-line-soft bg-raised p-4 text-sm text-ink">{content}</pre>
        ) : (
          <div className="markdown">
            <ReactMarkdown>{content}</ReactMarkdown>
          </div>
        )}
        {provenance.length > 0 && (
          <details className="mt-8 border-t border-line-soft pt-4">
            <summary className="cursor-pointer text-sm font-semibold text-ink">Doctrine sources</summary>
            <ul className="mt-3 space-y-1.5 text-xs text-muted">
              {provenance.map((source, i) => (
                <li key={i} className="font-mono">{String(source.doc_title ?? source.title ?? source.doc_id ?? `Source ${i + 1}`)}</li>
              ))}
            </ul>
          </details>
        )}
      </div>
    </section>
  );
}

function auditVerdictVariant(verdict: string): ChipVariant {
  if (verdict === "fail") return "danger";
  if (verdict === "pass") return "success";
  return "info";
}

function AuditSummary({ stage }: { stage: StageDetail }) {
  const output = (stage.output_data?.output ?? {}) as Record<string, unknown>;
  const verdict = output.verdict as string | undefined;
  const summary = output.summary as string | undefined;
  const findings = (output.findings ?? []) as Array<Record<string, unknown>>;
  const ledger = (output.gate_ledger ?? []) as Array<Record<string, unknown>>;
  const counts = (output.counts ?? null) as Record<string, unknown> | null;
  if (!verdict) return <EmptyPanel message="No audit verdict was recorded." />;

  return (
    <section className="panel" aria-labelledby="audit-heading">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line-soft px-5 py-4">
        <h2 id="audit-heading" className="text-sm font-semibold text-ink">Audit result</h2>
        <StatusChip variant={auditVerdictVariant(verdict)}>{verdict.replace(/_/g, " ")}</StatusChip>
      </div>
      <div className="px-5 py-5">
        {summary && <p className="mb-5 text-sm text-ink">{summary}</p>}
        {findings.length === 0 ? (
          <p className="text-sm text-muted">No findings were reported.</p>
        ) : (
          <div className="scroll-region border border-line-soft">
            <table className="w-full min-w-[36rem] text-left text-sm">
              <caption className="sr-only">Audit findings with severity and scope</caption>
              <thead className="bg-raised">
                <tr>
                  <th scope="col" className="px-3 py-2 text-xs font-semibold text-muted">Check</th>
                  <th scope="col" className="px-3 py-2 text-xs font-semibold text-muted">Severity</th>
                  <th scope="col" className="px-3 py-2 text-xs font-semibold text-muted">Result</th>
                  <th scope="col" className="px-3 py-2 text-xs font-semibold text-muted">Scope</th>
                  <th scope="col" className="px-3 py-2 text-xs font-semibold text-muted">Note</th>
                </tr>
              </thead>
              <tbody>
                {findings.map((finding, i) => (
                  <tr key={i} className="border-t border-line-soft align-top">
                    <th scope="row" className="px-3 py-2.5 text-left font-medium text-ink">{String(finding.check ?? "Finding")}</th>
                    <td className="px-3 py-2.5"><StatusChip variant={chipVariant(String(finding.severity ?? "minor"))}>{String(finding.severity ?? "minor")}</StatusChip></td>
                    <td className="px-3 py-2.5 text-xs text-ink">{finding.status === "fail" ? "Fail" : "Flag"}</td>
                    <td className="px-3 py-2.5 text-xs text-muted">{String(finding.scope ?? "content")}</td>
                    <td className="px-3 py-2.5 text-xs text-muted">{finding.notes ? String(finding.notes) : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {counts && (
          <details className="mt-5">
            <summary className="cursor-pointer text-sm font-semibold text-ink">Counts</summary>
            <dl className="mt-3 grid grid-cols-1 gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
              {Object.entries(counts).map(([key, value]) => (
                <div key={key} className="flex justify-between gap-3 border-b border-line-soft py-1">
                  <dt className="text-muted">{key.replace(/_/g, " ")}</dt>
                  <dd className="text-right text-ink">
                    {value === null || value === undefined
                      ? "—"
                      : typeof value === "object"
                        ? Object.entries(value as Record<string, unknown>).map(([k, v]) => `${k} ×${String(v)}`).join(", ") || "none"
                        : String(value)}
                  </dd>
                </div>
              ))}
            </dl>
          </details>
        )}
        {ledger.length > 0 && (
          <details className="mt-4">
            <summary className="cursor-pointer text-sm font-semibold text-ink">
              Full gate ledger ({ledger.length} gates)
            </summary>
            <div className="scroll-region mt-3 border border-line-soft">
              <table className="w-full min-w-[36rem] text-left text-sm">
                <caption className="sr-only">Every Doc 328 gate checked, with its result and proof</caption>
                <thead className="bg-raised">
                  <tr>
                    <th scope="col" className="px-3 py-2 text-xs font-semibold text-muted">Gate</th>
                    <th scope="col" className="px-3 py-2 text-xs font-semibold text-muted">Result</th>
                    <th scope="col" className="px-3 py-2 text-xs font-semibold text-muted">Proof</th>
                  </tr>
                </thead>
                <tbody>
                  {ledger.map((entry, i) => (
                    <tr key={i} className="border-t border-line-soft align-top">
                      <th scope="row" className="px-3 py-2 text-left font-medium text-ink">{String(entry.gate ?? "Gate")}</th>
                      <td className="px-3 py-2 text-xs text-ink">{String(entry.result ?? "")}</td>
                      <td className="px-3 py-2 text-xs text-muted">{entry.proof ? String(entry.proof) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        )}
      </div>
    </section>
  );
}

function PublishedContentPanel({ job }: { job: JobDetail }) {
  const { publications, isLoading, mutate } = usePublications();
  const pub = publications.find((p) => p.job_id === job.id);
  const [url, setUrl] = useState("");
  const [keyword, setKeyword] = useState("");
  const [pubDate, setPubDate] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  const handleSubmit = useCallback(async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true); setError(""); setDone(false);
    try {
      await registerPublication(job.id, { url: url.trim(), target_keyword: keyword.trim() || undefined, publish_date: pubDate || undefined });
      setDone(true);
      await mutate();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to link publication");
    } finally { setSaving(false); }
  }, [job.id, url, keyword, pubDate, mutate]);

  if (isLoading) return <Card><CardContent><Spinner size="sm" /></CardContent></Card>;

  if (pub) {
    return (
      <Card>
        <CardHeader className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">Published content</h2>
          <StatusChip variant="success">tracking</StatusChip>
        </CardHeader>
        <CardContent>
          <a href={pub.publish_url} className="inline-flex min-h-11 items-center gap-2 break-all text-sm font-medium text-accent hover:underline">
            {pub.publish_url} <Icon name="external" className="h-4 w-4 shrink-0" />
          </a>
          <p className="mt-1 text-xs text-muted">
            {pub.target_keyword ? `Target keyword: ${pub.target_keyword}` : "No target keyword"}
            {pub.publish_date ? ` · Published ${pub.publish_date}` : ""}
          </p>
          <SnapshotMetrics snapshot={pub.latest} />
        </CardContent>
      </Card>
    );
  }

  if (job.status !== "approved") return <EmptyPanel message="Approve this job before linking a publication." />;

  return (
    <Card>
      <CardHeader><h2 className="text-sm font-semibold text-ink">Published content</h2></CardHeader>
      <CardContent>
        <p className="mb-4 text-xs text-muted">Link this job to the live URL. Weekly GSC / AI-Overview / GA4 / calls data will be measured against it.</p>
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <Input label="Published URL" name="publish_url" type="url" required value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://example.com/slug/" error={error || undefined} />
          <div className="grid gap-4 sm:grid-cols-2">
            <Input label="Target keyword" hint="Optional" name="target_keyword" value={keyword} onChange={(e) => setKeyword(e.target.value)} />
            <Input label="Publish date" hint="Optional" name="publish_date" type="date" value={pubDate} onChange={(e) => setPubDate(e.target.value)} />
          </div>
          {done && <p className="text-sm font-medium text-success" role="status">Publication linked — tracking started.</p>}
          <div className="flex justify-end"><Button type="submit" loading={saving}><Icon name="link" className="h-4 w-4" /> Link publication</Button></div>
        </form>
      </CardContent>
    </Card>
  );
}

function SnapshotMetrics({ snapshot }: { snapshot: Publication["latest"] }) {
  if (!snapshot) return <p className="mt-3 text-xs text-muted">No performance snapshot yet — it appears after the next weekly exports import.</p>;
  return (
    <div className="mt-4 border border-line-soft bg-raised p-3">
      <dl className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-ink">
        {snapshot.position != null && <div className="flex gap-1"><dt className="text-muted">Position</dt><dd className="font-mono font-semibold">{snapshot.position.toFixed(1)}</dd></div>}
        <div className="flex gap-1"><dt className="text-muted">Impressions</dt><dd className="font-mono">{snapshot.impressions.toLocaleString()}</dd></div>
        <div className="flex gap-1"><dt className="text-muted">Clicks</dt><dd className="font-mono">{snapshot.clicks.toLocaleString()}</dd></div>
        {snapshot.ctr != null && <div className="flex gap-1"><dt className="text-muted">CTR</dt><dd className="font-mono">{snapshot.ctr.toFixed(1)}%</dd></div>}
        <div className="flex gap-1"><dt className="text-muted">AI impressions</dt><dd className="font-mono">{snapshot.ai_overview_impressions}</dd></div>
        <div className="flex gap-1"><dt className="text-muted">Calls</dt><dd className="font-mono">{snapshot.calls}</dd></div>
        {snapshot.movement != null && (
          <div className="flex gap-1"><dt className="text-muted">Movement</dt><dd className={`font-mono font-semibold ${snapshot.movement > 0 ? "text-danger" : "text-success"}`}>{snapshot.movement > 0 ? "▼" : "▲"} {Math.abs(snapshot.movement).toFixed(1)}</dd></div>
        )}
      </dl>
      {snapshot.flags.length > 0 && (
        <ul className="mt-3 flex flex-wrap gap-1.5">
          {snapshot.flags.map((flag) => <li key={flag}><StatusChip variant={flagBadgeVariant(flag) === "danger" ? "danger" : flagBadgeVariant(flag) === "warning" ? "warning" : "neutral"}>{FLAG_LABELS[flag] ?? flag}</StatusChip></li>)}
        </ul>
      )}
    </div>
  );
}
