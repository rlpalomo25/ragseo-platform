import { Badge } from "@/components/ui/Badge";
import { Icon } from "@/components/ui/Icon";
import { StatusChip } from "@/components/ui/StatusChip";
import {
  AiOverviewSampleNote,
  aiOverviewChipLabel,
  type AiOverviewSampleContext,
} from "@/components/reporting/AiOverviewSample";
import type { AhrefsRun } from "@/types/ahrefsReport";
import {
  difficultyVariant,
  domainOf,
  formatDay,
  formatDecimal,
  formatNumber,
  prettyLabel,
  safeHttpUrl,
  sourceLabel,
} from "./ahrefsFormat";

interface AhrefsRunDetailProps {
  run: AhrefsRun | null;
  /** Ahrefs database country the SERP was sampled from. */
  country?: string | null;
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

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-chip border border-line-soft bg-raised px-3 py-2">
      <dt className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted">{label}</dt>
      <dd className="mt-0.5 text-sm font-semibold tabular-nums text-ink">{value}</dd>
    </div>
  );
}

/** Every Ahrefs number is a modelled third-party estimate, not first-party data. */
function EstimateMetric({ label, value }: { label: string; value: string }) {
  return <Metric label={`${label} (est.)`} value={value} />;
}

export function AhrefsRunDetail({ run, country = null }: AhrefsRunDetailProps) {
  if (!run) {
    return (
      <section className="panel min-w-0" aria-labelledby="ahrefs-detail-heading">
        <div className="px-5 py-12 text-center">
          <Icon name="eye" className="mx-auto h-5 w-5 text-muted" />
          <h2 id="ahrefs-detail-heading" className="mt-2 text-sm font-semibold text-ink">
            Select a keyword
          </h2>
          <p className="mt-1 text-sm text-muted">
            Choose a keyword from the list to see its Ahrefs SERP snapshot.
          </p>
        </div>
      </section>
    );
  }

  const { metrics, serp } = run;
  const aiOverview = serp.ai_overview;
  const sample: AiOverviewSampleContext = {
    provider: "Ahrefs SERP Overview",
    location: country,
    device: null,
    observed_at: serp.updated_at,
  };

  return (
    <section className="panel min-w-0" aria-labelledby="ahrefs-detail-heading">
      <div className="border-b border-line-soft px-5 py-4">
        <p className="text-xs text-muted">
          {run.sources.map(sourceLabel).join(" · ")} · SERP updated{" "}
          {formatDay(serp.updated_at)}
        </p>
        <h2
          id="ahrefs-detail-heading"
          className="mt-1 break-words text-lg font-semibold leading-tight tracking-[-0.01em] text-ink"
        >
          {run.keyword}
        </h2>
        <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-2">
          <Badge variant={difficultyVariant(metrics.difficulty)}>
            Difficulty {formatNumber(metrics.difficulty)} (est.)
          </Badge>
          <StatusChip variant="neutral">Volume {formatNumber(metrics.volume)} (est.)</StatusChip>
          <StatusChip variant="neutral">
            Traffic potential {formatNumber(metrics.traffic_potential)} (est.)
          </StatusChip>
          <StatusChip variant={aiOverview.present ? "info" : "neutral"} icon="learning">
            {aiOverviewChipLabel(aiOverview.present)}
          </StatusChip>
        </div>
        <AiOverviewSampleNote context={sample} className="mt-2" />
      </div>

      {run.error && (
        <p
          role="alert"
          className="border-b border-line-soft bg-raised px-5 py-3 text-sm leading-6 text-muted"
        >
          {run.error}
        </p>
      )}

      <dl className="grid gap-2 px-5 py-4 sm:grid-cols-2 lg:grid-cols-4">
        <EstimateMetric label="Global volume" value={formatNumber(metrics.global_volume)} />
        <EstimateMetric label="CPC (USD)" value={metrics.cpc === null ? "—" : `$${formatDecimal(metrics.cpc / 100, 2)}`} />
        <EstimateMetric label="Our traffic" value={formatNumber(metrics.traffic)} />
        <EstimateMetric label="Best position" value={formatNumber(metrics.best_position)} />
      </dl>
      <p className="px-5 pb-3 text-xs text-muted">
        All Ahrefs figures are modelled estimates from Ahrefs&apos; own crawl and clickstream data.
        They are not Search Console, GA4 or other measured first-party data.
      </p>

      {serp.target_positions.length > 0 && (
        <section className="border-t border-line-soft px-5 py-5" aria-labelledby="ahrefs-targets-heading">
          <h3 id="ahrefs-targets-heading" className="text-sm font-semibold text-ink">
            Tracked domains
          </h3>
          <p className="mt-1 text-xs text-muted">
            Position in this Ahrefs SERP snapshot (estimate, not a GSC average). A dash means the domain is outside the returned
            positions or has no organic data for this keyword.
          </p>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[420px] border-collapse text-left text-sm">
              <caption className="sr-only">Tracked domain positions for {run.keyword}</caption>
              <thead>
                <tr className="border-b border-line-soft text-xs uppercase tracking-[0.08em] text-muted">
                  <th scope="col" className="py-2 pr-3 font-medium">Domain</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Position (est.)</th>
                  <th scope="col" className="py-2 font-medium">Landing page</th>
                </tr>
              </thead>
              <tbody>
                {serp.target_positions.map((item) => {
                  const href = safeHttpUrl(item.url);
                  return (
                    <tr key={item.domain} className="border-b border-line-soft last:border-0">
                      <th scope="row" className="py-2.5 pr-3 font-medium text-ink">
                        {item.domain}
                        {!item.in_top_positions && (
                          <span className="ml-1.5 text-xs font-normal text-muted">
                            (outside top results)
                          </span>
                        )}
                      </th>
                      <td className="py-2.5 pr-3 tabular-nums text-ink">
                        {formatNumber(item.position)}
                      </td>
                      <td className="max-w-[18rem] truncate py-2.5 text-muted">
                        {href ? (
                          <ExternalLink href={href}>{domainOf(item.url)}</ExternalLink>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {serp.page_type.evidence.length > 0 && (
        <section className="border-t border-line-soft px-5 py-5" aria-labelledby="ahrefs-page-type-heading">
          <h3 id="ahrefs-page-type-heading" className="text-sm font-semibold text-ink">
            Page type dominance
          </h3>
          <p className="mt-1 text-xs text-muted">
            {prettyLabel(serp.page_type.primary_type)} ·{" "}
            {prettyLabel(serp.page_type.confidence)} confidence
          </p>
          <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm leading-6 text-ink">
            {serp.page_type.evidence.map((item, index) => (
              <li key={`${index}-${item.slice(0, 24)}`} className="break-words">
                {item}
              </li>
            ))}
          </ul>
        </section>
      )}

      {serp.features.length > 0 && (
        <section className="border-t border-line-soft px-5 py-5" aria-labelledby="ahrefs-features-heading">
          <h3 id="ahrefs-features-heading" className="text-sm font-semibold text-ink">
            SERP features
          </h3>
          <ul className="mt-3 flex flex-wrap gap-2">
            {serp.features.map((item) => (
              <li key={item.feature}>
                <StatusChip variant="neutral">
                  {prettyLabel(item.feature)} · {item.count}
                </StatusChip>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="border-t border-line-soft px-5 py-5" aria-labelledby="ahrefs-results-heading">
        <h3 id="ahrefs-results-heading" className="text-sm font-semibold text-ink">
          Organic results
        </h3>
        <p className="mt-1 text-xs text-muted">
          Top {serp.results.length} organic positions returned by Ahrefs SERP Overview.
        </p>
        {serp.results.length === 0 ? (
          <p className="mt-3 text-sm text-muted">No organic results were returned for this keyword.</p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[640px] border-collapse text-left text-sm">
              <caption className="sr-only">Organic SERP results for {run.keyword}</caption>
              <thead>
                <tr className="border-b border-line-soft text-xs uppercase tracking-[0.08em] text-muted">
                  <th scope="col" className="py-2 pr-3 font-medium">#</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Result</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Type</th>
                  <th scope="col" className="py-2 pr-3 font-medium">DR (est.)</th>
                  <th scope="col" className="py-2 font-medium">Traffic (est.)</th>
                </tr>
              </thead>
              <tbody>
                {serp.results.map((item, index) => {
                  const href = safeHttpUrl(item.url);
                  return (
                    <tr
                      key={`${item.position ?? index}-${item.url ?? index}`}
                      className="border-b border-line-soft align-top last:border-0"
                    >
                      <td className="py-2.5 pr-3 tabular-nums text-ink">{formatNumber(item.position)}</td>
                      <td className="max-w-[26rem] py-2.5 pr-3">
                        <p className="truncate font-medium text-ink">
                          {href ? (
                            <ExternalLink href={href}>{item.title || domainOf(item.url)}</ExternalLink>
                          ) : (
                            item.title || "Untitled result"
                          )}
                        </p>
                        <p className="truncate text-xs text-muted">
                          {item.domain ?? domainOf(item.url)}
                          {item.is_target && (
                            <span className="ml-1.5 font-medium text-accent">Tracked domain</span>
                          )}
                        </p>
                      </td>
                      <td className="py-2.5 pr-3 text-xs text-muted">
                        {item.type.length > 0 ? item.type.map(prettyLabel).join(", ") : "—"}
                      </td>
                      <td className="py-2.5 pr-3 tabular-nums text-ink">
                        {formatDecimal(item.domain_rating)}
                      </td>
                      <td className="py-2.5 tabular-nums text-ink">{formatNumber(item.traffic)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {aiOverview.present && (
        <section className="border-t border-line-soft px-5 py-5" aria-labelledby="ahrefs-ai-heading">
          <h3 id="ahrefs-ai-heading" className="text-sm font-semibold text-ink">
            AI Overview sources
          </h3>
          <p className="mt-1 text-xs text-muted">
            Ahrefs flagged an AI Overview in its sample of this SERP. Sources are the result URLs it
            attributes to the overview.
          </p>
          <AiOverviewSampleNote context={sample} className="mt-1" />
          {aiOverview.urls.length === 0 ? (
            <p className="mt-3 text-sm text-muted">No source URLs were returned.</p>
          ) : (
            <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm leading-6 text-ink">
              {aiOverview.urls.map((url) => {
                const href = safeHttpUrl(url);
                return (
                  <li key={url} className="break-words">
                    {href ? <ExternalLink href={href}>{url}</ExternalLink> : url}
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      )}
    </section>
  );
}
