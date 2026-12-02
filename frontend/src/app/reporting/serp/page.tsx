import { AppShell } from "@/components/layout/AppShell";
import { SerpReport } from "@/components/reporting/serp/SerpReport";

export default function SerpPage() {
  return (
    <AppShell
      title="SERP"
      description="Search-result exports pulled read-only from the shared Google Drive folder."
    >
      <SerpReport />
    </AppShell>
  );
}
