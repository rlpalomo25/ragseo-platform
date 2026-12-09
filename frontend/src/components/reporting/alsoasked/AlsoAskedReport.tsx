"use client";

import { useSearchParams } from "next/navigation";
import { useMemo } from "react";
import { Badge } from "@/components/ui/Badge";
import { Spinner } from "@/components/ui/Spinner";
import { AiOverviewSampleNote } from "@/components/reporting/AiOverviewSample";
import {
  useAlsoAskedSearch,
  useAlsoAskedSearches,
  useAlsoAskedStatus,
} from "@/lib/hooks/useVendorSources";
import type { AlsoAskedQuestion, AlsoAskedSearchSummary } from "@/types/ingest";

const STATUS_VARIANT: Record<string, "success" | "warning" | "danger" | "info" | "default"> = {
  success: "success",
  no_results: "warning",
  error: "danger",
};

function formatDate(value: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

function SearchRow({ search, active }: { search: AlsoAskedSearchSummary; active: boolean }) {
  return (
    <li>
      <a
        href={`/reporting/also-asked?search=${encodeURIComponent(search.search_id)}`}
        aria-current={active ? "true" : undefined}
        className={`block rounded-card border px-4 py-3 transition-colors ${
          active
            ? "border-accent bg-accent-soft"
            : "border-line-soft bg-surface hover:border-line"
        }`}
      >
        <span className="flex items-center justify-between gap-3">
          <span className="min-w-0 truncate text-sm font-medium text-ink">
            {search.terms.join(", ")}
          </span>
          <Badge variant={STATUS_VARIANT[search.status] ?? "default"}>{search.status}</Badge>
        </span>
        <span className="mt-1 block text-xs text-muted">
          {search.question_count} questions · {search.ai_overview_count} AI Overview (sampled,{" "}
          {search.region.toUpperCase()}) ·{" "}
          {formatDate(search.requested_at)}
        </span>
      </a>
    </li>
  );
}

function QuestionTable({ questions }: { questions: AlsoAskedQuestion[] }) {
  const terms = useMemo(() => {
    const map = new Map<string, AlsoAskedQuestion[]>();
    for (const question of questions) {
      const list = map.get(question.term) ?? [];
      list.push(question);
      map.set(question.term, list);
    }
    return [...map.entries()];
  }, [questions]);

  if (questions.length === 0) {
    return (
      <p className="px-4 py-8 text-sm text-muted">
        This search returned no questions. A <code className="kbd">no_results</code> status is a
        real vendor answer, not an error.
      </p>
    );
  }

  return (
    <div className="space-y-8">
      {terms.map(([term, rows]) => (
        <section key={term} aria-labelledby={`term-${term}`}>
          <h3 id={`term-${term}`} className="text-sm font-semibold uppercase tracking-wide text-muted">
            {term}
          </h3>
          <ul className="mt-3 space-y-3">
            {rows.map((question) => (
              <li key={question.id} className="rounded-card border border-line-soft bg-surface p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <p className="min-w-0 text-sm font-medium text-ink">{question.question}</p>
                  <div className="flex flex-wrap gap-2">
                    <Badge variant="info">Level {question.level}</Badge>
                    {question.ai_overview && <Badge variant="success">AI Overview (sampled)</Badge>}
                  </div>
                </div>
                {question.answer_excerpt && (
                  <p className="mt-2 text-sm text-muted">{question.answer_excerpt}</p>
                )}
                <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
                  {question.answer_href && (
                    <a
                      href={question.answer_href}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="text-accent underline underline-offset-2"
                    >
                      {question.answer_page_title || "Answer source"}
                    </a>
                  )}
                  {question.ai_overview_hrefs.length > 0 && (
                    <span className="text-muted">
                      AI Overview citations:{" "}
                      {question.ai_overview_hrefs.map((href, index) => (
                        <a
                          key={href}
                          href={href}
                          target="_blank"
                          rel="noreferrer noopener"
                          className="mr-2 text-accent underline underline-offset-2"
                        >
                          {question.ai_overview_page_titles[index] || `Source ${index + 1}`}
                        </a>
                      ))}
                    </span>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

export function AlsoAskedReport() {
  const params = useSearchParams();
  const selectedId = params.get("search");
  const { data: status } = useAlsoAskedStatus();
  const { data: list, error: listError, isLoading: listLoading } = useAlsoAskedSearches();
  const selected = selectedId ?? list?.searches[0]?.search_id ?? null;
  const { data: detail, error: detailError, isLoading: detailLoading } = useAlsoAskedSearch(selected);

  return (
    <div className="space-y-6">
      {status && !status.enabled && (
        <p className="panel px-5 py-4 text-sm text-muted" role="status">
          AlsoAsked is disabled. Enable <code className="kbd">ALSOASKED_ENABLED</code> and record
          storage approval before running a search.
        </p>
      )}
      {status && status.enabled && !status.configured && (
        <p className="panel px-5 py-4 text-sm text-warning" role="status">
          No AlsoAsked API key is configured. Add <code className="kbd">ALSOASKED_API_KEY</code> to
          the backend environment.
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)]">
        <section aria-labelledby="searches-heading" className="panel p-4">
          <h2 id="searches-heading" className="text-sm font-semibold text-ink">
            Stored searches
          </h2>
          <p className="mt-1 text-xs text-muted">
            Each search is an append-only snapshot with its vendor id, checksum and request
            fingerprint.
          </p>
          {listLoading ? (
            <div className="flex justify-center py-8">
              <Spinner size="md" />
            </div>
          ) : listError ? (
            <p className="mt-4 text-sm font-medium text-danger" role="alert">
              Could not load stored searches.
            </p>
          ) : !list || list.searches.length === 0 ? (
            <p className="mt-4 text-sm text-muted">
              No AlsoAsked searches yet. Queue one from the Data Ingest page.
            </p>
          ) : (
            <ul className="mt-4 space-y-2">
              {list.searches.map((search) => (
                <SearchRow key={search.id} search={search} active={search.search_id === selected} />
              ))}
            </ul>
          )}
        </section>

        <section aria-labelledby="detail-heading" className="panel p-5">
          {!selected ? (
            <p className="text-sm text-muted">Select a stored search to inspect its questions.</p>
          ) : detailLoading ? (
            <div className="flex justify-center py-12">
              <Spinner size="lg" />
            </div>
          ) : detailError || !detail ? (
            <p className="text-sm font-medium text-danger" role="alert">
              Could not load this AlsoAsked search.
            </p>
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 id="detail-heading" className="text-lg font-semibold text-ink">
                    {detail.terms.join(", ")}
                  </h2>
                  <p className="mt-1 text-xs text-muted">
                    {detail.language} · {detail.region} · depth {detail.depth} ·{" "}
                    {detail.cached === true
                      ? `AlsoAsked cached result${detail.cached_at ? ` from ${formatDate(detail.cached_at)}` : ""}`
                      : detail.cached === false
                        ? "new AlsoAsked search"
                        : "cache status not reported"}{" "}
                    · stored {formatDate(detail.completed_at)}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Badge variant={STATUS_VARIANT[detail.status] ?? "default"}>{detail.status}</Badge>
                  <Badge variant="info">{detail.question_count} questions</Badge>
                  <Badge variant="success">{detail.ai_overview_count} AI Overview (sampled)</Badge>
                </div>
              </div>
              <AiOverviewSampleNote
                className="mt-2"
                context={{
                  provider: "AlsoAsked (Google People Also Ask)",
                  location: detail.region,
                  language: detail.language,
                  device: null,
                  observed_at: detail.completed_at ?? detail.requested_at,
                }}
              />
              <p className="mt-3 text-xs text-muted">
                Vendor search id <code className="kbd">{detail.search_id}</code>
                {detail.credits_remaining !== null && (
                  <> · {detail.credits_remaining} credits reported after the call</>
                )}
              </p>
              <div className="mt-6">
                <QuestionTable questions={detail.questions} />
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
