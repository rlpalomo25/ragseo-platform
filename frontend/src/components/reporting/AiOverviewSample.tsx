/**
 * AI Overview presence is one observation: one provider, query, location,
 * device and time. It is not a universal Google fact, so every indicator
 * shows where and when it was sampled. Unknown fields say so explicitly.
 */

export interface AiOverviewSampleContext {
  provider: string;
  location?: string | null;
  language?: string | null;
  device?: string | null;
  observed_at?: string | null;
}

function observedLabel(value: string | null | undefined): string {
  if (!value) return "time not recorded";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return value.length <= 10 ? value : date.toLocaleString();
}

export function aiOverviewSampleText(context: AiOverviewSampleContext): string {
  const location = context.location ? context.location.toUpperCase() : "location not recorded";
  const language = context.language ? `language ${context.language}` : null;
  const device = context.device ?? "device not recorded";
  return [
    `Sampled by ${context.provider}`,
    location,
    language,
    device,
    observedLabel(context.observed_at),
  ]
    .filter(Boolean)
    .join(" · ");
}

/** Short chip label: says the result belongs to this sample only. */
export function aiOverviewChipLabel(present: boolean | null | undefined): string {
  if (present === null || present === undefined) return "AI Overview not recorded";
  return present ? "AI Overview in this sample" : "No AI Overview in this sample";
}

export function AiOverviewSampleNote({
  context,
  className = "",
}: {
  context: AiOverviewSampleContext;
  className?: string;
}) {
  return (
    <p className={`text-xs leading-5 text-muted ${className}`}>
      {aiOverviewSampleText(context)}. One observation for this query, not a result every
      searcher sees.
    </p>
  );
}
