import { AppShell } from "@/components/layout/AppShell";
import { DataForSeoReport } from "@/components/reporting/dataforseo/DataForSeoReport";

export default function DataForSeoReportPage() {
  return (
    <AppShell
      title="DataForSEO"
      description="Keyword volume with monthly history, CPC, competition, difficulty and ranked keywords for MasterShield, Klean Gutter and MMGG. Stored snapshots; only an admin refresh spends account balance."
    >
      <DataForSeoReport />
    </AppShell>
  );
}
