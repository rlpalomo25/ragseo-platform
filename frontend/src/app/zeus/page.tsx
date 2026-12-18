"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { StatusChip, type ChipVariant } from "@/components/ui/StatusChip";
import { useAuth } from "@/lib/hooks/useAuth";
import { createChatThread, streamChatMessage } from "@/lib/hooks/useChat";
import { useJobs, jobAction } from "@/lib/hooks/useJobs";
import {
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
import type { ZeusMission, ZeusRecommendation, ZeusStep } from "@/types/zeus";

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

function asText(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value, null, 2);
  return String(value);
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
              <dd className="mt-1 whitespace-pre-wrap break-words text-sm text-ink">{asText(value)}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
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
  brand,
  agent,
  god,
  label,
}: {
  jobId: string;
  brand: string | null;
  agent: ChatAgentType;
  god: string;
  label: string;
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
        const thread = await createChatThread(agent, chatBrand, jobId);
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
        Ask {god} <span className="font-normal text-muted">({label} agent · this article only)</span>
      </h3>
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

function RecommendationCard({
  rec,
  isAdmin,
  onChanged,
  onJobCreated,
}: {
  rec: ZeusRecommendation;
  isAdmin: boolean;
  onChanged: () => Promise<unknown>;
  onJobCreated: (jobId: string) => void;
}) {
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const plan = rec.plan;

  async function act(label: string, fn: () => Promise<unknown>) {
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
          <h3 className="text-base font-semibold text-ink">{rec.keyword}</h3>
          <p className="mt-0.5 text-xs text-muted">
            {rec.domain} · {rec.brand ?? "—"} · rank score {rec.rank_score.toFixed(1)} ·{" "}
            {rec.revenue_signal} revenue · {rec.data_confidence} confidence
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant={rec.revenue_signal === "high" ? "success" : rec.revenue_signal === "medium" ? "info" : "warning"}>
            {rec.revenue_signal}
          </Badge>
          {plan ? (
            <Badge variant="info">{plan.plan_status.replace(/_/g, " ")}</Badge>
          ) : (
            <Badge variant="warning">no plan yet</Badge>
          )}
        </div>
      </div>

      <dl className="mt-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-xs font-medium text-muted">GSC impressions</dt>
          <dd className="mt-0.5 text-ink">{rec.gsc_impressions?.toLocaleString() ?? "—"}</dd>
        </div>
        <div>
          <dt className="text-xs font-medium text-muted">GSC clicks / position</dt>
          <dd className="mt-0.5 text-ink">
            {rec.gsc_clicks ?? "—"} / {rec.gsc_position?.toFixed(1) ?? "—"}
          </dd>
        </div>
        <div>
          <dt className="text-xs font-medium text-muted">DataForSEO volume / difficulty</dt>
          <dd className="mt-0.5 text-ink">
            {rec.dataforseo_volume?.toLocaleString() ?? "—"} / {rec.dataforseo_difficulty ?? "—"}
          </dd>
        </div>
      </dl>

      {rec.analyst_insight && <p className="mt-3 text-sm text-ink">{rec.analyst_insight}</p>}
      {rec.analyst_recommendation && (
        <p className="mt-1 text-sm text-muted">{rec.analyst_recommendation}</p>
      )}

      <div className="mt-4 space-y-3 border-t border-line-soft pt-4">
        {error && (
          <p className="text-sm font-medium text-danger" role="alert">{error}</p>
        )}
        {notice && (
          <p className="text-sm text-success" role="status">{notice}</p>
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
              <p className="text-sm text-muted">Skeleton approval requires an admin.</p>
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
              <p className="text-sm text-muted">Full-plan generation requires an admin.</p>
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
              <p className="text-sm text-muted">Full-plan approval requires an admin.</p>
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
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [selectedStep, setSelectedStep] = useState<string>("overview");
  const [pageMapConfirmed, setPageMapConfirmed] = useState(false);
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const [acting, setActing] = useState(false);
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

  const runGuarded = useCallback(
    async (label: string, fn: () => Promise<unknown>) => {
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
                recRun.completed_at ? `, completed ${new Date(recRun.completed_at).toLocaleString()}` : ""
              }). Pick one — approve its plan here, then Apollo writes.`
            : "No completed analysis run yet. Run one from the Analysis page and its best keywords will appear here."}
        </p>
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
                created: mission.job.created_at ? new Date(mission.job.created_at).toLocaleString() : null,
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
          <FieldList title="Analyst signal for this keyword" data={analysis.analyst_signal} />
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
            {plan.plan_status === "skeleton" && isAdmin && (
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
                    onClick={() => runGuarded("Skeleton rejection", () => zeusRejectSkeleton(runId, plan.execution_plan_id))}
                  >
                    Reject skeleton
                  </Button>
                </div>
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
                  ? JSON.stringify(plan.full_plan.validation_errors, null, 2)
                  : null,
              }}
            />
            {isAdmin && plan.plan_status === "skeleton_approved" && !plan.full_plan.generated && (
              <Button
                loading={acting}
                onClick={() => runGuarded("Full-plan generation", () => zeusGenerateFullPlan(runId, plan.execution_plan_id))}
              >
                Generate full plan
              </Button>
            )}
            {isAdmin && plan.plan_status === "pending_sot" && (
              <div className="flex flex-wrap gap-2">
                <Button loading={acting} onClick={() => runGuarded("Full-plan approval", () => zeusApproveFullPlan(runId, plan.execution_plan_id, "approve"))}>
                  Approve full plan
                </Button>
                <Button variant="danger" loading={acting} onClick={() => runGuarded("Full-plan rejection", () => zeusApproveFullPlan(runId, plan.execution_plan_id, "reject"))}>
                  Reject full plan
                </Button>
              </div>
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
                {mission.audit.verdict.replace(/_/g, " ")}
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
                    <div><dt className="text-xs font-medium text-muted">Primary CTA</dt><dd className="mt-0.5 text-ink">{asText(plan.full_plan.primary_cta ?? null)}</dd></div>
                  </dl>
                ) : (
                  <p className="mt-2 text-sm text-muted">No linked plan for this job.</p>
                )}
              </section>
              <section aria-label="Draft structure">
                <h3 className="text-sm font-semibold text-ink">The draft (what Apollo wrote)</h3>
                <dl className="mt-3 space-y-2 text-sm">
                  <div><dt className="text-xs font-medium text-muted">Draft H2 headings</dt><dd className="mt-0.5 whitespace-pre-wrap text-ink">{draftHeadings.join("\n") || "—"}</dd></div>
                  <div><dt className="text-xs font-medium text-muted">Audit verdict</dt><dd className="mt-0.5 text-ink">{mission.audit.verdict?.replace(/_/g, " ") ?? "none yet"}</dd></div>
                </dl>
              </section>
            </div>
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
                  <Button variant="danger" loading={acting} onClick={() => runGuarded("Article rejection", () => jobAction(mission.job.id, "cancel"))}>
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
              {job.title} — {job.status}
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
                    onClick={() => setSelectedStep(step.key)}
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
                      {step.status === "unavailable" ? "n/a" : step.status}
                    </StatusChip>
                  </button>
                </li>
              ))}
            </ol>
          </nav>

          <div className="space-y-5">
            {activeStep && (
              <section className="panel p-6" aria-labelledby="zeus-step-heading">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 id="zeus-step-heading" className="text-lg font-semibold text-ink">
                      {activeStep.god} — {activeStep.label}
                    </h2>
                    <p className="mt-0.5 text-sm text-muted">{activeStep.subtitle}</p>
                  </div>
                  <Badge variant={activeStep.status === "done" ? "success" : activeStep.status === "failed" ? "danger" : "warning"}>
                    {activeStep.status === "unavailable" ? "not applicable" : activeStep.status}
                  </Badge>
                </div>
                {actionError && (
                  <p className="mt-4 text-sm font-medium text-danger" role="alert">{actionError}</p>
                )}
                {notice && (
                  <p className="mt-4 text-sm text-success" role="status">{notice}</p>
                )}
                <div className="mt-5">{renderStep(activeStep)}</div>
              </section>
            )}

            {activeStep && (
              <ZeusChat
                key={mission.job.id}
                jobId={mission.job.id}
                brand={mission.job.brand}
                agent={activeStep.agent}
                god={activeStep.god}
                label={activeStep.label}
              />
            )}
          </div>
        </div>
      )}
    </div>
  );
}
