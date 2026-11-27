"use client";

import { AppShell } from "@/components/layout/AppShell";
import { ExternalDataCard } from "@/components/ingest/ExternalDataCard";

export default function ExportsPage() {
  return (
    <AppShell
      eyebrow="Performance memory"
      title="Weekly Exports"
      description="Upload this week's GSC / AI-Overview / GA4 / Ubersuggest / calls / leads exports. Files are imported immediately and deduped by content hash."
    >
      <ExternalDataCard />
    </AppShell>
  );
}
