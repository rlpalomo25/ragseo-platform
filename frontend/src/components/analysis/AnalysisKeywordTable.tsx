"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import { StatusChip } from "@/components/ui/StatusChip";
import type { KeywordFilters } from "@/lib/hooks/useAnalysis";
import type { AnalysisKeyword } from "@/types/analysis";

const REVENUE_VARIANT: Record<string, "success" | "warning" | "danger" | "neutral"> = {
  high: "success",
  medium: "neutral",
  low: "neutral",
  conflicting: "warning",
};

const FLAG_LABEL: Record<string, string> = {
  near_page_1: "Near page 1",
  high_impressions_low_ctr: "High imp / low CTR",
  ai_overview_gap: "AI Overview gap",
  content_gap: "Content gap",
  weak_serp_position: "Weak SERP",
  priority_keyword: "Priority",
};

type SortKey = "rank_score" | "keyword" | "gsc_impressions" | "gsc_position" | "gsc_clicks" | "ahrefs_volume" | "revenue_signal" | "data_confidence";

const SORT_LABELS: Record<SortKey, string> = {
  rank_score: "Score",
  keyword: "Keyword",
  gsc_impressions: "Impressions",
  gsc_position: "Position",
  gsc_clicks: "Clicks",
  ahrefs_volume: "Volume",
  revenue_signal: "Revenue",
  data_confidence: "Confidence",
};

function fmt(v: number | null, d = 0): string {
  if (v === null || v === undefined) return "—";
  return v.toLocaleString(undefined, { maximumFractionDigits: d });
}

function pct(v: number | null): string {
  if (v === null || v === undefined) return "—";
  return `${(v * 100).toFixed(1)}%`;
}

interface Props {
  keywords: AnalysisKeyword[];
  total: number;
  isLoading: boolean;
  error: unknown;
  filters: KeywordFilters;
  onFiltersChange: (filters: KeywordFilters) => void;
  onSelect: (sel: { keyword: string; domain: string }) => void;
  selected: { keyword: string; domain: string } | null;
  domains: string[];
  flagOptions: string[];
}

export function AnalysisKeywordTable({
  keywords,
  total,
  isLoading,
  error,
  filters,
  onFiltersChange,
  onSelect,
  selected,
  domains,
  flagOptions,
}: Props) {
  const [search, setSearch] = useState(filters.search ?? "");
  const sortBy = (filters.sort_by ?? "rank_score") as SortKey;
  const offset = filters.offset ?? 0;
  const limit = 50;

  const setFilter = (patch: Partial<KeywordFilters>) =>
    onFiltersChange({ ...filters, ...patch, offset: 0 });

  const setSort = (key: SortKey) => {
    onFiltersChange({ ...filters, sort_by: key, offset: 0 });
  };

  const SortHeader = ({ col, children }: { col: SortKey; children: React.ReactNode }) => (
    <th scope="col" className="px-3 py-2 font-medium">
      <button
        type="button"
        onClick={() => setSort(col)}
        className={`inline-flex items-center gap-1 hover:text-ink ${sortBy === col ? "text-ink" : ""}`}
        aria-label={`Sort by ${SORT_LABELS[col]}`}
      >
        {children}
        {sortBy === col && <span aria-hidden="true" className="text-accent">▾</span>}
      </button>
    </th>
  );

  return (
    <section className="panel min-w-0" aria-labelledby="analysis-table-heading">
      <div className="border-b border-line-soft px-5 py-4">
        <h2 id="analysis-table-heading" className="text-sm font-semibold text-ink">
          Keyword signals
        </h2>

        {/* Filter row 1 */}
        <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-5">
          <Input
            label="Search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setFilter({ search: e.target.value || undefined });
            }}
            placeholder="Filter keywords"
          />
          <label className="text-sm">
            <span className="mb-1.5 block font-medium text-ink">Domain</span>
            <select
              value={filters.domain ?? ""}
              onChange={(e) => setFilter({ domain: e.target.value || undefined })}
              className="block w-full rounded-chip border border-line bg-canvas px-3 py-2.5 text-sm text-ink focus:border-accent"
            >
              <option value="">All domains</option>
              {domains.map((d) => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
          </label>
          <label className="text-sm">
            <span className="mb-1.5 block font-medium text-ink">Revenue</span>
            <select
              value={filters.revenue_signal ?? ""}
              onChange={(e) => setFilter({ revenue_signal: e.target.value || undefined })}
              className="block w-full rounded-chip border border-line bg-canvas px-3 py-2.5 text-sm text-ink focus:border-accent"
            >
              <option value="">All signals</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
              <option value="conflicting">Conflicting</option>
            </select>
          </label>
          <label className="text-sm">
            <span className="mb-1.5 block font-medium text-ink">Confidence</span>
            <select
              value={filters.data_confidence ?? ""}
              onChange={(e) => setFilter({ data_confidence: e.target.value || undefined })}
              className="block w-full rounded-chip border border-line bg-canvas px-3 py-2.5 text-sm text-ink focus:border-accent"
            >
              <option value="">All confidence</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </label>
          <label className="text-sm">
            <span className="mb-1.5 block font-medium text-ink">Flag</span>
            <select
              value={filters.flag ?? ""}
              onChange={(e) => setFilter({ flag: e.target.value || undefined })}
              className="block w-full rounded-chip border border-line bg-canvas px-3 py-2.5 text-sm text-ink focus:border-accent"
            >
              <option value="">All flags</option>
              {flagOptions.map((f) => (
                <option key={f} value={f}>{FLAG_LABEL[f] ?? f}</option>
              ))}
            </select>
          </label>
        </div>

        {/* Filter row 2 */}
        <label className="mt-3 inline-flex items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            checked={Boolean(filters.requires_review)}
            onChange={(e) => setFilter({ requires_review: e.target.checked || undefined })}
            className="h-4 w-4 rounded border-line text-accent focus:ring-accent"
          />
          Only keywords needing human review
        </label>
      </div>

      {/* Table */}
      {isLoading && !keywords.length ? (
        <div className="flex justify-center py-10"><Spinner /></div>
      ) : error ? (
        <p role="alert" className="px-5 py-4 text-sm font-medium text-danger">
          {error instanceof Error ? error.message : "Could not load keywords."}
        </p>
      ) : keywords.length === 0 ? (
        <p className="px-5 py-8 text-sm text-muted">
          No keywords match these filters. Run an analysis or widen the filters.
        </p>
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <caption className="sr-only">
                Keyword signals with revenue, confidence, search metrics and flags.
              </caption>
              <thead>
                <tr className="border-b border-line-soft text-left text-xs uppercase tracking-wide text-muted">
                  <SortHeader col="keyword">Keyword</SortHeader>
                  <th scope="col" className="px-3 py-2 font-medium">Brand</th>
                  <SortHeader col="revenue_signal">Revenue</SortHeader>
                  <SortHeader col="data_confidence">Conf.</SortHeader>
                  <SortHeader col="rank_score">Score</SortHeader>
                  <SortHeader col="gsc_impressions">Impr.</SortHeader>
                  <SortHeader col="gsc_clicks">Clicks</SortHeader>
                  <th scope="col" className="px-3 py-2 font-medium">CTR</th>
                  <SortHeader col="gsc_position">Pos.</SortHeader>
                  <SortHeader col="ahrefs_volume">Vol.</SortHeader>
                  <th scope="col" className="px-3 py-2 font-medium">Flags</th>
                </tr>
              </thead>
              <tbody>
                {keywords.map((row) => {
                  const isSelected = selected?.keyword === row.keyword && selected?.domain === row.domain;
                  return (
                    <tr
                      key={row.id}
                      className={`cursor-pointer border-b border-line-soft/60 hover:bg-raised ${isSelected ? "bg-raised" : ""}`}
                      onClick={() => onSelect({ keyword: row.keyword, domain: row.domain })}
                    >
                      <td className="max-w-[200px] truncate px-3 py-2">
                        <button
                          type="button"
                          onClick={() => onSelect({ keyword: row.keyword, domain: row.domain })}
                          className="text-left font-medium text-ink underline-offset-2 hover:underline focus-visible:underline"
                        >
                          {row.keyword}
                        </button>
                      </td>
                      <td className="px-3 py-2 text-xs text-muted">{row.brand}</td>
                      <td className="px-3 py-2">
                        <StatusChip variant={REVENUE_VARIANT[row.revenue_signal] ?? "neutral"}>
                          {row.revenue_signal}
                        </StatusChip>
                      </td>
                      <td className="px-3 py-2 text-xs text-muted">{row.data_confidence}</td>
                      <td className="px-3 py-2 text-xs font-medium text-ink tabular-nums">
                        {row.rank_score.toFixed(0)}
                      </td>
                      <td className="px-3 py-2 text-xs text-muted tabular-nums">{fmt(row.gsc_impressions)}</td>
                      <td className="px-3 py-2 text-xs text-muted tabular-nums">{fmt(row.gsc_clicks)}</td>
                      <td className="px-3 py-2 text-xs text-muted tabular-nums">{pct(row.gsc_ctr)}</td>
                      <td className="px-3 py-2 text-xs text-muted tabular-nums">{fmt(row.gsc_position, 1)}</td>
                      <td className="px-3 py-2 text-xs text-muted tabular-nums">{fmt(row.ahrefs_volume)}</td>
                      <td className="px-3 py-2">
                        <div className="flex flex-wrap gap-1">
                          {row.flags.slice(0, 3).map((flag) => (
                            <Badge key={flag} variant="default">
                              {FLAG_LABEL[flag] ?? flag}
                            </Badge>
                          ))}
                          {row.flags.length > 3 && (
                            <span className="text-xs text-muted">+{row.flags.length - 3}</span>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex items-center justify-between border-t border-line-soft px-5 py-3">
            <p className="text-xs text-muted">
              Showing {offset + 1}–{Math.min(offset + keywords.length, total)} of {total.toLocaleString()} keywords
            </p>
            <div className="flex gap-2">
              <Button
                onClick={() => onFiltersChange({ ...filters, offset: Math.max(0, offset - limit) })}
                disabled={offset === 0}
                className="text-xs"
              >
                ← Previous
              </Button>
              <Button
                onClick={() => onFiltersChange({ ...filters, offset: offset + limit })}
                disabled={offset + limit >= total}
                className="text-xs"
              >
                Next →
              </Button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
