/**
 * Reporting-period helpers. Each source is collected over its own window, so
 * every number shown next to another source's number must carry its dates.
 */

export interface ReportingPeriod {
  period?: string | null;
  period_start?: string | null;
  period_end?: string | null;
  window_type?: "range" | "snapshot" | string | null;
  collected_at?: string | null;
}

/** Human-readable window, e.g. "2026-11-01 to 2026-11-28" or "Observed 2026-12-08". */
export function formatPeriod(p: ReportingPeriod | null | undefined): string {
  if (!p) return "Date window not recorded";
  const { period_start: start, period_end: end, window_type: kind } = p;
  if (start && end) {
    const span = start === end ? start : `${start} to ${end}`;
    return kind === "snapshot" ? `Observed ${span}` : span;
  }
  if (p.period) return `${p.period} (exact dates not recorded)`;
  return "Date window not recorded";
}

/** Distinct dated windows among the given periods (ignores undated ones). */
export function distinctWindows(periods: Array<ReportingPeriod | null | undefined>): string[] {
  const seen = new Set<string>();
  for (const p of periods) {
    if (p?.period_start && p?.period_end) seen.add(formatPeriod(p));
  }
  return Array.from(seen).sort();
}
