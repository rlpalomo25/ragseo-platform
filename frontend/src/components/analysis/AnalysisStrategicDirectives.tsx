"use client";

import { Spinner } from "@/components/ui/Spinner";
import { useStrategicDirectives } from "@/lib/hooks/useAnalysis";

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-1 text-sm leading-6 text-ink">{value || "Not available"}</dd>
    </div>
  );
}

export function AnalysisStrategicDirectives({ runId }: { runId: string | null }) {
  const strategist = useStrategicDirectives(runId);

  return (
    <section id="strategic-directives-section" className="panel border-l-4 border-info px-5 py-5" aria-labelledby="strategic-directives-heading">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="strategic-directives-heading" className="text-sm font-semibold text-info">
            Strategic Directives
          </h2>
          <p className="mt-1 text-sm text-muted">
            Doc 304 strategy handoff grounded in the selected Router Decision.
          </p>
        </div>
        {strategist.data && (
          <span className="rounded-full bg-info/10 px-2 py-1 text-xs font-semibold text-info">
            {strategist.data.status}
          </span>
        )}
      </div>

      {strategist.isLoading && !strategist.data ? (
        <div className="mt-4 flex justify-center py-5"><Spinner /></div>
      ) : strategist.error ? (
        <p role="alert" className="mt-3 text-sm text-danger">Strategic Directives could not be loaded.</p>
      ) : !strategist.data || strategist.data.status === "unavailable" ? (
        <p className="mt-3 text-sm text-muted">Strategist output will appear after Router Decision generation.</p>
      ) : strategist.data.status === "rejected" || !strategist.data.batch ? (
        <div className="mt-3 rounded-card border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-ink">
          <p className="font-semibold">No validated Strategic Directive is available.</p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {strategist.data.validation_errors.map((error, index) => (
              <li key={index}>{error.msg ?? error.message ?? "Validation failed."}</li>
            ))}
          </ul>
        </div>
      ) : (
        <>
          {strategist.data.status === "partial" && (
            <p role="status" className="mt-3 rounded-card border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-ink">
              Deterministic fallback directives are shown. Evidence, Page Map, and human approval remain required.
            </p>
          )}
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            {strategist.data.batch.directives.map((directive) => (
              <article key={directive.strategic_directive_id} className="rounded-card border border-line-soft bg-canvas px-4 py-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                      Priority {directive.priority} · {directive.directive_type.replaceAll("_", " ")}
                    </p>
                    <h3 className="mt-1 text-base font-semibold text-ink">{directive.keyword}</h3>
                  </div>
                  {directive.requires_human_review && (
                    <span className="rounded-full bg-warning/10 px-2 py-1 text-xs font-semibold text-warning">Review required</span>
                  )}
                </div>
                <dl className="mt-4 grid gap-4 sm:grid-cols-2">
                  <Field label="Business objective" value={directive.business_objective} />
                  <Field label="Content angle" value={directive.content_angle} />
                  <Field label="Target audience" value={directive.target_audience} />
                  <Field label="Recommended asset" value={directive.recommended_asset} />
                  <Field label="Handoff agent" value={directive.handoff_agent} />
                  <Field label="Confidence" value={`${Math.round(directive.confidence * 100)}%`} />
                  <div>
                    <dt className="text-xs font-semibold uppercase tracking-wide text-muted">Evidence requirements</dt>
                    <dd className="mt-1 text-sm leading-6 text-ink">
                      <ul className="list-disc space-y-1 pl-5">{directive.evidence_requirements.map((item) => <li key={item}>{item}</li>)}</ul>
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs font-semibold uppercase tracking-wide text-muted">Prohibited claims</dt>
                    <dd className="mt-1 text-sm leading-6 text-ink">
                      <ul className="list-disc space-y-1 pl-5">{directive.prohibited_claims.map((item) => <li key={item}>{item}</li>)}</ul>
                    </dd>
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
