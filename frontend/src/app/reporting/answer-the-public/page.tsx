"use client";

import { SourceReportPlaceholder } from "@/components/reporting/SourceReportPlaceholder";

export default function AnswerThePublicReportPage() {
  return (
    <SourceReportPlaceholder
      title="Answer the Public"
      description="Question and phrase ideas from the official API. Paused until a paid plan, scoped token and storage permission are recorded."
      source="Answer the Public"
      live={false}
    />
  );
}
