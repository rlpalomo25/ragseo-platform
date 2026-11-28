"use client";

import { SourceReportPlaceholder } from "@/components/reporting/SourceReportPlaceholder";

export default function AhrefsReportPage() {
  return (
    <SourceReportPlaceholder
      title="Ahrefs"
      description="Paid backlink, rank and domain metrics from API v3. Paused until the API key, unit caps and mirroring approval are in place."
      source="Ahrefs"
      live={false}
    />
  );
}
