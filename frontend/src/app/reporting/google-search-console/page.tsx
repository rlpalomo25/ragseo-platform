"use client";

import { SourceReportPlaceholder } from "@/components/reporting/SourceReportPlaceholder";

export default function GoogleSearchConsoleReportPage() {
  return (
    <SourceReportPlaceholder
      title="Google Search Console"
      description="Measured search performance: clicks, impressions, CTR and average position. Final and provisional days stay distinct."
      source="Google Search Console"
      live
    />
  );
}
