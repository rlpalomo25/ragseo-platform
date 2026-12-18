"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { Modal } from "@/components/ui/Modal";
import { StatusChip, type ChipVariant } from "@/components/ui/StatusChip";
import { startAnalysisRun } from "@/lib/hooks/useAnalysis";
import { useAuth } from "@/lib/hooks/useAuth";
import { createChatThread, streamChatMessage } from "@/lib/hooks/useChat";
import { useJobs, jobAction } from "@/lib/hooks/useJobs";
import {
  useZeusAnalysisProgress,
  useZeusKeywordBundles,
  useZeusJobs,
  useZeusMission,
  useZeusRecommendations,
  zeusApproveFullPlan,
  zeusApproveSkeleton,
  zeusCreateJobFromPlan,
  zeusGenerateFullPlan,
  zeusRejectSkeleton,
} from "@/lib/hooks/useZeus";
import { apiDownload } from "@/lib/api";
import type { ChatAgentType, ChatBrand } from "@/types/chat";
import type {
  ZeusAnalysisProgress,
  ZeusKeywordBundle,
  ZeusMission,
  ZeusRecommendation,
  ZeusStep,
} from "@/types/zeus";

function stepVariant(status: string): ChipVariant {
  switch (status) {
    case "done": return "success";
    case "active": return "info";
    case "pending": return "warning";
    case "failed": return "danger";
    default: return "neutral";
  }
}

function humanize(key: string): string {
  return key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

/** Plain-language labels for every machine status shown in Zeus. */
const STATUS_LABELS: Record<string, string> = {
  pending_sot: "Waiting for your approval",
  skeleton: "Draft blueprint — not yet approved",
  skeleton_approved: "Blueprint approved",
  generated: "Full plan written",
  partial: "Partly written (fallback)",
  rejected: "Rejected",
  approved: "Approved",
  pending: "Not started yet",
  running: "Working now",
  awaiting_approval: "Waiting for your judgement",
  failed: "Failed",
  cancelled: "Cancelled",
  done: "Done",
  active: "In progress",
  unavailable: "Not applicable",
  review_required: "Needs your confirmation",
  cannibalization_risk: "May clash with an existing page",
  matched: "Matched to an existing page",
  new_page: "New page",
  high: "High",
  medium: "Medium",
  low: "Low",
};

const STATUS_EXPLAINERS: Record<string, string> = {
  pending_sot: "The full plan is written and waiting for you. Nothing is written until you approve it.",
  review_required:
    "This keyword could not be confidently matched to an existing page. Confirm the Page Map resolution before approving.",
  cannibalization_risk:
    "This keyword may compete with an existing page. Confirm the Page Map resolution before approving.",
  skeleton: "This is only the blueprint. Approve it before a full plan can be generated.",
  partial: "This step used fallback data because the evidence was incomplete — treat it with caution.",
};

function statusLabel(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  const text = String(value);
  return STATUS_LABELS[text] ?? humanize(text);
}

function formatRelative(iso: string | null | undefined): string {
  if (!iso) return "—";
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "—";
  const mins = Math.max(0, Math.floor((Date.now() - then) / 60000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} hr ago`;
  const days = Math.floor(hours / 24);
  return days === 1 ? "1 day ago" : `${days} days ago`;
}

function KeywordBundlesCard({
  bundles,
  runCompletedAt,
}: {
  bundles: ZeusKeywordBundle[];
  runCompletedAt: string | null;
}) {
  return (
    <section aria-labelledby="zeus-keyword-bundles-heading" className="panel p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="zeus-keyword-bundles-heading" className="text-lg font-semibold text-ink">
            Keyword bundles
          </h2>
          <p className="mt-1 max-w-3xl text-sm text-muted">
            One main keyword per page, with related queries that share the same intent. Bundles are
            generated from the latest analysis and remain subject to Page Map review.
          </p>
        </div>
        <Badge variant="info">{bundles.length} bundles</Badge>
      </div>
      {runCompletedAt && (
        <p className="mt-3 text-xs text-muted" role="status">
          Analysis completed {formatRelative(runCompletedAt)}.
        </p>
      )}
      {bundles.length === 0 ? (
        <p className="mt-5 text-sm text-muted" role="status">
          No keyword bundles are available yet. Complete an analysis run to build them.
        </p>
      ) : (
        <ol className="mt-5 grid gap-4 xl:grid-cols-2">
          {bundles.map((bundle) => (
            <li key={bundle.id} className="rounded-lg border border-line bg-surface p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted">Main keyword</p>
                  <h3 className="mt-1 text-base font-semibold text-ink">{bundle.main_keyword}</h3>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Badge variant="default">{humanize(bundle.intent_family)}</Badge>
                  <Badge variant={bundle.requires_human_review ? "warning" : "success"}>
                    {statusLabel(bundle.page_map_status)}
                  </Badge>
                </div>
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
                <div>
                  <dt className="text-muted">Confidence</dt>
                  <dd className="font-medium text-ink">{statusLabel(bundle.confidence)}</dd>
                </div>
                <div>
                  <dt className="text-muted">Bundle score</dt>
                  <dd className="font-medium text-ink">{bundle.bundle_score.toFixed(0)} / 100</dd>
                </div>
              </dl>
              <div className="mt-4">
                <h4 className="text-sm font-semibold text-ink">Cluster keywords</h4>
                <ul className="mt-2 space-y-2">
                  {bundle.members
                    .filter((member) => member.role === "cluster")
                    .map((member) => (
                      <li key={member.keyword} className="flex items-start justify-between gap-3 text-sm">
                        <span className="text-ink">{member.keyword}</span>
                        <span className="shrink-0 text-xs text-muted">
                          {Math.round(member.evidence_score * 100)}% match
                        </span>
                      </li>
                    ))}
                  {bundle.members.filter((member) => member.role === "cluster").length === 0 && (
                    <li className="text-sm text-muted">No supporting keywords passed validation.</li>
                  )}
                </ul>
              </div>
              {bundle.requires_human_review && (
                <p className="mt-4 text-xs font-medium text-warning" role="status">
                  Review the Page Map before treating this bundle as a new page.
                </p>
              )}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function formatElapsed(totalSeconds: number): string {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return m > 0 ? `${m} min ${s} sec` : `${s} sec`;
}

/** Seconds since `active` became true; resets when it goes false. */
function useElapsed(active: boolean): number {
  const [secs, setSecs] = useState(0);
  useEffect(() => {
    if (!active) {
      setSecs(0);
      return;
    }
    setSecs(0);
    const timer = setInterval(() => setSecs((n) => n + 1), 1000);
    return () => clearInterval(timer);
  }, [active]);
  return secs;
}

function isStatusKey(key: string): boolean {
  return /status|state|verdict|signal|confidence|level|type$/.test(key);
}

/** Human rendering of a value: lists as lists, simple objects as sentences, rest collapsed raw. */
function HumanValue({ fieldKey, value }: { fieldKey: string; value: unknown }) {
  if (value === null || value === undefined || value === "") return <span>—</span>;
  if (typeof value === "boolean") return <span>{value ? "Yes" : "No"}</span>;
  if (typeof value === "string" || typeof value === "number") {
    return <span>{isStatusKey(fieldKey) ? statusLabel(value) : String(value)}</span>;
  }
  if (Array.isArray(value)) {
    if (value.length === 0) return <span>—</span>;
    if (value.every((v) => ["string", "number", "boolean"].includes(typeof v))) {
      return (
        <ul className="list-disc space-y-0.5 pl-5">
          {value.map((v, i) => (
            <li key={i}>{String(v)}</li>
          ))}
        </ul>
      );
    }
    return (
      <details>
        <summary className="cursor-pointer text-xs font-medium text-muted">Show {value.length} items</summary>
        <ul className="mt-1 list-disc space-y-1 pl-5">
          {value.map((v, i) => (
            <li key={i}>
              <HumanValue fieldKey={fieldKey} value={v} />
            </li>
          ))}
        </ul>
      </details>
    );
  }
  if (typeof value === "object") {
    const parts = Object.entries(value as Record<string, unknown>)
      .filter(([, v]) => v !== null && v !== undefined && v !== "")
      .map(([k, v]) =>
        typeof v === "string" || typeof v === "number" ? `${humanize(k)}: ${String(v)}` : null
      )
      .filter(Boolean);
    return (
      <span>
        {parts.length > 0 ? parts.join(" · ") : "Details recorded"}
        <details className="mt-1">
          <summary className="cursor-pointer text-xs font-medium text-muted">Show raw details</summary>
          <pre className="scroll-region mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words text-xs text-muted">
            {JSON.stringify(value, null, 2)}
          </pre>
        </details>
      </span>
    );
  }
  return <span>{String(value)}</span>;
}

function FieldList({ title, data }: { title: string; data: Record<string, unknown> | null }) {
  const entries = Object.entries(data ?? {}).filter(
    ([, value]) => value !== null && value !== undefined && value !== ""
  );
  return (
    <section aria-label={title}>
      <h3 className="text-sm font-semibold text-ink">{title}</h3>
      {entries.length === 0 ? (
        <p className="mt-2 text-sm text-muted">No data recorded for this step yet.</p>
      ) : (
        <dl className="mt-3 grid gap-x-6 gap-y-3 sm:grid-cols-2">
          {entries.map(([key, value]) => (
            <div key={key} className="border-b border-line-soft pb-2">
              <dt className="text-xs font-medium text-muted">{humanize(key)}</dt>
              <dd className="mt-1 whitespace-pre-wrap break-words text-sm text-ink">
                <HumanValue fieldKey={key} value={value} />
                {typeof value === "string" && STATUS_EXPLAINERS[value] ? (
                  <span className="mt-1 block text-xs text-muted">{STATUS_EXPLAINERS[value]}</span>
                ) : null}
              </dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}

function AdminDisabled({ label, reasonId }: { label: string; reasonId: string }) {
  return (
    <span className="inline-flex flex-col gap-1">
      <Button disabled aria-describedby={reasonId}>
        {label}
      </Button>
      <span id={reasonId} className="text-xs text-muted">
        Admins only — ask an admin to do this step.
      </span>
    </span>
  );
}

function normalizeHeading(text: string): string {
  return text
    .toLowerCase()
    .replace(/^\d+[.)]\s*/, "")
    .replace(/[^a-z0-9 ]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** Matched / missing / extra between planned H2s and draft H2s. No fuzzy “renamed” guessing. */
function planVsDraftDiff(planned: string[], draftHeadings: string[]) {
  const draftByNorm = new Map(draftHeadings.map((h) => [normalizeHeading(h), h]));
  const plannedNorms = new Set(planned.map(normalizeHeading));
  const matched: string[] = [];
  const missing: string[] = [];
  for (const p of planned) {
    const hit = draftByNorm.get(normalizeHeading(p));
    if (hit) matched.push(p);
    else missing.push(p);
  }
  const extra = draftHeadings.filter((h) => !plannedNorms.has(normalizeHeading(h)));
  return { matched, missing, extra };
}

const CHAT_STARTERS: Record<string, string[]> = {
  overview: ["Summarise where this article is up to", "What happens next, in order?"],
  analyst: ["Why is this keyword ranked here?", "Which numbers drove this score?"],
  intel: ["What evidence is weakest in this pack?", "What is missing from this evidence?"],
  router: ["Why did the router choose this angle?", "What alternative did it reject?"],
  strategist: ["What is this step already committed to?", "What would change your mind here?"],
  skeleton: ["Explain this blueprint in plain English", "Which headings are locked in?"],
  fullplan: ["What does the full plan promise?", "Any validation problems to fix?"],
  writer: ["Did Apollo follow the plan?", "Which sections are weakest?"],
  auditor: ["Explain the audit findings simply", "What must be fixed before approval?"],
  approval: ["Should I approve this article?", "Check the draft against the plan"],
  export: ["Check the draft against the plan", "Is this ready to export?"],
};

function yourMove(stepKey: string, jobStatus: string, planStatus: string | null, stepStatus: string): string {
  if (jobStatus === "awaiting_approval")
    return "Read the draft, compare it with the plan, then approve or reject it in Final Judgement.";
  if (jobStatus === "running") return "Wait — the agents are working. This page updates on its own.";
  if (jobStatus === "approved") return "Export the article when you are ready.";
  if (jobStatus === "failed" || jobStatus === "cancelled")
    return "Retry the job, or pick another keyword from the recommendations above.";
  switch (stepKey) {
    case "skeleton":
      return planStatus === "skeleton"
        ? "Check the blueprint — then approve or reject it (admin)."
        : "Blueprint handled. Move on to the full plan when its step is active.";
    case "fullplan":
      if (planStatus === "pending_sot") return "Read the full plan, then approve or reject it (admin).";
      if (planStatus === "skeleton_approved") return "Generate the full plan (admin) — this can take several minutes.";
      return "Nothing for you here yet.";
    case "writer":
      return stepStatus === "done" ? "Read the draft." : "Wait for Apollo to finish writing.";
    case "auditor":
      return stepStatus === "done" ? "Read the audit verdict, then judge the article." : "Wait for the audit.";
    default:
      return "Read this step, ask the agent below if anything is unclear, then move to the next step.";
  }
}

function DraftBlock({ markdown }: { markdown: string }) {
  const [raw, setRaw] = useState(false);
  return (
    <div>
      <div className="flex justify-end">
        <Button size="sm" variant="secondary" aria-pressed={raw} onClick={() => setRaw(!raw)}>
          {raw ? "Rendered view" : "Raw markdown"}
        </Button>
      </div>
      {raw ? (
        <pre
          aria-label="Raw markdown draft"
          tabIndex={0}
          className="scroll-region mt-3 max-h-[36rem] border border-line-soft bg-raised p-4 text-sm text-ink"
        >
          {markdown}
        </pre>
      ) : (
        <div className="markdown mt-3">
          <ReactMarkdown>{markdown}</ReactMarkdown>
        </div>
      )}
    </div>
  );
}

interface LocalMsg {
  role: "user" | "assistant";
  content: string;
}

function ZeusChat({
  jobId,
  runId,
  keyword,
  domain,
  brand,
  agent,
  god,
  label,
  stepKey,
}: {
  jobId: string | null;
  runId?: string | null;
  keyword?: string | null;
  domain?: string | null;
  brand: string | null;
  agent: ChatAgentType;
  god: string;
  label: string;
  stepKey?: string;
}) {
  const threadsRef = useRef<Record<string, string>>({});
  const messagesRef = useRef<Record<string, LocalMsg[]>>({});
  const [, setTick] = useState(0);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [streaming, setStreaming] = useState("");
  const [error, setError] = useState("");

  const messages = messagesRef.current[agent] ?? [];
  const refresh = useCallback(() => setTick((n) => n + 1), []);

  async function send(event: React.FormEvent) {
    event.preventDefault();
    const content = input.trim();
    if (!content || busy) return;
    setError("");
    setInput("");
    setBusy(true);
    setStreaming("");
    const history = messagesRef.current[agent] ?? [];
    messagesRef.current[agent] = [...history, { role: "user", content }];
    refresh();
    try {
      let threadId = threadsRef.current[agent];
      if (!threadId) {
        const chatBrand: ChatBrand | null =
          brand === "mastershield" || brand === "kleangutter" || brand === "mmgg" ? brand : null;
        const thread = await createChatThread(
          agent,
          chatBrand,
          jobId,
          agent === "analyst" && runId && keyword
            ? { runId, keyword, domain }
            : null
        );
        threadId = thread.id;
        threadsRef.current[agent] = threadId;
      }
      let acc = "";
      await streamChatMessage(
        threadId,
        content,
        {
          onToken: (text) => {
            acc += text;
            setStreaming(acc);
          },
          onDone: (payload) => {
            messagesRef.current[agent] = [
              ...(messagesRef.current[agent] ?? []),
              { role: "assistant", content: payload.content || acc },
            ];
            setStreaming("");
            refresh();
          },
          onError: (detail) => setError(detail || "Chat request failed."),
        }
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send chat message.");
    } finally {
      setBusy(false);
      setStreaming("");
      refresh();
    }
  }

  return (
    <section className="panel p-5" aria-labelledby={`zeus-chat-${agent}`}>
      <h3 id={`zeus-chat-${agent}`} className="text-sm font-semibold text-ink">
        Ask {god} <span className="font-normal text-muted">— this is the {label} agent speaking under a persona name · this article only</span>
      </h3>
      {stepKey && CHAT_STARTERS[stepKey] ? (
        <div className="mt-3 flex flex-wrap gap-2" aria-label={`Starter questions for ${god}`}>
          {CHAT_STARTERS[stepKey].map((question) => (
            <Button
              key={question}
              size="sm"
              variant="secondary"
              onClick={() => {
                setInput(question);
                document.getElementById(`zeus-chat-input-${agent}`)?.focus();
              }}
            >
              {question}
            </Button>
          ))}
        </div>
      ) : null}
      <ol className="mt-3 space-y-3" aria-label={`Conversation with ${god}`}>
        {messages.map((msg, i) => (
          <li key={i} className={msg.role === "user" ? "text-right" : ""}>
            <p className="text-xs font-medium text-muted">
              {msg.role === "user" ? "You" : god}
            </p>
            <div className="markdown mt-1 inline-block max-w-[90%] border border-line-soft bg-canvas p-3 text-left">
              <ReactMarkdown>{msg.content}</ReactMarkdown>
            </div>
          </li>
        ))}
        {streaming && (
          <li>
            <p className="text-xs font-medium text-muted">{god}</p>
            <div className="markdown mt-1 inline-block max-w-[90%] border border-line-soft bg-canvas p-3">
              <ReactMarkdown>{streaming}</ReactMarkdown>
            </div>
          </li>
        )}
      </ol>
      {messages.length === 0 && !streaming && (
        <p className="mt-2 text-sm text-muted">
          Ask why this step produced its output, challenge a finding, or check a number against the evidence.
        </p>
      )}
      {error && (
        <p className="mt-2 text-sm font-medium text-danger" role="alert">{error}</p>
      )}
      <form onSubmit={send} className="mt-4 flex flex-wrap items-end gap-3">
        <div className="min-w-0 flex-1">
          <label htmlFor={`zeus-chat-input-${agent}`} className="block text-sm font-medium text-ink">
            Message to {god}
          </label>
          <input
            id={`zeus-chat-input-${agent}`}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={`Ask ${god} about this step…`}
            className="mt-1 block min-h-11 w-full rounded-chip border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-accent"
          />
        </div>
        <Button type="submit" loading={busy} disabled={!input.trim()}>
          Send
        </Button>
      </form>
      <p className="mt-2 text-xs text-muted" role="status" aria-live="polite">
        {busy ? `${god} is answering…` : "Chat is advisory: it cannot approve, reject, or change this article."}
      </p>
    </section>
  );
}

const ANALYSIS_STAGE_MARKERS: Record<string, { symbol: string; text: string; variant: ChipVariant }> = {
  done: { symbol: "✓", text: "Done", variant: "success" },
  active: { symbol: "●", text: "Working", variant: "info" },
  pending: { symbol: "○", text: "Waiting", variant: "neutral" },
  failed: { symbol: "✗", text: "Failed", variant: "danger" },
  unavailable: { symbol: "—", text: "Not available", variant: "warning" },
};

function AnalysisProgressCard({ progress }: { progress: ZeusAnalysisProgress | null }) {
  const run = progress?.run ?? null;
  const isActive = run?.status === "running" || run?.status === "queued";
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!isActive) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [isActive]);
  if (!run || !progress) {
    return (
      <section className="panel px-5 py-4 text-sm text-muted" aria-label="Analysis progress" role="status">
        No analysis run yet — when one starts (the “Run fresh analysis” button below, or the
        Analysis page) its stage-by-stage progress will appear here.
      </section>
    );
  }
  const elapsedSecs = isActive && run.started_at
    ? Math.max(0, Math.floor((now - new Date(run.started_at).getTime()) / 1000))
    : run.elapsed_seconds;
  return (
    <section className="panel px-5 py-4" aria-labelledby="zeus-analysis-progress-heading">
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="zeus-analysis-progress-heading" className="text-base font-semibold text-ink">
          Analysis run progress
        </h2>
        <StatusChip
          variant={
            run.status === "completed" ? "success" : run.status === "failed" ? "danger" : "info"
          }
        >
          {statusLabel(run.status)}
        </StatusChip>
        <span className="text-sm text-muted">
          Started {run.started_at ? `${new Date(run.started_at).toLocaleString()} (${formatRelative(run.started_at)})` : "—"}
          {elapsedSecs !== null ? ` · ${isActive ? "running for" : "took"} ${formatElapsed(elapsedSecs)}` : ""}
        </span>
      </div>
      {isActive ? (
        <p className="mt-1 text-sm text-muted" role="status">
          This page updates on its own every few seconds. Recommendations below refresh when the run completes.
        </p>
      ) : null}
      {run.error_message ? (
        <p className="mt-1 text-sm font-medium text-danger" role="alert">{run.error_message}</p>
      ) : null}
      <ol className="mt-3 space-y-1.5" aria-label="Analysis stages">
        {progress.stages.map((stage) => {
          const marker = ANALYSIS_STAGE_MARKERS[stage.status] ?? ANALYSIS_STAGE_MARKERS.pending;
          return (
            <li key={stage.key} className="flex flex-wrap items-baseline gap-x-3 text-sm">
              <span aria-hidden="true" className="w-4 text-center font-semibold text-ink">{marker.symbol}</span>
              <span className={stage.status === "done" ? "text-ink" : "text-muted"}>{stage.label}</span>
              <StatusChip variant={marker.variant}>{marker.text}</StatusChip>
              <span className="text-xs text-muted">{stage.detail}</span>
            </li>
          );
        })}
      </ol>
      <p className="mt-2 text-xs text-muted">
        {progress.stages_done} of {progress.stages_total} stages done
        {run.signal_count > 0 ? ` · ${run.signal_count} keywords stored so far` : ""}
      </p>
    </section>
  );
}

function RecommendationCard({
  rec,
  runId,
  isAdmin,
  onChanged,
  onJobCreated,
}: {
  rec: ZeusRecommendation;
  runId: string | null;
  isAdmin: boolean;
  onChanged: () => Promise<unknown>;
  onJobCreated: (jobId: string) => void;
}) {
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [busyLabel, setBusyLabel] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const reasonId = useId();
  const elapsed = useElapsed(busy);
  const plan = rec.plan;

  async function act(label: string, fn: () => Promise<unknown>) {
    setBusyLabel(label);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await fn();
      setNotice(`${label} done.`);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : `${label} failed.`);
    } finally {
      setBusy(false);
    }
  }

  const needsConfirm = Boolean(
    plan && ["review_required", "cannibalization_risk"].includes(plan.page_map_status ?? "")
  );

  return (
    <li className="panel p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
           <h3 className="inline-flex rounded-chip border border-accent/40 bg-accent/10 px-3 py-2 text-lg font-bold text-accent">
             {rec.keyword}
           </h3>
          <p className="mt-0.5 text-xs text-muted">
            {rec.domain} · {rec.brand ?? "—"} · rank score {rec.rank_score.toFixed(1)} ·{" "}
            {rec.revenue_signal} revenue · {rec.data_confidence} confidence
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant={rec.revenue_signal === "high" ? "success" : rec.revenue_signal === "medium" ? "info" : "warning"}>
            {statusLabel(rec.revenue_signal)} revenue
          </Badge>
          {plan ? (
            <Badge variant="info">{statusLabel(plan.plan_status)}</Badge>
          ) : (
            <Badge variant="warning">no plan yet</Badge>
          )}
        </div>
       </div>

       <p className="mt-3 rounded-chip border border-info/30 bg-info/10 px-3 py-2 text-sm text-ink" role="note">
         <span className="font-semibold text-info">Evidence note:</span>{" "}
         These are the stored search signals Clio used for this recommendation. The keyword is highlighted
         above, while each metric group uses a distinct color for faster scanning.
       </p>

       <section className="mt-4 rounded-chip border border-accent/30 bg-accent/5 p-3" aria-label={`Clustering for ${rec.keyword}`}>
         <h4 className="text-xs font-semibold uppercase tracking-wide text-accent">Clustering</h4>
         <div className="mt-2 flex flex-wrap gap-2 text-xs">
           <span className="rounded-chip border border-accent/30 bg-accent/10 px-2 py-1 font-semibold text-accent">
             Role: {rec.cluster_role ? statusLabel(rec.cluster_role) : "Not assigned"}
           </span>
           <span className="rounded-chip border border-info/30 bg-info/10 px-2 py-1 font-semibold text-info">
             Type: {rec.keyword_type ? statusLabel(rec.keyword_type) : "Not assigned"}
           </span>
         </div>
         <p className="mt-2 text-sm text-ink">
           <span className="font-semibold text-accent">Pillar alignment:</span>{" "}
           {rec.pillar_alignment ?? "No Intel Pack clustering alignment is available yet."}
         </p>
       </section>

       <dl className="mt-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-3">
         <div>
           <dt className="text-xs font-medium text-muted">GSC impressions</dt>
           <dd className="mt-1 inline-flex rounded-chip border border-info/30 bg-info/10 px-2 py-1 font-semibold text-info">
             {rec.gsc_impressions?.toLocaleString() ?? "—"}
           </dd>
         </div>
         <div>
           <dt className="text-xs font-medium text-muted">GSC clicks / position</dt>
           <dd className="mt-1 inline-flex rounded-chip border border-accent/30 bg-accent/10 px-2 py-1 font-semibold text-accent">
             {rec.gsc_clicks ?? "—"} / {rec.gsc_position?.toFixed(1) ?? "—"}
           </dd>
         </div>
         <div>
           <dt className="text-xs font-medium text-muted">DataForSEO volume / difficulty</dt>
           <dd className="mt-1 inline-flex rounded-chip border border-success/30 bg-success/10 px-2 py-1 font-semibold text-success">
             {rec.dataforseo_volume?.toLocaleString() ?? "—"} / {rec.dataforseo_difficulty ?? "—"}
           </dd>
        </div>
      </dl>

      {plan && STATUS_EXPLAINERS[plan.plan_status] ? (
        <p className="mt-3 text-sm text-muted" role="status">{STATUS_EXPLAINERS[plan.plan_status]}</p>
      ) : null}
      {plan?.page_map_status && STATUS_EXPLAINERS[plan.page_map_status] ? (
        <p className="mt-1 text-sm text-muted" role="status">
          Page Map: {statusLabel(plan.page_map_status)} — {STATUS_EXPLAINERS[plan.page_map_status]}
        </p>
      ) : null}
      {rec.analyst_insight && <p className="mt-3 text-sm text-ink">{rec.analyst_insight}</p>}
      {rec.analyst_recommendation && (
        <p className="mt-1 text-sm text-muted">{rec.analyst_recommendation}</p>
      )}
      {rec.plan?.run_id || runId ? (
        <ZeusChat
          jobId={null}
          runId={rec.plan?.run_id ?? runId}
          keyword={rec.keyword}
          domain={rec.domain}
          brand={rec.brand}
          agent="analyst"
          god="Clio"
          label="Analyst"
          stepKey="analyst"
        />
      ) : null}

      <div className="mt-4 space-y-3 border-t border-line-soft pt-4">
        {error && (
          <p className="text-sm font-medium text-danger" role="alert">{error}</p>
        )}
        {notice && (
          <p className="text-sm text-success" role="status">{notice}</p>
        )}
        {busy && (
          <p className="text-sm text-muted" role="status" aria-live="polite">
            {busyLabel} in progress… {formatElapsed(elapsed)} elapsed. Keep this page open
            {busyLabel.includes("Full-plan") ? " — full plans can take several minutes" : ""}.
          </p>
        )}
        {!plan && (
          <p className="text-sm text-muted">
            No execution plan exists for this keyword yet — it enters planning when the next
            analysis run builds its directives.{" "}
            <a className="text-accent underline underline-offset-2" href="/analysis">
              Open latest analysis
            </a>
          </p>
        )}
        {plan?.plan_status === "skeleton" && (
          <>
            {needsConfirm && (
              <label className="flex min-h-11 cursor-pointer items-center gap-2 text-sm font-medium text-ink">
                <input
                  type="checkbox"
                  className="h-5 w-5 accent-accent"
                  checked={confirmed}
                  onChange={(e) => setConfirmed(e.target.checked)}
                />
                I confirm the Page Map resolution for this keyword
              </label>
            )}
            {isAdmin ? (
              <Button
                loading={busy}
                disabled={needsConfirm && !confirmed}
                onClick={() =>
                  act("Skeleton approval", () =>
                    zeusApproveSkeleton(plan.run_id ?? "", plan.execution_plan_id, confirmed)
                  )
                }
              >
                Approve skeleton
              </Button>
            ) : (
              <AdminDisabled label="Approve skeleton" reasonId={reasonId} />
            )}
          </>
        )}
        {plan?.plan_status === "skeleton_approved" && !plan.has_full_plan && (
          <>
            {isAdmin ? (
              <Button
                loading={busy}
                onClick={() =>
                  act("Full-plan generation", () =>
                    zeusGenerateFullPlan(plan.run_id ?? "", plan.execution_plan_id)
                  )
                }
              >
                Generate full plan
              </Button>
            ) : (
              <AdminDisabled label="Generate full plan" reasonId={reasonId} />
            )}
          </>
        )}
        {plan?.plan_status === "pending_sot" && (
          <>
            {isAdmin ? (
              <Button
                loading={busy}
                onClick={() =>
                  act("Full-plan approval", () =>
                    zeusApproveFullPlan(plan.run_id ?? "", plan.execution_plan_id, "approve")
                  )
                }
              >
                Approve full plan
              </Button>
            ) : (
              <AdminDisabled label="Approve full plan" reasonId={reasonId} />
            )}
          </>
        )}
        {plan?.plan_status === "skeleton_approved" && plan.has_full_plan && (
          <p className="text-sm text-muted">
            Full plan generated — approve it in the Analysis execution-plans view, then start the writer draft here.
          </p>
        )}
        {plan?.plan_status === "approved" && (
          <Button
            loading={busy}
            onClick={async () => {
              setBusy(true);
              setError("");
              try {
                const created = await zeusCreateJobFromPlan(plan.run_id ?? "", plan.execution_plan_id);
                onJobCreated(created.job_id);
              } catch (err) {
                setError(err instanceof Error ? err.message : "Could not start the writer draft.");
              } finally {
                setBusy(false);
              }
            }}
          >
            Start writer draft — Apollo writes
          </Button>
        )}
        {plan?.plan_status === "rejected" && (
          <p className="text-sm text-muted">This plan was rejected. Pick another keyword or re-run analysis.</p>
        )}
      </div>
    </li>
  );
}

export default function ZeusPage() {
  return (
    <AppShell
      eyebrow="Zeus"
      title="Zeus — Article Mission Control"
      description="Follow one article from evidence to export: every agent step, chat with the gods, and your approval before anything is created."
    >
      <ZeusContent />
    </AppShell>
  );
}

function ZeusContent() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const { jobs, isLoading: jobsLoading, mutate: mutateJobs } = useZeusJobs(30);
  const { run: recRun, recommendations, mutate: mutateRecs } = useZeusRecommendations(10);
  const { run: bundleRun, bundles } = useZeusKeywordBundles();
  const { progress: analysisProgress } = useZeusAnalysisProgress();
  const prevAnalysisStatus = useRef<string | null>(null);
  useEffect(() => {
    const status = analysisProgress?.run?.status ?? null;
    const wasActive =
      prevAnalysisStatus.current === "running" || prevAnalysisStatus.current === "queued";
    if (wasActive && status === "completed") {
      void mutateRecs();
      void mutateJobs();
    }
    prevAnalysisStatus.current = status;
  }, [analysisProgress?.run?.status, mutateRecs, mutateJobs]);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [selectedStep, setSelectedStep] = useState<string>("overview");
  const [pageMapConfirmed, setPageMapConfirmed] = useState(false);
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const [acting, setActing] = useState(false);
  const [actingLabel, setActingLabel] = useState("");
  const [confirmRequest, setConfirmRequest] = useState<{
    title: string;
    body: string;
    confirmLabel: string;
    label: string;
    run: () => Promise<unknown>;
  } | null>(null);
  const [runFreshBusy, setRunFreshBusy] = useState(false);
  const [runFreshError, setRunFreshError] = useState("");
  const [runFreshNotice, setRunFreshNotice] = useState("");
  const adminReasonId = useId();
  const missionAdminReasonId = useId();
  const elapsed = useElapsed(acting);
  const stepPanelRef = useRef<HTMLElement>(null);
  const revealStepRef = useRef(false);
  const initialized = useRef(false);

  useEffect(() => {
    if (initialized.current) return;
    initialized.current = true;
    const params = new URLSearchParams(window.location.search);
    const step = params.get("step");
    if (step) setSelectedStep(step);
    const job = params.get("job");
    if (job) setSelectedJobId(job);
  }, []);

  useEffect(() => {
    if (!selectedJobId && jobs.length > 0) setSelectedJobId(jobs[0].id);
  }, [jobs, selectedJobId]);

  const { mission, mutate } = useZeusMission(selectedJobId);

  useEffect(() => {
    if (!revealStepRef.current || !mission) return;
    revealStepRef.current = false;
    const panel = stepPanelRef.current;
    if (!panel) return;
    panel.scrollIntoView({ block: "start", behavior: "auto" });
    panel.querySelector<HTMLElement>("#zeus-step-heading")?.focus();
  }, [mission, selectedStep]);

  const runGuarded = useCallback(
    async (label: string, fn: () => Promise<unknown>) => {
      setActingLabel(label);
      setActing(true);
      setActionError("");
      setNotice("");
      try {
        await fn();
        setNotice(`${label} done.`);
        await mutate();
      } catch (err) {
        setActionError(err instanceof Error ? err.message : `${label} failed.`);
      } finally {
        setActing(false);
      }
    },
    [mutate]
  );

  function askConfirm(request: NonNullable<typeof confirmRequest>) {
    setConfirmRequest(request);
  }

  async function onRunFreshAnalysis() {
    setRunFreshBusy(true);
    setRunFreshError("");
    setRunFreshNotice("");
    try {
      await startAnalysisRun();
      setRunFreshNotice(
        "Analysis queued — it takes roughly 10 minutes. Recommendations on this page refresh automatically when it finishes."
      );
      await mutateRecs();
    } catch (err) {
      setRunFreshError(
        err instanceof Error ? err.message : "Could not start a fresh analysis. An admin is required."
      );
    } finally {
      setRunFreshBusy(false);
    }
  }

  const recRunAgeDays = recRun?.completed_at
    ? Math.floor((Date.now() - new Date(recRun.completed_at).getTime()) / 86400000)
    : null;
  const recRunStale = recRunAgeDays !== null && recRunAgeDays > 7;

  if (jobsLoading) {
    return (
      <div className="flex justify-center py-16">
        <Spinner size="lg" />
      </div>
    );
  }

  const recommendationsSection = (
    <section aria-labelledby="zeus-recommendations-heading" className="space-y-4">
      <div>
        <h2 id="zeus-recommendations-heading" className="text-lg font-semibold text-ink">
          Clio recommends — start from the Analyst&apos;s best keywords
        </h2>
        <p className="mt-1 text-sm text-muted">
          {recRun
            ? `Ranked from the latest completed analysis (${recRun.keyword_count} keywords${
                recRun.completed_at
                  ? `, completed ${new Date(recRun.completed_at).toLocaleString()} (${formatRelative(recRun.completed_at)})`
                  : ""
              }). Pick one — approve its plan here, then Apollo writes.${
                recRunStale ? " This run is over a week old, so its rankings may be stale." : ""
              }`
            : "No completed analysis run yet. Run one and its best keywords will appear here."}
        </p>
        <div className="mt-3 flex flex-wrap items-start gap-3">
          {isAdmin ? (
            <Button loading={runFreshBusy} onClick={onRunFreshAnalysis}>
              Run fresh analysis
            </Button>
          ) : (
            <AdminDisabled label="Run fresh analysis" reasonId={adminReasonId} />
          )}
          {runFreshNotice && (
            <p className="text-sm text-success" role="status">{runFreshNotice}</p>
          )}
          {runFreshError && (
            <p className="text-sm font-medium text-danger" role="alert">{runFreshError}</p>
          )}
        </div>
      </div>
      {recommendations.length === 0 ? (
        <p className="panel px-5 py-6 text-sm text-muted" role="status">
          No ranked keywords available yet.
        </p>
      ) : (
        <ol className="space-y-4">
          {recommendations.map((rec) => (
            <RecommendationCard
              key={`${rec.domain}:${rec.keyword}`}
              rec={rec}
              runId={recRun?.id ?? null}
              isAdmin={isAdmin}
              onChanged={async () => {
                await mutateRecs();
                await mutateJobs();
              }}
              onJobCreated={(jobId) => {
                setSelectedJobId(jobId);
                setSelectedStep("writer");
                setNotice("Writer draft started — Apollo is writing. Follow the mission below.");
                void mutateJobs();
              }}
            />
          ))}
        </ol>
      )}
    </section>
  );

  const keywordBundlesSection = (
    <KeywordBundlesCard bundles={bundles} runCompletedAt={bundleRun?.completed_at ?? null} />
  );

  const plan = mission?.plan ?? null;
  const runId = plan?.run_id ?? "";

  async function exportMarkdown() {
    if (!mission) return;
    setActing(true);
    setActionError("");
    try {
      await apiDownload(`/api/jobs/${mission.job.id}/export.md`, `${mission.job.title || "draft"}.md`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Export failed.");
    } finally {
      setActing(false);
    }
  }

  function renderStep(step: ZeusStep) {
    if (!mission) return null;
    const analysis = mission.analysis;
    switch (step.key) {
      case "overview":
        return (
          <div className="space-y-5">
            <FieldList
              title="Article facts"
              data={{
                title: mission.job.title,
                brand: mission.job.brand,
                content_type: mission.job.content_type,
                status: mission.job.status,
                request: mission.job.request,
                notes: mission.job.notes,
                revisions: `${mission.job.revision_count} / ${mission.job.max_revisions}`,
                created: mission.job.created_at
                  ? `${new Date(mission.job.created_at).toLocaleString()} (${formatRelative(mission.job.created_at)})`
                  : null,
                last_updated: mission.job.updated_at
                  ? `${new Date(mission.job.updated_at).toLocaleString()} (${formatRelative(mission.job.updated_at)})`
                  : null,
                linked_plan: plan?.execution_plan_id ?? "none (free-text job)",
              }}
            />
            {mission.job.status === "awaiting_approval" && (
              <p className="text-sm font-medium text-warning" role="status">
                The article is waiting for your judgement — see the Themis (Final Judgement) step.
              </p>
            )}
          </div>
        );
      case "analyst":
        return analysis?.analyst_signal ? (
          <div className="space-y-5">
            <FieldList title="Analyst signal for this keyword" data={analysis.analyst_signal} />
            <ZeusChat
              jobId={null}
              runId={analysis.run?.id}
              keyword={String(analysis.analyst_signal.keyword ?? "")}
              domain={String(analysis.analyst_signal.domain ?? "")}
              brand={mission.job.brand}
              agent="analyst"
              god="Clio"
              label="Analyst"
              stepKey="analyst"
            />
          </div>
        ) : (
          <p className="text-sm text-muted">No analyst signal recorded for this keyword in the linked run.</p>
        );
      case "intel":
        return analysis?.intel_pack ? (
          <FieldList title="Intel Pack (Doc 300)" data={analysis.intel_pack} />
        ) : (
          <p className="text-sm text-muted">No Intel Pack for this keyword in the linked run.</p>
        );
      case "router":
        return analysis?.router_decision ? (
          <FieldList title="Router Decision (Doc 306)" data={analysis.router_decision} />
        ) : (
          <p className="text-sm text-muted">No router decision recorded for this keyword.</p>
        );
      case "strategist":
        return analysis?.strategic_directive ? (
          <FieldList title="Strategic Directive (Doc 304)" data={analysis.strategic_directive} />
        ) : (
          <p className="text-sm text-muted">No strategic directive recorded for this keyword.</p>
        );
      case "skeleton":
        if (!plan) return <p className="text-sm text-muted">This job has no linked execution plan.</p>;
        return (
          <div className="space-y-4">
            <FieldList
              title="Blueprint skeleton"
              data={{
                keyword: plan.keyword,
                brand: plan.brand,
                page_type: plan.page_type,
                plan_status: plan.plan_status,
                human_approval: plan.human_approval_status,
                page_map_status: plan.page_map_status,
                canonical_url: plan.canonical_url,
                h1: plan.skeleton.h1,
                win_vector: plan.skeleton.win_vector,
                content_angle: plan.skeleton.content_angle,
                intent_verdict: plan.skeleton.intent_verdict,
                h2_order: plan.skeleton.h2_sections.join(" → "),
              }}
            />
            {plan.plan_status === "skeleton" && (
              <div className="space-y-3 border-t border-line-soft pt-4">
                <label className="flex min-h-11 cursor-pointer items-center gap-2 text-sm font-medium text-ink">
                  <input
                    type="checkbox"
                    className="h-5 w-5 accent-accent"
                    checked={pageMapConfirmed}
                    onChange={(e) => setPageMapConfirmed(e.target.checked)}
                  />
                  I confirm the Page Map resolution for this keyword
                </label>
                {plan.page_map_status && STATUS_EXPLAINERS[plan.page_map_status] ? (
                  <p className="text-sm text-muted" role="status">
                    Page Map: {statusLabel(plan.page_map_status)} — {STATUS_EXPLAINERS[plan.page_map_status]}
                  </p>
                ) : null}
                {isAdmin ? (
                  <div className="flex flex-wrap gap-2">
                    <Button
                      loading={acting}
                      disabled={
                        ["review_required", "cannibalization_risk"].includes(plan.page_map_status ?? "") &&
                        !pageMapConfirmed
                      }
                      onClick={() =>
                        runGuarded("Skeleton approval", () =>
                          zeusApproveSkeleton(runId, plan.execution_plan_id, pageMapConfirmed)
                        )
                      }
                    >
                      Approve skeleton
                    </Button>
                    <Button
                      variant="danger"
                      loading={acting}
                      onClick={() =>
                        askConfirm({
                          title: "Reject this skeleton?",
                          body: `The blueprint for “${plan.keyword}” will be rejected and cannot be approved. You can pick another keyword or re-run analysis instead.`,
                          confirmLabel: "Reject skeleton",
                          label: "Skeleton rejection",
                          run: () => zeusRejectSkeleton(runId, plan.execution_plan_id),
                        })
                      }
                    >
                      Reject skeleton
                    </Button>
                  </div>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    <AdminDisabled label="Approve skeleton" reasonId={`${missionAdminReasonId}-sk-approve`} />
                    <AdminDisabled label="Reject skeleton" reasonId={`${missionAdminReasonId}-sk-reject`} />
                  </div>
                )}
              </div>
            )}
          </div>
        );
      case "fullplan":
        if (!plan) return <p className="text-sm text-muted">This job has no linked execution plan.</p>;
        return (
          <div className="space-y-4">
            <FieldList
              title="Full plan (Doc 153 Phase 2)"
              data={{
                generated: plan.full_plan.generated ? "yes" : "no",
                h1: plan.full_plan.h1,
                h2_order: plan.full_plan.h2_sections.join(" → "),
                primary_cta_type: (plan.full_plan.primary_cta as Record<string, unknown> | null)?.type ?? null,
                primary_cta_intent: (plan.full_plan.primary_cta as Record<string, unknown> | null)?.intent ?? null,
                trust_level: plan.full_plan.trust_level,
                generated_at: plan.full_plan.generated_at
                  ? new Date(plan.full_plan.generated_at).toLocaleString()
                  : null,
                validation_errors: plan.full_plan.validation_errors.length
                  ? plan.full_plan.validation_errors.map((e) => (typeof e === "string" ? e : JSON.stringify(e)))
                  : null,
              }}
            />
            {plan.plan_status === "skeleton_approved" && !plan.full_plan.generated && (
              isAdmin ? (
                <Button
                  loading={acting}
                  onClick={() => runGuarded("Full-plan generation", () => zeusGenerateFullPlan(runId, plan.execution_plan_id))}
                >
                  Generate full plan
                </Button>
              ) : (
                <AdminDisabled label="Generate full plan" reasonId={`${missionAdminReasonId}-gen`} />
              )
            )}
            {plan.plan_status === "pending_sot" && (
              isAdmin ? (
                <div className="flex flex-wrap gap-2">
                  <Button loading={acting} onClick={() => runGuarded("Full-plan approval", () => zeusApproveFullPlan(runId, plan.execution_plan_id, "approve"))}>
                    Approve full plan
                  </Button>
                  <Button
                    variant="danger"
                    loading={acting}
                    onClick={() =>
                      askConfirm({
                        title: "Reject this full plan?",
                        body: "The full plan will be rejected and returned to the approved skeleton, so a new full plan can be generated. The skeleton itself stays approved.",
                        confirmLabel: "Reject full plan",
                        label: "Full-plan rejection",
                        run: () => zeusApproveFullPlan(runId, plan.execution_plan_id, "reject"),
                      })
                    }
                  >
                    Reject full plan
                  </Button>
                </div>
              ) : (
                <div className="flex flex-wrap gap-2">
                  <AdminDisabled label="Approve full plan" reasonId={`${missionAdminReasonId}-approve`} />
                  <AdminDisabled label="Reject full plan" reasonId={`${missionAdminReasonId}-reject`} />
                </div>
              )
            )}
          </div>
        );
      case "writer":
        return mission.draft.markdown ? (
          <DraftBlock markdown={mission.draft.markdown} />
        ) : (
          <p className="text-sm text-muted">Apollo has not produced a draft yet.</p>
        );
      case "auditor":
        return mission.audit.verdict ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              <h3 className="text-sm font-semibold text-ink">Verdict</h3>
              <StatusChip variant={mission.audit.verdict === "fail" ? "danger" : mission.audit.verdict === "pass" ? "success" : "info"}>
                {statusLabel(mission.audit.verdict)}
              </StatusChip>
            </div>
            {mission.audit.summary && <p className="text-sm text-ink">{mission.audit.summary}</p>}
            {mission.audit.findings.length > 0 && (
              <ul className="space-y-2">
                {mission.audit.findings.map((finding, i) => (
                  <li key={i} className="border border-line-soft bg-canvas p-3 text-sm">
                    <span className="font-medium text-ink">{String(finding.check ?? "Finding")}</span>
                    <span className="text-muted">
                      {" "}· {String(finding.severity ?? "minor")} · {String(finding.status ?? "")} · {String(finding.scope ?? "content")}
                    </span>
                    {finding.notes ? <p className="mt-1 text-muted">{String(finding.notes)}</p> : null}
                  </li>
                ))}
              </ul>
            )}
          </div>
        ) : (
          <p className="text-sm text-muted">Artemis has not audited a draft yet.</p>
        );
      case "approval":
      case "export": {
        const draftHeadings = (mission.draft.markdown ?? "")
          .split("\n")
          .filter((line) => line.startsWith("## "))
          .map((line) => line.replace(/^##\s+/, "").trim());
        return (
          <div className="space-y-5">
            <div className="grid gap-5 lg:grid-cols-2">
              <section aria-label="Approved plan structure">
                <h3 className="text-sm font-semibold text-ink">The plan (what was promised)</h3>
                {plan ? (
                  <dl className="mt-3 space-y-2 text-sm">
                    <div><dt className="text-xs font-medium text-muted">Canonical URL</dt><dd className="mt-0.5 break-words text-ink">{plan.canonical_url ?? "—"}</dd></div>
                    <div><dt className="text-xs font-medium text-muted">H1</dt><dd className="mt-0.5 text-ink">{plan.full_plan.h1 ?? plan.skeleton.h1 ?? "—"}</dd></div>
                    <div>
                      <dt className="text-xs font-medium text-muted">Planned H2 order</dt>
                      <dd className="mt-0.5 whitespace-pre-wrap text-ink">
                        {(plan.full_plan.h2_sections.length ? plan.full_plan.h2_sections : plan.skeleton.h2_sections).join("\n") || "—"}
                      </dd>
                    </div>
                    <div><dt className="text-xs font-medium text-muted">Primary CTA</dt><dd className="mt-0.5 text-ink"><HumanValue fieldKey="primary_cta" value={plan.full_plan.primary_cta} /></dd></div>
                  </dl>
                ) : (
                  <p className="mt-2 text-sm text-muted">No linked plan for this job.</p>
                )}
              </section>
              <section aria-label="Draft structure">
                <h3 className="text-sm font-semibold text-ink">The draft (what Apollo wrote)</h3>
                <dl className="mt-3 space-y-2 text-sm">
                  <div><dt className="text-xs font-medium text-muted">Draft H2 headings</dt><dd className="mt-0.5 whitespace-pre-wrap text-ink">{draftHeadings.join("\n") || "—"}</dd></div>
                  <div><dt className="text-xs font-medium text-muted">Audit verdict</dt><dd className="mt-0.5 text-ink">{statusLabel(mission.audit.verdict)}</dd></div>
                </dl>
              </section>
            </div>
            {plan && mission.draft.markdown ? (
              <section aria-label="Plan versus draft checklist" className="border-t border-line-soft pt-4">
                <h3 className="text-sm font-semibold text-ink">Plan vs draft — checklist</h3>
                {(() => {
                  const planned = plan.full_plan.h2_sections.length ? plan.full_plan.h2_sections : plan.skeleton.h2_sections;
                  const diff = planVsDraftDiff(planned, draftHeadings);
                  const draftH1 = (mission.draft.markdown ?? "").split("\n").find((l) => l.startsWith("# "))?.replace(/^#\s+/, "").trim() ?? null;
                  const plannedH1 = plan.full_plan.h1 ?? plan.skeleton.h1;
                  const h1Ok = !plannedH1 || !draftH1 || normalizeHeading(plannedH1) === normalizeHeading(draftH1);
                  return (
                    <ul className="mt-3 space-y-1 text-sm">
                      <li>
                        <span className={h1Ok ? "font-medium text-success" : "font-medium text-danger"}>
                          {h1Ok ? "✓" : "✗"} H1 {h1Ok ? "matches the plan" : `differs — plan: “${plannedH1}”, draft: “${draftH1 ?? "none"}”`}
                        </span>
                      </li>
                      {diff.matched.map((h) => (
                        <li key={`m-${h}`}><span className="font-medium text-success">✓</span> <span className="text-ink">{h}</span> <span className="text-muted">(in both)</span></li>
                      ))}
                      {diff.missing.map((h) => (
                        <li key={`x-${h}`}><span className="font-medium text-danger">✗</span> <span className="text-ink">{h}</span> <span className="text-muted">(planned, missing from draft)</span></li>
                      ))}
                      {diff.extra.map((h) => (
                        <li key={`e-${h}`}><span aria-hidden="true">+</span> <span className="text-ink">{h}</span> <span className="text-muted">(in draft, not in plan)</span></li>
                      ))}
                      {diff.matched.length === 0 && diff.missing.length === 0 && diff.extra.length === 0 ? (
                        <li className="text-muted">No planned sections to compare yet.</li>
                      ) : null}
                    </ul>
                  );
                })()}
              </section>
            ) : null}
            <section aria-label="Final document preview">
              <h3 className="text-sm font-semibold text-ink">Final document — read before creation</h3>
              {mission.draft.markdown ? (
                <DraftBlock markdown={mission.draft.markdown} />
              ) : (
                <p className="mt-2 text-sm text-muted">No draft to preview yet.</p>
              )}
            </section>
            <div className="flex flex-wrap gap-2 border-t border-line-soft pt-4">
              {mission.job.status === "awaiting_approval" && (
                <>
                  <Button loading={acting} onClick={() => runGuarded("Article approval", () => jobAction(mission.job.id, "approve"))}>
                    Approve article
                  </Button>
                  <Button
                    variant="danger"
                    loading={acting}
                    onClick={() =>
                      askConfirm({
                        title: "Reject and cancel this article?",
                        body: "The draft will be cancelled and will not be approved or exported. This cannot be undone from here (a cancelled job can be retried).",
                        confirmLabel: "Reject & cancel",
                        label: "Article rejection",
                        run: () => jobAction(mission.job.id, "cancel"),
                      })
                    }
                  >
                    Reject &amp; cancel
                  </Button>
                </>
              )}
              {(mission.job.status === "failed" || mission.job.status === "cancelled") && (
                <Button variant="secondary" loading={acting} onClick={() => runGuarded("Job retry", () => jobAction(mission.job.id, "retry"))}>
                  Retry job
                </Button>
              )}
              {mission.job.status === "approved" && (
                <Button loading={acting} onClick={exportMarkdown}>
                  Export Markdown
                </Button>
              )}
            </div>
          </div>
        );
      }
      default:
        return <p className="text-sm text-muted">Unknown step.</p>;
    }
  }

  const activeStep: ZeusStep | undefined =
    mission?.steps.find((s) => s.key === selectedStep) ?? mission?.steps[0];

  return (
    <div className="space-y-5">
      <AnalysisProgressCard progress={analysisProgress} />
      {keywordBundlesSection}
      {recommendationsSection}
      {jobs.length === 0 ? (
        <p className="panel px-5 py-6 text-sm text-muted" role="status">
          No articles in flight yet — pick a recommended keyword above and start its writer draft,
          or create one from Analysis / Jobs and it will appear here.
        </p>
      ) : (
      <div className="max-w-xl">
        <label htmlFor="zeus-job-picker" className="block text-sm font-medium text-ink">
          Article (job)
        </label>
        <select
          id="zeus-job-picker"
          value={selectedJobId ?? ""}
          onChange={(e) => {
            setSelectedJobId(e.target.value);
            setSelectedStep("overview");
            setNotice("");
            setActionError("");
          }}
          className="mt-1 block min-h-11 w-full rounded-chip border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-accent"
        >
          {jobs.map((job) => (
            <option key={job.id} value={job.id}>
              {job.title} — {statusLabel(job.status)}
            </option>
          ))}
        </select>
      </div>
      )}

      {!selectedJobId ? null : !mission ? (
        <div className="flex justify-center py-12">
          <Spinner size="lg" />
        </div>
      ) : (
        <div className="grid items-start gap-5 lg:grid-cols-[300px_1fr]">
          <nav aria-label="Article journey steps" className="panel p-4 lg:sticky lg:top-20">
            <h2 className="text-base font-semibold text-ink">Zeus</h2>
            <p className="mt-0.5 text-xs text-muted">{mission.job.title}</p>
            <ol className="mt-4 space-y-1">
              {mission.steps.map((step) => (
                <li key={step.key}>
                  <button
                    type="button"
                    aria-current={activeStep?.key === step.key ? "step" : undefined}
                     onClick={() => {
                       revealStepRef.current = true;
                       setSelectedStep(step.key);
                     }}
                    className={`flex min-h-11 w-full items-center justify-between gap-2 rounded-chip px-3 py-2 text-left hover:bg-raised ${
                      activeStep?.key === step.key ? "bg-raised outline outline-1 outline-line" : ""
                    }`}
                  >
                    <span>
                      <span className="block text-sm font-semibold text-ink">{step.god}</span>
                      <span className="block text-xs text-muted">
                        {step.label} · {step.subtitle}
                      </span>
                    </span>
                    <StatusChip variant={stepVariant(step.status)}>
                      {statusLabel(step.status)}
                    </StatusChip>
                  </button>
                </li>
              ))}
            </ol>
          </nav>

          <div className="space-y-5">
            {activeStep && (
              <section
                ref={stepPanelRef}
                className="panel scroll-mt-24 p-6"
                aria-labelledby="zeus-step-heading"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2
                      id="zeus-step-heading"
                      tabIndex={-1}
                      className="text-lg font-semibold text-ink outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      {activeStep.god} — {activeStep.label}
                    </h2>
                    <p className="mt-0.5 text-sm text-muted">{activeStep.subtitle}</p>
                    <p className="mt-1 text-sm font-medium text-ink" role="status">
                      Your move: {yourMove(activeStep.key, mission.job.status, plan?.plan_status ?? null, activeStep.status)}
                    </p>
                  </div>
                  <Badge variant={activeStep.status === "done" ? "success" : activeStep.status === "failed" ? "danger" : "warning"}>
                    {statusLabel(activeStep.status)}
                  </Badge>
                </div>
                {actionError && (
                  <p className="mt-4 text-sm font-medium text-danger" role="alert">{actionError}</p>
                )}
                {notice && (
                  <p className="mt-4 text-sm text-success" role="status">{notice}</p>
                )}
                {acting && (
                  <p className="mt-4 text-sm text-muted" role="status" aria-live="polite">
                    {actingLabel} in progress… {formatElapsed(elapsed)} elapsed. Keep this page open
                    {actingLabel.includes("Full-plan") ? " — full plans can take several minutes and the button will look busy the whole time" : ""}.
                  </p>
                )}
                <div className="mt-5">{renderStep(activeStep)}</div>
              </section>
            )}

            {activeStep && (
              <ZeusChat
                key={mission.job.id}
                jobId={mission.job.id}
                runId={undefined}
                keyword={undefined}
                domain={undefined}
                brand={mission.job.brand}
                agent={activeStep.agent}
                god={activeStep.god}
                label={activeStep.label}
                stepKey={activeStep.key}
              />
            )}
          </div>
        </div>
      )}
      <Modal
        open={confirmRequest !== null}
        onClose={() => setConfirmRequest(null)}
        title={confirmRequest?.title ?? "Confirm"}
      >
        <div className="space-y-4">
          <p className="text-sm text-ink">{confirmRequest?.body}</p>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => setConfirmRequest(null)}>
              Keep it — cancel this
            </Button>
            <Button
              variant="danger"
              loading={acting}
              onClick={async () => {
                if (!confirmRequest) return;
                const request = confirmRequest;
                setConfirmRequest(null);
                await runGuarded(request.label, request.run);
              }}
            >
              {confirmRequest?.confirmLabel ?? "Confirm"}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
