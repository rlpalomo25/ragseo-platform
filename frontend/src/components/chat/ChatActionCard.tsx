"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { confirmChatAction } from "@/lib/hooks/useChat";
import type { ChatMessage } from "@/types/chat";

interface Props {
  threadId: string;
  message: ChatMessage;
  onConfirmed: () => void;
}

export function ChatActionCard({ threadId, message, onConfirmed }: Props) {
  const action = message.action;
  const [status, setStatus] = useState(action?.status ?? message.action_status ?? "proposed");
  const [jobId, setJobId] = useState(action?.job_id ?? message.action_job_id ?? null);
  const [error, setError] = useState(action?.error ?? null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setStatus(action?.status ?? message.action_status ?? "proposed");
    setJobId(action?.job_id ?? message.action_job_id ?? null);
    setError(action?.error ?? null);
  }, [action, message.action_status, message.action_job_id]);

  if (!action) return null;

  const deploymentBrands = action.deployment_brands ?? [];
  const extraBrands = deploymentBrands.filter((item) => item !== action.brand);

  async function handleConfirm() {
    setLoading(true);
    setError(null);
    try {
      const result = await confirmChatAction(threadId, message.id);
      setStatus("created");
      setJobId(result.job_id);
      onConfirmed();
    } catch (err) {
      setStatus("failed");
      setError(err instanceof Error ? err.message : "Could not start the writer job.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mt-3 rounded-chip border border-line-soft bg-raised p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-sm font-semibold text-ink">Ready to write: {action.keyword}</p>
          <p className="mt-1 text-xs text-muted">
            {action.page_type}
            {action.page_subtype ? ` / ${action.page_subtype}` : ""} · {action.brand} ·
            approved plan
          </p>
        </div>
        {status === "created" ? (
          <Badge variant="success">Job started</Badge>
        ) : status === "failed" ? (
          <Badge variant="danger">Not started</Badge>
        ) : status === "confirming" ? (
          <Badge variant="info">Starting…</Badge>
        ) : (
          <Badge variant="warning">Needs confirmation</Badge>
        )}
      </div>

      {extraBrands.length > 0 && (
        <p className="mt-2 text-xs text-muted">
          This plan also deploys to {extraBrands.join(", ")}. Confirming here writes the{" "}
          {action.brand} variant; other brands need their own plan run.
        </p>
      )}

      {error && (
        <p className="mt-2 text-sm font-medium text-danger" role="alert">
          {error}
        </p>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-2">
        {status === "created" && jobId ? (
          <Link
            href={`/jobs/${jobId}`}
            className="inline-flex min-h-11 items-center rounded-chip border border-line-soft bg-canvas px-3 text-sm font-semibold text-ink hover:bg-raised"
          >
            Open job
          </Link>
        ) : status === "proposed" ? (
          <Button type="button" size="sm" loading={loading} onClick={handleConfirm}>
            Start writer draft
          </Button>
        ) : null}
        <p className="text-xs text-muted">
          This starts the existing approved-plan writer pipeline. Nothing runs until you
          confirm.
        </p>
      </div>
    </div>
  );
}
