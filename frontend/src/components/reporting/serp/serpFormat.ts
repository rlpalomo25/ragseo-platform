export function formatDay(value: string | null | undefined): string {
  if (!value) return "—";
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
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
    .replace(/\bSeo\b/g, "SEO");
}

export function domainOf(value: string | null | undefined): string {
  if (!value) return "—";
  try {
    return new URL(value).hostname.replace(/^www\./, "");
  } catch {
    return value;
  }
}

/** Only http(s) links are rendered as links; the Drive exports are not trusted HTML. */
export function safeHttpUrl(value: string | null | undefined): string | null {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:" ? url.toString() : null;
  } catch {
    return null;
  }
}

export function typeVariant(
  value: string | null | undefined
): "default" | "success" | "warning" | "danger" | "info" {
  switch ((value ?? "").toLowerCase()) {
    case "informational":
      return "info";
    case "commercial":
      return "warning";
    case "transactional":
      return "success";
    default:
      return "default";
  }
}

export type SerpParseStatus = "parsed" | "unparsed" | "empty" | "not_provided";

export function statusLabel(status: SerpParseStatus): string {
  switch (status) {
    case "parsed":
      return "Structured analysis";
    case "empty":
      return "Empty analysis file";
    case "unparsed":
      return "Unreadable analysis";
    default:
      return "Raw exports only";
  }
}

export function dataSourceLabel(source: "analysis" | "search_exports" | "files_only"): string {
  switch (source) {
    case "analysis":
      return "Structured analysis";
    case "search_exports":
      return "Raw search exports";
    default:
      return "Source files only";
  }
}
