"use client";

import { AppShell } from "@/components/layout/AppShell";
import { DashboardContent } from "@/components/dashboard/DashboardContent";

export default function DashboardPage() {
  return (
    <AppShell
      eyebrow="Overview"
      title="Dashboard"
      description="Doctrine corpus, embedding health, and content pipeline at a glance."
    >
      <DashboardContent />
    </AppShell>
  );
}
