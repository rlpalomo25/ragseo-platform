"use client";

import { AppShell } from "@/components/layout/AppShell";
import { DocList } from "@/components/docs/DocList";

export default function DocsPage() {
  return (
    <AppShell
      eyebrow="Knowledge base"
      title="Doctrine Reference"
      description="Browse, search, and cross-reference doctrine documents for Hephaestus: SEO Engine."
      fullWidth
    >
      <DocList />
    </AppShell>
  );
}
