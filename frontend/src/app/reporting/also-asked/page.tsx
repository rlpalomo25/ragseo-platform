"use client";

import { Suspense } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Spinner } from "@/components/ui/Spinner";
import { AlsoAskedReport } from "@/components/reporting/alsoasked/AlsoAskedReport";

export default function AlsoAskedReportPage() {
  return (
    <AppShell
      title="AlsoAsked"
      description="Live Google People Also Ask questions, answers and AI Overview sources. No volume or CPC is returned by this source."
    >
      <Suspense fallback={<div className="flex justify-center py-12"><Spinner size="lg" /></div>}>
        <AlsoAskedReport />
      </Suspense>
    </AppShell>
  );
}
