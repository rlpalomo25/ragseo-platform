import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";

interface SourceReportPlaceholderProps {
  title: string;
  description: string;
  source: string;
  live: boolean;
}

/** Shared scaffold for each Reporting source page while the real layout is built. */
export function SourceReportPlaceholder({
  title,
  description,
  source,
  live,
}: SourceReportPlaceholderProps) {
  return (
    <AppShell eyebrow="Reporting" title={title} description={description}>
      <Card>
        <CardHeader className="flex flex-wrap items-center justify-between gap-3 py-4">
          <h2 className="text-base font-semibold tracking-tight text-ink">{source}</h2>
          <Badge variant={live ? "success" : "warning"}>
            {live ? "Connected" : "Not connected"}
          </Badge>
        </CardHeader>
        <CardContent>
          <p className="text-sm leading-relaxed text-muted">
            {live
              ? "Measured data is syncing in the background. The report layout for this source is the next step."
              : "This source is paused. No data is imported and no approval flags are set."}
          </p>
        </CardContent>
      </Card>
    </AppShell>
  );
}
