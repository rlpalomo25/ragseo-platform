import { Badge } from "@/components/ui/Badge";
import {
  AiOverviewSampleNote,
  aiOverviewChipLabel,
  type AiOverviewSampleContext,
} from "@/components/reporting/AiOverviewSample";
import { Icon } from "@/components/ui/Icon";
import { Spinner } from "@/components/ui/Spinner";
import { StatusChip } from "@/components/ui/StatusChip";
import type { SerpRunDetail, SerpRunSummary } from "@/types/serp";
import {
  dataSourceLabel,
  domainOf,
  formatDay,
  prettyLabel,
  safeHttpUrl,
  statusLabel,
  typeVariant,
} from "./serpFormat";

interface SerpRunDetailProps {
  summary: SerpRunSummary | null;
  detail?: SerpRunDetail;
  error: unknown;
  isLoading: boolean;
  onRetry: () => void;
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "The SERP run could not be read.";
}

function statusNote(run: SerpRunSummary): string | null {
  switch (run.parse_status) {
    case "parsed":
      return null;
    case "empty":
      return "The analysis file for this run is empty. Raw search exports are shown when they exist.";
    case "unparsed":
      return `The analysis file could not be read.${
        run.parse_error ? ` ${run.parse_error}` : ""
      } Raw search exports are shown when they exist.`;
    default:
      return run.data_source === "search_exports"
        ? "No structured analysis was provided for this run. The panel shows the raw search exports that were available."
        : "No structured analysis was provided for this run. The source files are listed at the bottom.";
  }
}

function ExternalLink({
  href,
  children,
  className = "",
}: {
  href: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className={`underline decoration-line-soft underline-offset-4 hover:decoration-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${className}`}
    >
      {children}
      <span className="sr-only"> (opens in a new tab)</span>
    </a>
  );
}

export function SerpRunDetailPanel({
  summary,
  detail,
  error,
  isLoading,
  onRetry,
}: SerpRunDetailProps) {
  if (!summary) {
    return (
      <section className="panel min-w-0" aria-labelledby="serp-detail-heading">
        <div className="px-5 py-12 text-center">
          <Icon name="eye" className="mx-auto h-5 w-5 text-muted" />
          <h2 id="serp-detail-heading" className="mt-2 text-sm font-semibold text-ink">
            Select a keyword run
          </h2>
          <p className="mt-1 text-sm text-muted">
            Choose a run from the list to see its SERP analysis.
          </p>
        </div>
      </section>
    );
  }

  const run = detail ?? summary;
  const note = statusNote(summary);
  const sample: AiOverviewSampleContext = {
    provider: run.sample?.provider ?? "SERP Drive analysis",
    location: run.sample?.location,
    language: run.sample?.language,
    device: run.sample?.device,
    observed_at: run.sample?.observed_at ?? run.analysis_date,
  };

  return (
    <section className="panel min-w-0" aria-labelledby="serp-detail-heading">
      <div className="border-b border-line-soft px-5 py-4">
        <p className="text-xs text-muted">
          {formatDay(run.analysis_date)} · {run.folder}
        </p>
        <h2
          id="serp-detail-heading"
          className="mt-1 text-lg font-semibold leading-tight tracking-[-0.01em] text-ink"
        >
          {run.keyword}
        </h2>
        <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-2">
          {run.parse_status === "parsed" ? (
            <Badge variant={typeVariant(run.page_type.primary_type)}>
              {prettyLabel(run.page_type.primary_type)}
            </Badge>
          ) : (
            <StatusChip variant={run.parse_status === "unparsed" ? "warning" : "neutral"}>
              {run.parse_status === "not_provided"
                ? dataSourceLabel(run.data_source)
                : statusLabel(run.parse_status)}
            </StatusChip>
          )}
          {run.parse_status === "parsed" && (
            <StatusChip variant="neutral">
              Confidence: {prettyLabel(run.page_type.confidence)}
            </StatusChip>
          )}
          <StatusChip variant={run.ai_overview_present ? "info" : "neutral"} icon="learning">
            {aiOverviewChipLabel(run.ai_overview_present)}
          </StatusChip>
          {run.requires_human_review && (
            <StatusChip variant="warning">Needs human review</StatusChip>
          )}
          <StatusChip variant="neutral">{dataSourceLabel(run.data_source)}</StatusChip>
        </div>
        <AiOverviewSampleNote context={sample} className="mt-2" />
      </div>

      {note && (
        <p
          role={summary.parse_status === "unparsed" ? "alert" : "status"}
          className="border-b border-line-soft bg-raised px-5 py-3 text-sm leading-6 text-muted"
        >
          {note}
        </p>
      )}

      {error ? (
        <div className="px-5 py-6">
          <p role="alert" className="text-sm font-medium text-danger">
            {errorMessage(error)}
          </p>
          <button
            type="button"
            onClick={onRetry}
            className="mt-3 inline-flex min-h-11 items-center gap-2 rounded-chip border border-line-soft bg-canvas px-3 text-sm font-medium text-ink hover:bg-raised focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <Icon name="retry" className="h-4 w-4" />
            Try again
          </button>
        </div>
      ) : isLoading && !detail ? (
        <div className="flex justify-center px-5 py-12">
          <Spinner />
        </div>
      ) : detail ? (
        <div className="divide-y divide-line-soft">
          {(detail.page_type.evidence.length > 0 ||
            detail.page_type.primary_type !== "unknown") && (
            <section className="px-5 py-5" aria-labelledby="serp-page-type-heading">
              <h3 id="serp-page-type-heading" className="text-sm font-semibold text-ink">
                Page type dominance
              </h3>
              <p className="mt-1 text-xs text-muted">
                {prettyLabel(detail.page_type.primary_type)} ·{" "}
                {prettyLabel(detail.page_type.confidence)} confidence
              </p>
              {detail.page_type.evidence.length > 0 && (
                <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-6 text-ink">
                  {detail.page_type.evidence.map((item, index) => (
                    <li key={`${index}-${item.slice(0, 24)}`} className="break-words">
                      {item}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}

          {(Object.keys(detail.ranking_patterns).length > 0 ||
            detail.serp_features_targeted.length > 0) && (
            <section className="px-5 py-5" aria-labelledby="serp-features-heading">
              <h3 id="serp-features-heading" className="text-sm font-semibold text-ink">
                SERP features
              </h3>
              {Object.keys(detail.ranking_patterns).length > 0 && (
                <dl className="mt-3 grid gap-x-6 gap-y-0 sm:grid-cols-2">
                  {Object.entries(detail.ranking_patterns).map(([key, value]) => (
                    <div
                      key={key}
                      className="flex items-baseline justify-between gap-3 border-b border-line-soft py-2"
                    >
                      <dt className="text-sm text-muted">{prettyLabel(key)}</dt>
                      <dd className="text-sm font-medium text-ink">{prettyLabel(value)}</dd>
                    </div>
                  ))}
                </dl>
              )}
              {detail.serp_features_targeted.length > 0 && (
                <div className="mt-3">
                  <p className="text-xs font-medium text-muted">Targeted features</p>
                  <ul className="mt-1.5 flex flex-wrap gap-1.5">
                    {detail.serp_features_targeted.map((feature) => (
                      <li
                        key={feature}
                        className="rounded-chip border border-line-soft bg-raised px-2 py-1 text-xs text-muted"
                      >
                        {prettyLabel(feature)}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          )}

          <section className="px-5 py-5" aria-labelledby="serp-pages-heading">
            <div className="flex items-baseline justify-between gap-3">
              <h3 id="serp-pages-heading" className="text-sm font-semibold text-ink">
                Top ranked pages
              </h3>
              <span className="text-xs text-muted">
                {detail.top_urls.length} {detail.top_urls.length === 1 ? "result" : "results"}
              </span>
            </div>
            {detail.top_urls.length === 0 ? (
              <p className="mt-2 text-sm text-muted">
                No ranked pages were recorded for this run.
              </p>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="data-table min-w-[560px]">
                  <caption className="sr-only">
                    Top ranked pages for {detail.keyword} on {formatDay(detail.analysis_date)}
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col" className="w-12">
                        Rank
                      </th>
                      <th scope="col">Page</th>
                      <th scope="col">Page type</th>
                      <th scope="col">Format</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.top_urls.map((row, index) => {
                      const href = safeHttpUrl(row.url);
                      const label = row.title || row.domain || row.url || "Untitled result";
                      return (
                        <tr key={`${row.url ?? row.domain ?? "row"}-${index}`}>
                          <td className="font-mono text-xs text-muted">
                            {row.rank ?? index + 1}
                          </td>
                          <td>
                            <span className="block">
                              {href ? (
                                <ExternalLink href={href} className="font-medium text-ink">
                                  {label}
                                </ExternalLink>
                              ) : (
                                <span className="font-medium text-ink">{label}</span>
                              )}
                            </span>
                            {row.domain && row.title && (
                              <span className="mt-0.5 block text-xs text-muted">
                                {row.domain}
                              </span>
                            )}
                            {row.snippet && (
                              <span className="mt-1 block text-xs leading-5 text-muted">
                                {row.snippet}
                              </span>
                            )}
                            {row.key_points.length > 0 && (
                              <details className="mt-1">
                                <summary className="cursor-pointer text-xs text-muted">
                                  Key points ({row.key_points.length})
                                </summary>
                                <ul className="mt-1 list-disc space-y-1 pl-4 text-xs leading-5 text-muted">
                                  {row.key_points.map((point, pointIndex) => (
                                    <li key={`${pointIndex}-${point.slice(0, 24)}`}>{point}</li>
                                  ))}
                                </ul>
                              </details>
                            )}
                          </td>
                          <td className="text-muted">
                            {row.page_type ? prettyLabel(row.page_type) : "—"}
                          </td>
                          <td className="text-muted">{row.content_format ?? "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {detail.content_gaps.length > 0 && (
            <section className="px-5 py-5" aria-labelledby="serp-gaps-heading">
              <h3 id="serp-gaps-heading" className="text-sm font-semibold text-ink">
                Content gaps
              </h3>
              <p className="mt-1 text-xs text-muted">
                Questions the current results do not answer well.
              </p>
              <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm leading-6 text-ink">
                {detail.content_gaps.map((gap, index) => (
                  <li key={`${index}-${gap.slice(0, 24)}`} className="break-words">
                    {gap}
                  </li>
                ))}
              </ol>
            </section>
          )}

          <section className="px-5 py-5" aria-labelledby="serp-ai-heading">
            <h3 id="serp-ai-heading" className="text-sm font-semibold text-ink">
              AI Overview
            </h3>
            <AiOverviewSampleNote context={sample} className="mt-1" />
            {detail.ai_overview.present ? (
              <>
                {detail.ai_overview.summary && (
                  <p className="mt-2 whitespace-pre-line break-words text-sm leading-6 text-ink">
                    {detail.ai_overview.summary}
                  </p>
                )}
                {(() => {
                  const citations = detail.ai_overview.citations.length
                    ? detail.ai_overview.citations
                    : detail.ai_overview.cited_sources.map((url) => ({
                        title: domainOf(url),
                        url,
                      }));
                  if (citations.length === 0) {
                    return (
                      <p className="mt-2 text-sm text-muted">
                        No citation URLs were recorded for this overview.
                      </p>
                    );
                  }
                  return (
                    <ul className="mt-3 space-y-1.5 text-sm">
                      {citations.map((citation) => {
                        const href = safeHttpUrl(citation.url);
                        return (
                          <li key={citation.url} className="leading-6">
                            {href ? (
                              <ExternalLink href={href} className="text-ink">
                                {citation.title || domainOf(href)}
                              </ExternalLink>
                            ) : (
                              <span className="text-muted">{citation.title}</span>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  );
                })()}
              </>
            ) : (
              <p className="mt-2 text-sm text-muted">
                No AI Overview was seen in this sample.
              </p>
            )}
          </section>

          {detail.competitor_coverage.length > 0 && (
            <section className="px-5 py-5" aria-labelledby="serp-competitors-heading">
              <h3 id="serp-competitors-heading" className="text-sm font-semibold text-ink">
                Competitor coverage
              </h3>
              <div className="mt-3 overflow-x-auto">
                <table className="data-table min-w-[520px]">
                  <caption className="sr-only">
                    Themes repeated across the ranked results for {detail.keyword}
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">Point</th>
                      <th scope="col" className="text-right">
                        Sources
                      </th>
                      <th scope="col" className="text-right">
                        Frequency
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.competitor_coverage.map((row, index) => (
                      <tr key={`${index}-${row.point.slice(0, 24)}`}>
                        <td>
                          <span className="block break-words text-sm text-ink">{row.point}</span>
                          {row.made_by.length > 0 && (
                            <details className="mt-1">
                              <summary className="cursor-pointer text-xs text-muted">
                                Domains ({row.made_by.length})
                              </summary>
                              <p className="mt-1 text-xs leading-5 text-muted">
                                {row.made_by.join(", ")}
                              </p>
                            </details>
                          )}
                        </td>
                        <td className="text-right font-mono text-xs text-muted">
                          {row.made_by.length}
                        </td>
                        <td className="text-right font-mono text-xs text-muted">
                          {row.frequency ?? "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {detail.dominant_formats.length > 0 && (
            <section className="px-5 py-5" aria-labelledby="serp-formats-heading">
              <h3 id="serp-formats-heading" className="text-sm font-semibold text-ink">
                Dominant formats
              </h3>
              <ul className="mt-3 divide-y divide-line-soft">
                {detail.dominant_formats.map((format) => (
                  <li key={format.format} className="py-2.5 first:pt-0 last:pb-0">
                    <div className="flex items-baseline justify-between gap-3">
                      <span className="text-sm text-ink">{format.format}</span>
                      <span className="font-mono text-xs text-muted">
                        {format.count ?? "—"}
                      </span>
                    </div>
                    {format.example_urls.length > 0 && (
                      <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted">
                        {format.example_urls.slice(0, 3).map((url) => {
                          const href = safeHttpUrl(url);
                          return href ? (
                            <ExternalLink key={url} href={href} className="text-muted">
                              {domainOf(url)}
                            </ExternalLink>
                          ) : (
                            <span key={url}>{domainOf(url)}</span>
                          );
                        })}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {detail.related_questions.length > 0 && (
            <section className="px-5 py-5" aria-labelledby="serp-questions-heading">
              <h3 id="serp-questions-heading" className="text-sm font-semibold text-ink">
                Related questions
              </h3>
              <ul className="mt-3 divide-y divide-line-soft">
                {detail.related_questions.map((question, index) => {
                  const href = safeHttpUrl(question.link);
                  return (
                    <li
                      key={`${index}-${question.question.slice(0, 24)}`}
                      className="py-2.5 first:pt-0 last:pb-0"
                    >
                      <p className="text-sm font-medium text-ink">
                        {href ? (
                          <ExternalLink href={href} className="text-ink">
                            {question.question}
                          </ExternalLink>
                        ) : (
                          question.question
                        )}
                      </p>
                      {question.type && (
                        <p className="mt-0.5 text-xs text-muted">
                          {prettyLabel(question.type)}
                        </p>
                      )}
                      {question.snippet && (
                        <p className="mt-1 text-xs leading-5 text-muted">
                          {question.snippet}
                        </p>
                      )}
                    </li>
                  );
                })}
              </ul>
            </section>
          )}

          {detail.tracked_positions.length > 0 && (
            <section className="px-5 py-5" aria-labelledby="serp-positions-heading">
              <h3 id="serp-positions-heading" className="text-sm font-semibold text-ink">
                Tracked positions
              </h3>
              <div className="mt-3 overflow-x-auto">
                <table className="data-table min-w-[440px]">
                  <caption className="sr-only">
                    First-five-page position checks for {detail.keyword}
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">Domain</th>
                      <th scope="col">Found</th>
                      <th scope="col" className="text-right">
                        Position
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.tracked_positions.map((row) => (
                      <tr key={row.domain}>
                        <td className="text-ink">{row.domain}</td>
                        <td>
                          <StatusChip variant={row.found ? "success" : "neutral"}>
                            {row.found ? "Found" : "Not found"}
                          </StatusChip>
                        </td>
                        <td className="text-right font-mono text-xs text-muted">
                          {row.position ?? "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {detail.notes && (
            <section className="px-5 py-5" aria-labelledby="serp-notes-heading">
              <h3 id="serp-notes-heading" className="text-sm font-semibold text-ink">
                Analyst notes
              </h3>
              <p className="mt-2 whitespace-pre-line break-words text-sm leading-6 text-muted">
                {detail.notes}
              </p>
            </section>
          )}

          <details className="border-t-0">
            <summary className="cursor-pointer px-5 py-3 text-sm font-medium text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
              Source files ({detail.source_files.length})
            </summary>
            <ul className="grid gap-1.5 px-5 pb-5 text-xs leading-5 text-muted sm:grid-cols-2">
              {detail.source_files.map((file) => (
                <li key={file} className="break-words">
                  {file}
                </li>
              ))}
            </ul>
          </details>
        </div>
      ) : null}
    </section>
  );
}
