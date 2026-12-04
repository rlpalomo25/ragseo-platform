"use client";

import { Spinner } from "@/components/ui/Spinner";
import { useIntelPack } from "@/lib/hooks/useAnalysis";

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-1 text-sm leading-6 text-ink">{value || "Not available"}</dd>
    </div>
  );
}

export function AnalysisIntelPack({ runId }: { runId: string | null }) {
  const intel = useIntelPack(runId);

  return (
    <section id="intel-pack-section" className="panel border-l-4 border-info px-5 py-5" aria-labelledby="intel-pack-heading">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="intel-pack-heading" className="text-sm font-semibold text-info">
            Intel Pack
          </h2>
          <p className="mt-1 text-sm text-muted">
            Doc 300 output for the next routing and strategy stage.
          </p>
        </div>
        {intel.data && (
          <span className="rounded-full bg-info/10 px-2 py-1 text-xs font-semibold text-info">
            {intel.data.status}
          </span>
        )}
      </div>

      {intel.isLoading && !intel.data ? (
        <div className="mt-4 flex justify-center py-5"><Spinner /></div>
      ) : intel.error ? (
        <p role="alert" className="mt-3 text-sm text-danger">
          Intel Pack could not be loaded.
        </p>
      ) : !intel.data || intel.data.status === "unavailable" ? (
        <p className="mt-3 text-sm text-muted">
          Intel Pack generation has not completed for this run.
        </p>
      ) : intel.data.status === "rejected" || !intel.data.batch ? (
        <div className="mt-3 rounded-card border border-warning/40 bg-warning/10 px-4 py-3 text-sm text-ink">
          <p className="font-semibold">No validated Intel Pack is available.</p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {intel.data.validation_errors.map((error, index) => (
              <li key={index}>{error.msg ?? error.message ?? "Validation failed."}</li>
            ))}
          </ul>
        </div>
      ) : (
        <>
          <div className="mt-4 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
            <span>Batch: {intel.data.batch.batch_id}</span>
            <span>Priority: {intel.data.batch.batch_priority}</span>
            <span>Schema: {intel.data.batch.schema_version}</span>
          </div>

          {intel.data.status === "partial" && (
            <p role="status" className="mt-3 rounded-card border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-ink">
              These packs use fallback fields where Analyst output was unavailable. Human review is required.
            </p>
          )}

          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            {intel.data.batch.intel_packs.map((pack, index) => (
              <article key={pack.intel_pack_id} className="rounded-card border border-line-soft bg-canvas px-4 py-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                      Priority {index + 1}
                    </p>
                    <h3 className="mt-1 text-base font-semibold text-ink">{pack.keyword}</h3>
                  </div>
                  {pack.requires_human_review && (
                    <span className="rounded-full bg-warning/10 px-2 py-1 text-xs font-semibold text-warning">
                      Review required
                    </span>
                  )}
                </div>
                <dl className="mt-4 grid gap-4">
                  <Field label="Win vector" value={pack.win_vector} />
                  <Field label="Pillar alignment" value={pack.pillar_alignment} />
                  <Field label="Competitive gap" value={pack.competitive_gap} />
                  <Field label="Revenue justification" value={pack.revenue_justification} />
                  <div className="grid gap-4 sm:grid-cols-2">
                    <Field label="Revenue signal" value={pack.revenue_signal} />
                    <Field label="Data confidence" value={pack.data_confidence} />
                    <Field label="Search volume" value={pack.search_volume} />
                    <Field label="Top competitor" value={pack.top_competitor} />
                  </div>
                  <Field
                    label="Brand deployment"
                    value={`${pack.brand_deployment_recommendation.mode}: ${pack.brand_deployment_recommendation.reason}`}
                  />
                </dl>
              </article>
            ))}
          </div>

          <details className="mt-4 rounded-card border border-line-soft px-3 py-2">
            <summary className="cursor-pointer text-sm font-semibold text-ink">
              Doctrine provenance
            </summary>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">
              {intel.data.doctrine_provenance.map((doc, index) => (
                <li key={`${doc.doc_number}-${index}`}>
                  Doc {doc.doc_number ?? "unknown"}{doc.title ? ` — ${doc.title}` : ""}
                  {doc.version ? ` (v${doc.version})` : ""}
                </li>
              ))}
            </ul>
          </details>
        </>
      )}
    </section>
  );
}
