export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("en-US").format(value);
}

export function formatDecimal(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: 0,
    maximumFractionDigits: digits,
  }).format(value);
}

export function formatDay(value: string | null | undefined): string {
  if (!value) return "—";
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
  if (!match) return value;
  const date = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
  return new Intl.DateTimeFormat("en-US", { dateStyle: "medium" }).format(date);
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function prettyLabel(value: string | null | undefined): string {
  if (!value) return "—";
  const text = value.replace(/[_-]+/g, " ").trim();
  if (!text) return "—";
  const capitalised = text.charAt(0).toUpperCase() + text.slice(1);
  return capitalised
    .replace(/\bAi\b/g, "AI")
    .replace(/\bSerp\b/g, "SERP")
    .replace(/\bSeo\b/g, "SEO")
    .replace(/\bCpc\b/g, "CPC")
    .replace(/\bDr\b/g, "DR");
}

export function domainOf(value: string | null | undefined): string {
  if (!value) return "—";
  try {
    return new URL(value).hostname.replace(/^www\./, "");
  } catch {
    return value;
  }
}

/** Only http(s) links are rendered as links; vendor text is never trusted HTML. */
export function safeHttpUrl(value: string | null | undefined): string | null {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:" ? url.toString() : null;
  } catch {
    return null;
  }
}

export function sourceLabel(source: string): string {
  if (source === "drive") return "Drive SERP";
  if (source === "explicit") return "Configured";
  if (source.startsWith("domain:")) return source.slice("domain:".length);
  return source;
}

export function difficultyVariant(
  value: number | null | undefined
): "success" | "warning" | "danger" | "info" {
  if (value === null || value === undefined) return "info";
  if (value < 30) return "success";
  if (value < 60) return "warning";
  return "danger";
}
