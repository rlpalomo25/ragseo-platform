"use client";

import { useId, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import { queueSerperSearch, useSerperSearches, useSerperStatus } from "@/lib/hooks/useSerper";

export function SourceSerperCard() {
  const { data, error, isLoading } = useSerperStatus();
  const { data: searches, mutate: mutateSearches } = useSerperSearches();
  const queryId = useId();
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const ready = Boolean(data?.enabled && data.approved && data.configured && query.trim());

  async function queue() {
    if (!ready) return;
    setBusy(true);
    setNotice("");
    setActionError("");
    try {
      const result = await queueSerperSearch({
        query: query.trim(),
        language: data?.language,
        region: data?.region,
      });
      setNotice(`Queued Serper search (task ${result.task_id}).`);
      await mutateSearches();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not queue Serper search.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel p-6" aria-labelledby="serper-heading">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 id="serper-heading" className="text-lg font-semibold text-ink">Serper.dev</h3>
          <p className="mt-1 text-sm text-muted">
            Live Google People Also Ask and related-search evidence. Serper does not provide
            search volume or CPC; no values are invented.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant={data?.enabled ? "success" : "warning"}>
            {data?.enabled ? "Enabled" : "Disabled"}
          </Badge>
          <Badge variant={data?.approved ? "success" : "warning"}>
            {data?.approved ? "Approval recorded" : "Approval required"}
          </Badge>
          <Badge variant={data?.configured ? "success" : "warning"}>
            {data?.configured ? "API key configured" : "No API key"}
          </Badge>
        </div>
      </div>

      {isLoading ? (
        <div className="mt-4"><Spinner size="sm" /></div>
      ) : error ? (
        <p className="mt-4 text-sm font-medium text-danger" role="alert">
          Could not load Serper status.
        </p>
      ) : (
        <>
          <p className="mt-4 text-sm text-muted">{data?.note}</p>
          {!data?.approved && (
            <p className="mt-2 text-sm font-medium text-warning" role="status">
              Set <code className="kbd">SERPER_STORAGE_APPROVED=true</code> only after
              recording permission to store search-result evidence.
            </p>
          )}
          <div className="mt-4 max-w-xl">
            <Input
              id={queryId}
              label="Search query"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="gutter guards"
              hint={`Locale: ${data?.language ?? "en"} / ${data?.region ?? "us"}`}
            />
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <Button onClick={queue} loading={busy} disabled={!ready} variant="secondary">
              Queue Serper search
            </Button>
          </div>
          {actionError && <p className="mt-3 text-sm font-medium text-danger" role="alert">{actionError}</p>}
          {notice && <p className="mt-3 text-sm text-success" role="status">{notice}</p>}
          {searches && searches.searches.length > 0 && (
            <div className="mt-5">
              <h4 className="text-sm font-semibold text-ink">Recent searches</h4>
              <ul className="mt-2 divide-y divide-line-soft text-sm">
                {searches.searches.slice(0, 5).map((search) => (
                  <li key={search.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                    <span className="min-w-0 truncate text-ink">
                      {search.query}
                      <span className="ml-2 text-muted">{search.result_count} results</span>
                    </span>
                    <a
                      className="text-accent underline underline-offset-2"
                      href={`/reporting/serper?search=${encodeURIComponent(search.id)}`}
                    >
                      View
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </section>
  );
}
