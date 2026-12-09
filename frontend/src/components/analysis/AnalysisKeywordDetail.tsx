"use client";

import { Badge } from "@/components/ui/Badge";
import { Spinner } from "@/components/ui/Spinner";
import { AiOverviewSampleNote } from "@/components/reporting/AiOverviewSample";
import { distinctWindows, formatPeriod, type ReportingPeriod } from "@/lib/reportingPeriod";
import { useKeywordDetail } from "@/lib/hooks/useAnalysis";

const REVENUE_VARIANT: Record<string, "success" | "info" | "warning" | "default"> = {
  high: "success",
  medium: "info",
  low: "default",
  conflicting: "warning",
};

const FLAG_LABEL: Record<string, string> = {
  near_page_1: "Near page 1",
  high_impressions_low_ctr: "High impressions, low CTR",
  ai_overview_gap: "AI Overview gap",
  content_gap: "Content gap",
  weak_serp_position: "Weak SERP position",
  priority_keyword: "Priority keyword",
};

function fmt(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined) return "—";
  return value.toLocaleString(undefined, { maximumFractionDigits: digits });
}

function pct(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return `${(value * 100).toFixed(1)}%`;
}

function SourceBlock({
  name,
  rows,
  period,
}: {
  name: string;
  rows: Array<[string, string]>;
  period?: ReportingPeriod | null;
}) {
  return (
    <div className="px-5 py-4">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">{name}</h3>
      <p className="mt-0.5 text-[11px] text-muted">Data window: {formatPeriod(period)}</p>
      <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
        {rows.map(([label, value]) => (
          <div key={label} className="flex justify-between gap-3">
            <dt className="text-muted">{label}</dt>
            <dd className="text-right font-medium text-ink">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function ProvenanceTag({ value }: { value: string | null | undefined }) {
  if (!value) return null;
  return (
    <span className="ml-2 rounded bg-raised px-1.5 py-0.5 text-[10px] font-medium text-muted">
      {value}
    </span>
  );
}

export function AnalysisKeywordDetail({
  runId,
  selected,
}: {
  runId: string | null;
  selected: { keyword: string; domain: string } | null;
}) {
  const { data, error, isLoading } = useKeywordDetail(
    runId,
    selected?.keyword ?? null,
    selected?.domain ?? null
  );

  if (!selected) {
    return (
      <section className="panel px-5 py-6" aria-live="polite">
        <h2 className="text-sm font-semibold text-ink">Keyword detail</h2>
        <p className="mt-2 text-sm text-muted">Select a keyword to see each source&apos;s evidence.</p>
      </section>
    );
  }

  if (isLoading && !data) {
    return (
      <section className="panel flex justify-center px-5 py-8" aria-live="polite">
        <Spinner />
      </section>
    );
  }

  if (error) {
    return (
      <section className="panel px-5 py-6" aria-live="polite">
        <p role="alert" className="text-sm font-medium text-danger">
          {error instanceof Error ? error.message : "Could not load keyword detail."}
        </p>
      </section>
    );
  }

  if (!data) return null;

  return (
    <section className="panel min-w-0" aria-labelledby="analysis-detail-heading">
      {/* Header */}
      <div className="border-b border-line-soft px-5 py-4">
        <h2 id="analysis-detail-heading" className="text-sm font-semibold text-ink">
          {data.keyword}
        </h2>
        <p className="mt-1 text-xs text-muted">
          {data.domain} · {data.brand} · rank score {fmt(data.rank_score, 1)}
          {data.already_on_roster && (
            <span className="ml-2 rounded bg-warning/10 px-1.5 py-0.5 text-[10px] font-semibold text-warning">
              ON ROSTER
            </span>
          )}
        </p>
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <Badge variant={REVENUE_VARIANT[data.revenue_signal] ?? "default"}>
            Revenue: {data.revenue_signal}
          </Badge>
          <Badge variant="info">Confidence: {data.data_confidence}</Badge>
          {data.requires_human_review && <Badge variant="warning">Human review</Badge>}
          {data.flags.map((flag) => (
            <Badge key={flag} variant="default">{FLAG_LABEL[flag] ?? flag}</Badge>
          ))}
        </div>
      </div>

      {/* Revenue reason */}
      <div className="border-b border-line-soft px-5 py-4">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">Why this revenue signal</h3>
        <p className="mt-1 text-sm leading-6 text-ink">{data.revenue_signal_reason}</p>
      </div>

      {/* Analyst insight + recommendation */}
      {(data.analyst_insight || data.analyst_recommendation) && (
        <div className="border-b border-line-soft px-5 py-4 bg-accent/5">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-accent">Analyst</h3>
          {data.analyst_insight && (
            <p className="mt-1 text-sm font-medium leading-6 text-ink">{data.analyst_insight}</p>
          )}
          {data.analyst_recommendation && (
            <p className="mt-1 text-sm leading-6 text-muted">{data.analyst_recommendation}</p>
          )}
        </div>
      )}

      {/* Source blocks */}
      <div className="divide-y divide-line-soft">
        {(() => {
          const windows = distinctWindows(
            [data.gsc, data.ga4, data.serp, data.ahrefs, data.ubersuggest, data.dataforseo, data.visby, data.leads, data.calls]
              .map((section) => section?.period)
          );
          if (windows.length < 2) return null;
          return (
            <p className="px-5 py-3 text-xs leading-5 text-warning" role="note">
              These sources were collected over different date windows ({windows.join("; ")}).
              Compare them with care; they are not synchronised.
            </p>
          );
        })()}

        {!data.gsc && !data.serp && !data.ahrefs && !data.ga4 && !data.ubersuggest && !data.dataforseo && !data.visby && !data.leads && !data.calls && (
          <p className="px-5 py-4 text-sm text-muted">No source returned evidence for this keyword.</p>
        )}

        {data.gsc && (
          <div>
            <SourceBlock
              name="Google Search Console"
              period={data.gsc.period}
              rows={[
                ["Clicks", fmt(data.gsc.clicks)],
                ["Impressions", fmt(data.gsc.impressions)],
                ["CTR", pct(data.gsc.ctr)],
                ["Avg position", fmt(data.gsc.position, 1)],
              ]}
            />
            {data.gsc.pages && data.gsc.pages.length > 0 && (
              <div className="px-5 pb-4">
                <p className="text-xs font-medium text-muted">Ranking pages</p>
                <ul className="mt-1 space-y-0.5 text-xs text-ink">
                  {data.gsc.pages.map((page) => (
                    <li key={page} className="truncate">{page}</li>
                  ))}
                </ul>
              </div>
            )}
            <div className="px-5 pb-2">
              <ProvenanceTag value={data.gsc.provenance} />
            </div>
          </div>
        )}

        {data.ga4 && (
          <div>
            <SourceBlock
              name="Google Analytics 4"
              period={data.ga4.period}
              rows={[
                ["Sessions", fmt(data.ga4.sessions)],
                ["Key events (not leads)", fmt(data.ga4.conversions)],
                ["Key event rate", pct(data.ga4.conversion_rate)],
              ]}
            />
            <div className="px-5 pb-2">
              <ProvenanceTag value={data.ga4.provenance} />
            </div>
          </div>
        )}

        {data.serp && (
          <div>
            <SourceBlock
              name="SERP Analysis"
              period={data.serp.period}
              rows={[
                ["Page type", data.serp.page_type ?? "—"],
                ["Our position", fmt(data.serp.our_position)],
                ["Top competitor", data.serp.top_competitor ?? "—"],
                [
                  "AI Overview",
                  data.serp.ai_overview === null || data.serp.ai_overview === undefined
                    ? "Not recorded"
                    : data.serp.ai_overview
                      ? "In this sample"
                      : "Not in this sample",
                ],
                ["Questions", fmt(data.serp.question_count)],
              ]}
            />
            {data.serp.content_gaps && data.serp.content_gaps.length > 0 && (
              <div className="px-5 pb-4">
                <p className="text-xs font-medium text-muted">Content gaps</p>
                <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm leading-6 text-ink">
                  {data.serp.content_gaps.map((gap) => (
                    <li key={gap}>{gap}</li>
                  ))}
                </ul>
              </div>
            )}
            <AiOverviewSampleNote
              className="px-5 pb-2"
              context={{
                provider: "SERP Drive analysis",
                observed_at: data.serp.period?.period_end ?? null,
              }}
            />
            <div className="px-5 pb-2">
              <ProvenanceTag value={data.serp.provenance} />
            </div>
          </div>
        )}

        {data.ahrefs && (
          <div>
            <SourceBlock
              name="Ahrefs (estimates)"
              period={data.ahrefs.period}
              rows={[
                ["Volume (est.)", fmt(data.ahrefs.volume)],
                ["Difficulty (est.)", fmt(data.ahrefs.difficulty, 1)],
                ["Traffic potential (est.)", fmt(data.ahrefs.traffic_potential)],
                ["Trend (est.)", data.ahrefs.trend ?? "—"],
              ]}
            />
            <div className="px-5 pb-2">
              <ProvenanceTag value={data.ahrefs.provenance} />
            </div>
          </div>
        )}

        {data.ubersuggest && (
          <div>
            <SourceBlock
              name="Ubersuggest"
              period={data.ubersuggest.period}
              rows={[
                ["Volume", fmt(data.ubersuggest.volume)],
                ["Difficulty", fmt(data.ubersuggest.difficulty, 1)],
                ["Trend", data.ubersuggest.trend ?? "—"],
              ]}
            />
            <div className="px-5 pb-2">
              <ProvenanceTag value={data.ubersuggest.provenance} />
            </div>
          </div>
        )}

        {data.dataforseo && (
          <div>
            <SourceBlock
              name="DataForSEO (est.)"
              period={data.dataforseo.period}
              rows={[
                ["Volume (12-mo avg)", fmt(data.dataforseo.volume)],
                ["Difficulty", fmt(data.dataforseo.difficulty, 1)],
                ["CPC (USD)", fmt(data.dataforseo.cpc, 2)],
                ["Trend", data.dataforseo.trend ?? "—"],
              ]}
            />
            <div className="px-5 pb-2">
              <ProvenanceTag value={data.dataforseo.provenance} />
            </div>
          </div>
        )}

        {data.visby && (
          <div>
            <SourceBlock
              name="Visby AI"
              period={data.visby.period}
              rows={[
                ["AI visibility", fmt(data.visby.ai_visibility, 1)],
                ["Citation count", fmt(data.visby.citation_count)],
              ]}
            />
            <div className="px-5 pb-2">
              <ProvenanceTag value={data.visby.provenance} />
            </div>
          </div>
        )}

        {data.leads && (
          <div>
            <SourceBlock
              name="Leads"
              period={data.leads.period}
              rows={[["Lead count", fmt(data.leads.count)]]}
            />
            <div className="px-5 pb-2">
              <ProvenanceTag value={data.leads.provenance} />
            </div>
          </div>
        )}

        {data.calls && (
          <div>
            <SourceBlock
              name="Call Tracking"
              period={data.calls.period}
              rows={[["Call count", fmt(data.calls.count)]]}
            />
            <div className="px-5 pb-2">
              <ProvenanceTag value={data.calls.provenance} />
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
