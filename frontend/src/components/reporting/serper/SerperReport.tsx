"use client";

import { useSearchParams } from "next/navigation";
import { useMemo } from "react";
import { Badge } from "@/components/ui/Badge";
import { Spinner } from "@/components/ui/Spinner";
import { useSerperSearch, useSerperSearches } from "@/lib/hooks/useSerper";

function formatDate(value: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export function SerperReport() {
  const params = useSearchParams();
  const selectedId = params.get("search");
  const { data: list, error: listError, isLoading: listLoading } = useSerperSearches();
  const selected = selectedId ?? list?.searches[0]?.id ?? null;
  const { data: detail, error: detailError, isLoading: detailLoading } = useSerperSearch(selected);
  const paa = useMemo(
    () => (detail?.results ?? []).filter((row) => row.result_type === "people_also_ask"),
    [detail],
  );
  const related = useMemo(
    () => (detail?.results ?? []).filter((row) => row.result_type === "related_search"),
    [detail],
  );

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)]">
        <section aria-labelledby="serper-searches-heading" className="panel p-4">
          <h2 id="serper-searches-heading" className="text-sm font-semibold text-ink">
            Stored searches
          </h2>
          <p className="mt-1 text-xs text-muted">
            Provider: Serper.dev · Google SERP evidence only. Volume and CPC are not included.
          </p>
          {listLoading ? (
            <div className="flex justify-center py-8"><Spinner size="md" /></div>
          ) : listError ? (
            <p className="mt-4 text-sm font-medium text-danger" role="alert">
              Could not load Serper searches.
            </p>
          ) : !list || list.searches.length === 0 ? (
            <p className="mt-4 text-sm text-muted">
              No Serper searches yet. Queue one from the Data Ingest page.
            </p>
          ) : (
            <ul className="mt-4 space-y-2">
              {list.searches.map((search) => (
                <li key={search.id}>
                  <a
                    href={`/reporting/serper?search=${encodeURIComponent(search.id)}`}
                    aria-current={search.id === selected ? "true" : undefined}
                    className={`block rounded-card border px-4 py-3 ${
                      search.id === selected
                        ? "border-accent bg-accent-soft"
                        : "border-line-soft bg-surface hover:border-line"
                    }`}
                  >
                    <span className="block truncate text-sm font-medium text-ink">{search.query}</span>
                    <span className="mt-1 block text-xs text-muted">
                      {search.result_count} results · {formatDate(search.completed_at)}
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section aria-labelledby="serper-detail-heading" className="panel p-5">
          {!selected ? (
            <p className="text-sm text-muted">Select a stored search to inspect its results.</p>
          ) : detailLoading ? (
            <div className="flex justify-center py-12"><Spinner size="lg" /></div>
          ) : detailError || !detail ? (
            <p className="text-sm font-medium text-danger" role="alert">
              Could not load this Serper search.
            </p>
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 id="serper-detail-heading" className="text-lg font-semibold text-ink">
                    {detail.query}
                  </h2>
                  <p className="mt-1 text-xs text-muted">
                    {detail.language} · {detail.region} · {formatDate(detail.completed_at)}
                  </p>
                </div>
                <Badge variant="info">{detail.result_count} results</Badge>
              </div>

              <div className="mt-6">
                <h3 className="text-sm font-semibold text-ink">People Also Ask</h3>
                {paa.length === 0 ? (
                  <p className="mt-3 text-sm text-muted">No PAA questions were returned for this query.</p>
                ) : (
                  <ul className="mt-3 space-y-3">
                    {paa.map((row) => (
                      <li key={row.id} className="rounded-card border border-line-soft bg-surface p-4">
                        <p className="text-sm font-medium text-ink">{row.question}</p>
                        {row.answer_excerpt && <p className="mt-2 text-sm text-muted">{row.answer_excerpt}</p>}
                        {row.source_url && (
                          <a
                            href={row.source_url}
                            target="_blank"
                            rel="noreferrer noopener"
                            className="mt-2 inline-block text-sm text-accent underline underline-offset-2"
                          >
                            {row.source_title || "Source result"}
                          </a>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="mt-6">
                <h3 className="text-sm font-semibold text-ink">Related searches</h3>
                {related.length === 0 ? (
                  <p className="mt-3 text-sm text-muted">No related searches were returned.</p>
                ) : (
                  <ul className="mt-3 grid gap-2 sm:grid-cols-2">
                    {related.map((row) => (
                      <li key={row.id} className="rounded-card border border-line-soft bg-surface px-4 py-3 text-sm text-ink">
                        {row.question}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
