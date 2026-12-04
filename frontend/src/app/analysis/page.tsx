import { Suspense } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { AnalysisReport } from "@/components/analysis/AnalysisReport";

export default function AnalysisPage() {
  return (
    <AppShell
      title="Analysis"
      description="Collect every reporting source, combine it by keyword, and apply the Doc 300 rules. No LLM step runs here."
    >
      <Suspense fallback={<div className="py-12" />}>
        <AnalysisReport />
      </Suspense>
    </AppShell>
  );
}
