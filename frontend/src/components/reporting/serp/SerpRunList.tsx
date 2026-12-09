import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { StatusChip } from "@/components/ui/StatusChip";
import type { SerpPageTypeCount, SerpRunSummary } from "@/types/serp";
import { formatDay, prettyLabel, statusLabel, dataSourceLabel, typeVariant } from "./serpFormat";

interface SerpRunListProps {
  runs: SerpRunSummary[];
  total: number;
  dates: string[];
  pageTypes: SerpPageTypeCount[];
  query: string;
  onQueryChange: (value: string) => void;
  date: string;
  onDateChange: (value: string) => void;
  pageType: string;
  onPageTypeChange: (value: string) => void;
  selectedId: string | null;
  onSelect: (runId: string) => void;
  onReset: () => void;
}

export function SerpRunList({
  runs,
  total,
  dates,
  pageTypes,
  query,
  onQueryChange,
  date,
  onDateChange,
  pageType,
  onPageTypeChange,
  selectedId,
  onSelect,
  onReset,
}: SerpRunListProps) {
  const filtered = query.trim() !== "" || date !== "all" || pageType !== "all";

  return (
    <section
      className="panel flex max-h-[60vh] min-w-0 flex-col lg:sticky lg:top-20 lg:max-h-[calc(100vh-7rem)]"
      aria-labelledby="serp-runs-heading"
    >
      <div className="border-b border-line-soft px-5 py-4">
        <div className="flex items-baseline justify-between gap-3">
          <h2 id="serp-runs-heading" className="text-sm font-semibold text-ink">
            Keyword runs
          </h2>
          <span className="text-xs text-muted">{total} total</span>
        </div>
        <p className="mt-1 text-xs leading-5 text-muted">
          One row per folder in the shared Drive export, newest first.
        </p>

        <div className="mt-4 space-y-3">
          <Input
            label="Search keywords"
            type="search"
            placeholder="Keyword or folder"
            value={query}
            onChange={(event) => onQueryChange(event.target.value)}
            autoComplete="off"
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="serp-date-filter" className="field-label">
                Run date
              </label>
              <select
                id="serp-date-filter"
                value={date}
                onChange={(event) => onDateChange(event.target.value)}
                className="h-11 w-full rounded-chip border border-line bg-raised px-3 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <option value="all">All dates</option>
                {dates.map((value) => (
                  <option key={value} value={value}>
                    {formatDay(value)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="serp-type-filter" className="field-label">
                Page type
              </label>
              <select
                id="serp-type-filter"
                value={pageType}
                onChange={(event) => onPageTypeChange(event.target.value)}
                className="h-11 w-full rounded-chip border border-line bg-raised px-3 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <option value="all">All page types</option>
                {pageTypes.map((item) => (
                  <option key={item.type} value={item.type}>
                    {prettyLabel(item.type)} ({item.count})
                  </option>
                ))}
              </select>
            </div>
          </div>
          {filtered && (
            <Button variant="ghost" size="sm" onClick={onReset}>
              Clear filters
            </Button>
          )}
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        {runs.length === 0 ? (
          <p className="px-5 py-8 text-sm text-muted">
            No runs match these filters.
          </p>
        ) : (
          <ul className="list-none">
            {runs.map((run) => {
              const selected = run.run_id === selectedId;
              return (
                <li key={run.run_id} className="border-b border-line-soft last:border-b-0">
                  <button
                    type="button"
                    onClick={() => onSelect(run.run_id)}
                    aria-pressed={selected}
                    className={`block min-h-11 w-full border-l-2 px-5 py-3.5 text-left transition-colors duration-150 motion-reduce:transition-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent ${
                      selected
                        ? "border-accent bg-raised"
                        : "border-transparent hover:bg-raised/60"
                    }`}
                  >
                    <span className="flex items-start justify-between gap-3">
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-medium text-ink">
                          {run.keyword}
                        </span>
                        <span className="mt-0.5 block break-words text-xs text-muted">
                          {formatDay(run.analysis_date)} · {run.folder}
                        </span>
                      </span>
                      <span className="flex shrink-0 flex-col items-end gap-1.5">
                        {run.parse_status === "parsed" ? (
                          <Badge variant={typeVariant(run.page_type.primary_type)}>
                            {prettyLabel(run.page_type.primary_type)}
                          </Badge>
                        ) : (
                          <StatusChip
                            variant={run.parse_status === "unparsed" ? "warning" : "neutral"}
                          >
                            {run.parse_status === "not_provided"
                              ? dataSourceLabel(run.data_source)
                              : statusLabel(run.parse_status)}
                          </StatusChip>
                        )}
                        {run.requires_human_review && (
                          <StatusChip variant="warning">Review</StatusChip>
                        )}
                      </span>
                    </span>
                    <span className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
                      <span>
                        {run.top_url_count} ranked {run.top_url_count === 1 ? "page" : "pages"}
                      </span>
                      {run.content_gap_count > 0 && (
                        <span>
                          {run.content_gap_count} {run.content_gap_count === 1 ? "gap" : "gaps"}
                        </span>
                      )}
                      {run.question_count > 0 && (
                        <span>
                          {run.question_count}{" "}
                          {run.question_count === 1 ? "question" : "questions"}
                        </span>
                      )}
                      {run.ai_overview_present && <span>AI Overview (sampled)</span>}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <div
        className="border-t border-line-soft px-5 py-3 text-xs text-muted"
        role="status"
        aria-live="polite"
      >
        Showing {runs.length} of {total} runs
      </div>
    </section>
  );
}
