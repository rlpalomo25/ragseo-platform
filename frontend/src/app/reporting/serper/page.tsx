import { AppShell } from "@/components/layout/AppShell";
import { SerperReport } from "@/components/reporting/serper/SerperReport";

export default function SerperReportPage() {
  return (
    <AppShell
      eyebrow="Reporting"
      title="Serper.dev"
      description="Google People Also Ask and related-search evidence with provider and retrieval provenance."
    >
      <SerperReport />
    </AppShell>
  );
}
