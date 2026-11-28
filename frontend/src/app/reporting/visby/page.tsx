"use client";

import { SourceReportPlaceholder } from "@/components/reporting/SourceReportPlaceholder";

export default function VisbyReportPage() {
  return (
    <SourceReportPlaceholder
      title="Visby"
      description="Sampled AI-visibility insights from the official MCP server. Kept separate from measured GSC and GA4 data."
      source="Visby"
      live
    />
  );
}
