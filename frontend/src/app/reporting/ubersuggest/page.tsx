"use client";

import { SourceReportPlaceholder } from "@/components/reporting/SourceReportPlaceholder";

export default function UbersuggestReportPage() {
  return (
    <SourceReportPlaceholder
      title="Ubersuggest"
      description="Estimated keyword, traffic and backlink data from the official MCP server. Paused until account consent and written permission are recorded."
      source="Ubersuggest"
      live={false}
    />
  );
}
