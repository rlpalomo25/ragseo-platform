"use client";

import { Spinner } from "@/components/ui/Spinner";
import { useRouterDecision } from "@/lib/hooks/useAnalysis";

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-1 text-sm leading-6 text-ink">{value || "Not available"}</dd>
    </div>
  );
}

export function AnalysisRouterDecision({ runId }: { runId: string | null }) {
  const router = useRouterDecision(runId);

  return (
    <section id="router-decision-section" className="panel border-l-4 border-warning px-5 py-5" aria-labelledby="router-decision-heading">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="router-decision-heading" className="text-sm font-semibold text-warning">
            Router Decision
          </h2>
          <p className="mt-1 text-sm text-muted">
            Doc 306 routing for brand, page type, deployment, and next-agent handoff.
          </p>
        </div>
        {router.data && (
          <span className="rounded-full bg-warning/10 px-2 py-1 text-xs font-semibold text-warning">
            {router.data.status}
          </span>
        )}
      </div>

      {router.isLoading && !router.data ? (
        <div className="mt-4 flex justify-center py-5"><Spinner /></div>
      ) : router.error ? (
        <p role="alert" className="mt-3 text-sm text-danger">
          Router Decision could not be loaded.
        </p>
      ) : !router.data || router.data.status === "unavailable" ? (
        <p className="mt-3 text-sm text-muted">
          Router Decision generation will begin after a validated Intel Pack exists.
        </p>
      ) : router.data.status === "rejected" || !router.data.batch ? (
        <div className="mt-3 rounded-card border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-ink">
          <p className="font-semibold">No validated routing decision is available.</p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {router.data.validation_errors.map((error, index) => (
              <li key={index}>{error.msg ?? error.message ?? "Validation failed."}</li>
            ))}
          </ul>
        </div>
      ) : (
        <>
          {router.data.status === "partial" && (
            <p role="status" className="mt-3 rounded-card border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-ink">
              Fallback routing was used. Page Map and cannibalization review are required before production.
            </p>
          )}
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            {router.data.batch.decisions.map((decision, index) => (
              <article key={`${decision.intel_pack_id}-${index}`} className="rounded-card border border-line-soft bg-canvas px-4 py-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                      Priority {index + 1}
                    </p>
                    <h3 className="mt-1 text-base font-semibold text-ink">{decision.keyword}</h3>
                  </div>
                  {decision.requires_human_review && (
                    <span className="rounded-full bg-warning/10 px-2 py-1 text-xs font-semibold text-warning">
                      Review required
                    </span>
                  )}
                </div>
                <dl className="mt-4 grid gap-4 sm:grid-cols-2">
                  <Field label="Intent" value={decision.intent} />
                  <Field label="Buyer state" value={decision.buyer_state} />
                  <Field label="Evaluation state" value={decision.evaluation_state} />
                  <Field label="Brand" value={decision.brand} />
                  <Field label="Page type" value={decision.page_type} />
                  <Field label="Deployment" value={decision.deployment_mode} />
                  <Field label="Canonical path" value={decision.canonical_url} />
                  <Field label="Cannibalization" value={decision.cannibalization_status} />
                  <Field label="Next agent" value={decision.next_agent} />
                  <Field label="Confidence" value={`${Math.round(decision.confidence * 100)}%`} />
                  <div className="sm:col-span-2">
                    <Field label="Reasoning" value={decision.reasoning} />
                  </div>
                </dl>
              </article>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
