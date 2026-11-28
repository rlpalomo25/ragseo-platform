"use client";

import { SourceReportPlaceholder } from "@/components/reporting/SourceReportPlaceholder";

export default function GoogleAnalyticsReportPage() {
  return (
    <SourceReportPlaceholder
      title="Google Analytics"
      description="Measured GA4 activity: sessions, users, page views and events. Realtime snapshots stay separate from history."
      source="Google Analytics 4"
      live
    />
  );
}
