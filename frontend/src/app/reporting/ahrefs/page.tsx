import { AppShell } from "@/components/layout/AppShell";
import { AhrefsReport } from "@/components/reporting/ahrefs/AhrefsReport";

export default function AhrefsReportPage() {
  return (
    <AppShell
      title="Ahrefs"
      description="Live SERP positions and keyword estimates from Ahrefs API v3. Read-only; no vendor rows are stored."
    >
      <AhrefsReport />
    </AppShell>
  );
}
