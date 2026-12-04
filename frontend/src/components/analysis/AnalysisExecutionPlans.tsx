"use client";

import { useState } from "react";
import { useSWRConfig } from "swr";
import { Spinner } from "@/components/ui/Spinner";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/lib/hooks/useAuth";
import {
  approveExecutionPlanSkeleton,
  useExecutionPlans,
  useRunPageMap,
} from "@/lib/hooks/useAnalysis";
import type { ExecutionPlanItem, PageMapMatchStatus } from "@/types/analysis";

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-1 text-sm leading-6 text-ink">{value || "Not available"}</dd>
    </div>
  );
}

function ApprovalBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    pending: "bg-warning/10 text-warning",
    approved: "bg-success/10 text-success",
    rejected: "bg-danger/10 text-danger",
    not_required: "bg-info/10 text-info",
  };
  return (
    <span className={`rounded-full px-2 py-1 text-xs font-semibold ${colors[status] ?? "bg-info/10 text-info"}`}>
      {status.replaceAll("_", " ")}
    </span>
  );
}

const PAGE_MAP_STYLES: Record<PageMapMatchStatus, string> = {
  matched: "bg-success/10 text-success",
  new_page: "bg-info/10 text-info",
  cannibalization_risk: "bg-danger/10 text-danger",
  review_required: "bg-warning/10 text-warning",
};

function PageMapBadge({ status }: { status: PageMapMatchStatus | null | undefined }) {
  if (!status) {
    return (
      <span className="rounded-full bg-line-soft px-2 py-1 text-xs font-semibold text-muted">
        page map unresolved
      </span>
    );
  }
  return (
    <span className={`rounded-full px-2 py-1 text-xs font-semibold ${PAGE_MAP_STYLES[status]}`}>
      page map: {status.replaceAll("_", " ")}
    </span>
  );
}

function PageMapDetail({ plan }: { plan: ExecutionPlanItem }) {
  const match = plan.page_map_match;
  if (!match) {
    return (
      <p className="mt-2 text-sm text-muted">
        Page Map matching has not run for this plan yet.
      </p>
    );
  }

  return (
    <div className="mt-3 rounded-card border border-line-soft bg-raised px-3 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <PageMapBadge status={match.status} />
        <span className="text-xs text-muted">
          {match.page_map_entry_count} pages checked
          {match.domain ? ` · ${match.domain}` : ""}
        </span>
      </div>
      <p className="mt-2 text-sm text-ink">{match.existing_content_check}</p>
      {match.canonical_url_issues.length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-danger">
          {match.canonical_url_issues.map((issue) => (
            <li key={issue}>{issue}</li>
          ))}
        </ul>
      )}
      {match.candidates.length > 0 && (
        <div className="mt-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">
            Closest Page Map candidates
          </p>
          <ul className="mt-1 space-y-1 text-xs text-ink">
            {match.candidates.map((candidate) => (
              <li key={candidate.entry_id}>
                {candidate.url} · {candidate.status} · match {Math.round(candidate.score * 100)}%
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function SkeletonDetail({ plan }: { plan: ExecutionPlanItem }) {
  const skeleton = plan.skeleton;
  if (!skeleton) {
    return <p className="mt-2 text-sm text-muted">Skeleton not yet generated.</p>;
  }

  return (
    <div className="mt-4 space-y-4">
      <div className="rounded-card border border-line-soft bg-raised px-3 py-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Intent verdict</p>
        <p className="mt-1 text-sm text-ink">{skeleton.intent_verdict}</p>
      </div>

      <dl className="grid gap-4 sm:grid-cols-2">
        <Field label="H1" value={skeleton.h1} />
        <Field label="Meta title" value={skeleton.meta_title} />
        <Field label="Win vector" value={skeleton.win_vector} />
        <Field label="Content angle" value={skeleton.content_angle} />
        <Field label="Archetype" value={`${skeleton.archetype_primary}${skeleton.archetype_secondary ? ` + ${skeleton.archetype_secondary}` : ""}`} />
        <Field label="Canonical URL" value={skeleton.canonical_url ?? plan.canonical_url ?? "Not resolved"} />
        <Field label="Existing content" value={skeleton.existing_content_check} />
      </dl>

      <PageMapDetail plan={plan} />

      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Key takeaways</p>
        <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm text-ink">
          {skeleton.key_takeaways.map((bullet, i) => (
            <li key={i}>{bullet}</li>
          ))}
        </ol>
      </div>

      {skeleton.above_fold_faqs.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">Above-fold FAQs</p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink">
            {skeleton.above_fold_faqs.map((faq) => (
              <li key={faq}>{faq}</li>
            ))}
          </ul>
        </div>
      )}

      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">H2 structure</p>
        <div className="mt-2 space-y-2">
          {skeleton.h2_sections.map((section, i) => (
            <div key={i} className="rounded-card border border-line-soft bg-canvas px-3 py-2">
              <p className="text-sm font-semibold text-ink">{section.h2}</p>
              <p className="mt-1 text-xs text-muted">
                {section.narrative_role}{section.keyword_target ? ` · ${section.keyword_target}` : ""}
              </p>
              <p className="mt-1 text-xs text-muted">{section.strategic_why}</p>
              {section.h3_subsections.length > 0 && (
                <ul className="mt-1 list-disc pl-5 text-xs text-muted">
                  {section.h3_subsections.map((h3) => (
                    <li key={h3}>{h3}</li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      </div>

      {skeleton.open_questions.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">Open questions</p>
          <ul className="mt-2 space-y-1 pl-5 text-sm text-ink">
            {skeleton.open_questions.map((question) => (
              <li
                key={question}
                className={
                  question.includes("[BLOCKS HANDOFF]")
                    ? "font-semibold text-danger"
                    : question.includes("[non-blocking]")
                      ? "text-muted"
                      : ""
                }
              >
                {question}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function ApprovalActions({ runId, plan }: { runId: string; plan: ExecutionPlanItem }) {
  const { user } = useAuth();
  const { mutate } = useSWRConfig();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmPageMap, setConfirmPageMap] = useState(false);

  if (user?.role !== "admin") return null;

  const unresolved =
    plan.page_map_status === "review_required" ||
    plan.page_map_status === "cannibalization_risk";
  const alreadyDecided =
    plan.human_approval_status === "approved" || plan.human_approval_status === "rejected";

  async function act(action: "approve" | "reject") {
    setBusy(true);
    setError(null);
    try {
      await approveExecutionPlanSkeleton(runId, plan.execution_plan_id, action, {
        page_map_confirmed: action === "approve" && unresolved ? confirmPageMap : false,
        reasons: action === "reject" ? ["Rejected from the Execution Plan UI."] : undefined,
      });
      await mutate(`/api/analysis/runs/${runId}/execution-plans`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-4 border-t border-line-soft pt-3">
      {unresolved && !alreadyDecided && (
        <label className="mb-3 flex items-start gap-2 text-sm text-ink">
          <input
            type="checkbox"
            className="mt-1"
            checked={confirmPageMap}
            onChange={(event) => setConfirmPageMap(event.target.checked)}
          />
          <span>
            I have reviewed the Page Map finding and confirm the canonical URL for this
            skeleton. This is required because the Page Map status is unresolved.
          </span>
        </label>
      )}
      {error && (
        <p role="alert" className="mb-2 text-sm text-danger">
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          variant="primary"
          size="sm"
          loading={busy}
          disabled={busy || alreadyDecided || (unresolved && !confirmPageMap)}
          onClick={() => act("approve")}
        >
          Approve skeleton
        </Button>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={busy || alreadyDecided}
          onClick={() => act("reject")}
        >
          Reject
        </Button>
      </div>
    </div>
  );
}

export function AnalysisExecutionPlans({ runId }: { runId: string | null }) {
  const plans = useExecutionPlans(runId);
  const pageMap = useRunPageMap(runId);
  const pageMapStatuses = pageMap.data ? Object.entries(pageMap.data.status_counts) : [];
  const pageMapDomains = pageMap.data ? Object.entries(pageMap.data.domain_summary) : [];

  return (
    <section id="execution-plan-section" className="panel border-l-4 border-accent px-5 py-5" aria-labelledby="execution-plan-heading">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="execution-plan-heading" className="text-sm font-semibold text-accent">
            Execution Plans
          </h2>
          <p className="mt-1 text-sm text-muted">
            Doc 153 skeleton plans grounded in approved Strategic Directives and matched against the Page Map. Requires human approval before writer handoff.
          </p>
          {pageMap.error ? (
            <p className="mt-2 text-xs text-muted">Page Map coverage could not be loaded.</p>
          ) : pageMapStatuses.length > 0 ? (
            <p className="mt-2 text-xs text-muted">
              Page Map: {pageMapStatuses.map(([status, count]) => `${count} ${status.replaceAll("_", " ")}`).join(" · ")}
              {pageMapDomains.length > 0
                ? ` · ${pageMapDomains.map(([domain, count]) => `${domain} (${count} pages)`).join(", ")}`
                : ""}
            </p>
          ) : null}
        </div>
        {plans.data && (
          <span className="rounded-full bg-accent/10 px-2 py-1 text-xs font-semibold text-accent">
            {plans.data.status}
          </span>
        )}
      </div>

      {plans.isLoading && !plans.data ? (
        <div className="mt-4 flex justify-center py-5"><Spinner /></div>
      ) : plans.error ? (
        <p role="alert" className="mt-3 text-sm text-danger">Execution Plans could not be loaded.</p>
      ) : !plans.data || plans.data.status === "unavailable" ? (
        <p className="mt-3 text-sm text-muted">Execution Plans will appear after Strategic Directive generation.</p>
      ) : plans.data.status === "rejected" || !plans.data.batch ? (
        <div className="mt-3 rounded-card border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-ink">
          <p className="font-semibold">No validated Execution Plan is available.</p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {plans.data.validation_errors.map((error, index) => (
              <li key={index}>{error.msg ?? error.message ?? "Validation failed."}</li>
            ))}
          </ul>
        </div>
      ) : (
        <>
          {plans.data.status === "partial" && (
            <p role="status" className="mt-3 rounded-card border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-ink">
              Deterministic fallback plans are shown. Human approval, evidence validation, and Page Map confirmation remain required before writer handoff.
            </p>
          )}
          <div className="mt-4 space-y-4">
            {plans.data.batch.plans.map((plan) => (
              <article key={plan.execution_plan_id} className="rounded-card border border-line-soft bg-canvas px-4 py-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                      {plan.page_type} · {plan.page_subtype.replaceAll("_", " ")} · {plan.plan_status.replaceAll("_", " ")}
                    </p>
                    <h3 className="mt-1 text-base font-semibold text-ink">{plan.keyword}</h3>
                  </div>
                  <div className="flex flex-wrap items-center justify-end gap-2">
                    <PageMapBadge status={plan.page_map_status} />
                    <ApprovalBadge status={plan.human_approval_status} />
                    {plan.requires_human_review && (
                      <span className="rounded-full bg-warning/10 px-2 py-1 text-xs font-semibold text-warning">Review required</span>
                    )}
                  </div>
                </div>

                <dl className="mt-3 grid gap-3 sm:grid-cols-4">
                  <Field label="Brand" value={plan.brand} />
                  <Field label="Deployment" value={plan.brand_deployment_mode} />
                  <Field label="Canonical URL" value={plan.canonical_url ?? "Not resolved"} />
                  <Field label="Confidence" value={`${Math.round(plan.confidence * 100)}%`} />
                </dl>

                {plan.rejection_reasons.length > 0 && (
                  <div className="mt-3 rounded-card border border-warning/40 bg-warning/10 px-3 py-2">
                    <p className="text-xs font-semibold uppercase tracking-wide text-warning">Rejection reasons</p>
                    <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-ink">
                      {plan.rejection_reasons.map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <SkeletonDetail plan={plan} />
                {runId && <ApprovalActions runId={runId} plan={plan} />}
              </article>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
