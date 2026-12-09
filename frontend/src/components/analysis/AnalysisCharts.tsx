"use client";

import type { AnalysisStats } from "@/types/analysis";

interface BarItem {
  label: string;
  value: number;
  color: string;
}

function HorizontalBar({ items, title }: { items: BarItem[]; title: string }) {
  const max = Math.max(...items.map((i) => i.value), 1);
  return (
    <div>
      <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">{title}</h3>
      <div className="mt-2 space-y-1.5">
        {items.map((item) => (
          <div key={item.label} className="flex items-center gap-2">
            <span className="w-28 shrink-0 text-right text-xs text-muted">{item.label}</span>
            <div className="relative h-5 flex-1 overflow-hidden rounded bg-raised">
              <div
                className="absolute inset-y-0 left-0 rounded transition-all duration-500"
                style={{
                  width: `${Math.max((item.value / max) * 100, item.value > 0 ? 2 : 0)}%`,
                  backgroundColor: item.color,
                }}
              />
            </div>
            <span className="w-10 text-right text-xs font-medium text-ink tabular-nums">
              {item.value.toLocaleString()}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

function DonutChart({
  segments,
  total,
  title,
}: {
  segments: Array<{ label: string; value: number; color: string }>;
  total: number;
  title: string;
}) {
  const size = 120;
  const stroke = 18;
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="flex flex-col items-center gap-3">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">{title}</h3>
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        className="shrink-0 -rotate-90"
        role="img"
        aria-label={`${title}: ${segments.map((s) => `${s.label} ${s.value}`).join(", ")}`}
      >
        {segments.map((seg) => {
          const pct = total > 0 ? seg.value / total : 0;
          const dash = pct * circumference;
          const gap = circumference - dash;
          const el = (
            <circle
              key={seg.label}
              cx={size / 2}
              cy={size / 2}
              r={radius}
              fill="none"
              stroke={seg.color}
              strokeWidth={stroke}
              strokeDasharray={`${dash} ${gap}`}
              strokeDashoffset={-offset}
              className="transition-all duration-500"
            />
          );
          offset += dash;
          return el;
        })}
      </svg>
      <p className="text-lg font-semibold text-ink tabular-nums">{total.toLocaleString()}</p>
      <div className="flex flex-wrap justify-center gap-x-3 gap-y-1">
        {segments.map((seg) => (
          <span key={seg.label} className="flex items-center gap-1.5 text-xs text-muted">
            <span
              className="inline-block h-2.5 w-2.5 shrink-0 rounded-full"
              style={{ backgroundColor: seg.color }}
            />
            {seg.label} ({seg.value})
          </span>
        ))}
      </div>
    </div>
  );
}

const REVENUE_COLORS: Record<string, string> = {
  high: "#22c55e",
  medium: "#3b82f6",
  low: "#94a3b8",
  conflicting: "#f59e0b",
};

const CONFIDENCE_COLORS: Record<string, string> = {
  high: "#22c55e",
  medium: "#3b82f6",
  low: "#94a3b8",
};

const FLAG_LABELS: Record<string, string> = {
  near_page_1: "Near page 1",
  high_impressions_low_ctr: "High imp / low CTR",
  ai_overview_gap: "AI Overview gap",
  content_gap: "Content gap",
  weak_serp_position: "Weak SERP position",
  priority_keyword: "Priority keyword",
};

const FLAG_COLOR = "#6366f1";

export function AnalysisCharts({ stats }: { stats: AnalysisStats }) {
  const revenueSegments = ["high", "medium", "low", "conflicting"].map((key) => ({
    label: key.charAt(0).toUpperCase() + key.slice(1),
    value: stats.revenue_distribution[key] ?? 0,
    color: REVENUE_COLORS[key] ?? "#94a3b8",
  }));
  const revenueTotal = revenueSegments.reduce((s, seg) => s + seg.value, 0);

  const confidenceSegments = ["high", "medium", "low"].map((key) => ({
    label: key.charAt(0).toUpperCase() + key.slice(1),
    value: stats.confidence_distribution[key] ?? 0,
    color: CONFIDENCE_COLORS[key] ?? "#94a3b8",
  }));
  const confidenceTotal = confidenceSegments.reduce((s, seg) => s + seg.value, 0);

  const flagItems = Object.entries(stats.flag_counts)
    .sort(([, a], [, b]) => b - a)
    .map(([flag, count]) => ({
      label: FLAG_LABELS[flag] ?? flag,
      value: count,
      color: FLAG_COLOR,
    }));

  const domainItems = stats.domain_breakdown.map((d) => ({
    label: d.brand,
    value: d.count,
    color: d.brand === "mastershield" ? "#3b82f6" : d.brand === "kleangutter" ? "#22c55e" : "#f59e0b",
  }));

  return (
    <div className="space-y-6">
      {/* KPI row */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="panel px-4 py-3">
          <p className="text-xs font-medium uppercase tracking-wide text-muted">Total impressions</p>
          <p className="mt-1 text-xl font-semibold text-ink tabular-nums">
            {stats.total_impressions.toLocaleString()}
          </p>
        </div>
        <div className="panel px-4 py-3">
          <p className="text-xs font-medium uppercase tracking-wide text-muted">Total clicks</p>
          <p className="mt-1 text-xl font-semibold text-ink tabular-nums">
            {stats.total_clicks.toLocaleString()}
          </p>
        </div>
        <div className="panel px-4 py-3">
          <p className="text-xs font-medium uppercase tracking-wide text-muted">Avg position</p>
          <p className="mt-1 text-xl font-semibold text-ink tabular-nums">
            {stats.avg_position !== null ? stats.avg_position.toFixed(1) : "—"}
          </p>
          <p className="mt-1 text-[11px] text-muted">
            Impression-weighted across{" "}
            {stats.avg_position_keyword_count !== undefined
              ? `${stats.avg_position_keyword_count.toLocaleString()} tracked keywords`
              : "tracked keywords"}
            , not the site-wide GSC average
          </p>
        </div>
        <div className="panel px-4 py-3">
          <p className="text-xs font-medium uppercase tracking-wide text-muted">Sources with data</p>
          <p className="mt-1 text-xl font-semibold text-ink tabular-nums">
            {stats.sources_with_data.length} / 8
          </p>
          <p className="mt-1 text-[11px] text-muted">
            {stats.sources_present.length} keyword-linked
          </p>
        </div>
      </div>

      {/* Charts grid */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="panel px-5 py-5">
          <div className="flex justify-around gap-6">
            <DonutChart segments={revenueSegments} total={revenueTotal} title="Revenue signal" />
            <DonutChart segments={confidenceSegments} total={confidenceTotal} title="Data confidence" />
          </div>
        </div>

        <div className="panel px-5 py-5 space-y-5">
          {flagItems.length > 0 && <HorizontalBar items={flagItems} title="Opportunity flags" />}
          {domainItems.length > 0 && <HorizontalBar items={domainItems} title="Keywords by brand" />}
        </div>
      </div>

      {stats.domain_measurements.length > 0 && (
        <section className="panel px-5 py-5" aria-labelledby="domain-measurements-heading">
          <h3 id="domain-measurements-heading" className="text-xs font-semibold uppercase tracking-wide text-muted">
            GA4 domain-level measurements
          </h3>
          <p className="mt-1 text-xs leading-5 text-muted">
            GA4 measures sessions and key events for the whole domain. These figures are
            intentionally not assigned to individual keywords.
          </p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {stats.domain_measurements.map((measurement) => (
              <div key={measurement.domain} className="rounded-card border border-line-soft bg-canvas px-4 py-3">
                <p className="text-sm font-semibold text-ink">{measurement.domain}</p>
                <p className="mt-1 text-xs text-muted">{measurement.period ?? "GA4 period unavailable"}</p>
                <dl className="mt-3 grid grid-cols-3 gap-2 text-sm">
                  <div>
                    <dt className="text-xs text-muted">Sessions</dt>
                    <dd className="font-semibold text-ink tabular-nums">{measurement.sessions.toLocaleString()}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted">Key events</dt>
                    <dd className="font-semibold text-ink tabular-nums">{measurement.key_events.toLocaleString()}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted">Days</dt>
                    <dd className="font-semibold text-ink tabular-nums">{measurement.days}</dd>
                  </div>
                </dl>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Top opportunities */}
      {stats.top_opportunities.length > 0 && (
        <div className="panel px-5 py-5">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">
            Top 10 opportunities by rank score
          </h3>
          <div className="mt-3 overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-line-soft text-left text-xs uppercase tracking-wide text-muted">
                  <th scope="col" className="px-3 py-2 font-medium">#</th>
                  <th scope="col" className="px-3 py-2 font-medium">Keyword</th>
                  <th scope="col" className="px-3 py-2 font-medium">Brand</th>
                  <th scope="col" className="px-3 py-2 font-medium">Score</th>
                  <th scope="col" className="px-3 py-2 font-medium">Revenue</th>
                  <th scope="col" className="px-3 py-2 font-medium">Confidence</th>
                  <th scope="col" className="px-3 py-2 font-medium">Flags</th>
                </tr>
              </thead>
              <tbody>
                {stats.top_opportunities.map((opp, i) => (
                  <tr key={opp.id} className="border-b border-line-soft/60">
                    <td className="px-3 py-2 text-muted tabular-nums">{i + 1}</td>
                    <td className="px-3 py-2 font-medium text-ink">{opp.keyword}</td>
                    <td className="px-3 py-2 text-muted">{opp.brand}</td>
                    <td className="px-3 py-2 font-medium text-ink tabular-nums">{opp.rank_score.toFixed(1)}</td>
                    <td className="px-3 py-2 text-muted">{opp.revenue_signal}</td>
                    <td className="px-3 py-2 text-muted">{opp.data_confidence}</td>
                    <td className="px-3 py-2">
                      <span className="text-xs text-muted">
                        {opp.flags.map((f) => FLAG_LABELS[f] ?? f).join(", ") || "—"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
