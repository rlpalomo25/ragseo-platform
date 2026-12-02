"use client";

import { useCallback, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Spinner } from "@/components/ui/Spinner";
import { Badge } from "@/components/ui/Badge";
import { StatusChip } from "@/components/ui/StatusChip";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { useAuth } from "@/lib/hooks/useAuth";
import {
  recomputeSnapshots,
  useFlags,
  usePublications,
} from "@/lib/hooks/useLearning";
import {
  FLAG_LABELS,
  flagBadgeVariant,
  type PerformanceSignal,
  type Publication,
} from "@/types/learning";

export default function LearningPage() {
  return (
    <AppShell
      eyebrow="Feedback loop"
      title="Performance"
      description="Published content, ranking signals and performance memory recalled into future briefs."
    >
      <LearningContent />
    </AppShell>
  );
}

function LearningContent() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const { publications, isLoading, mutate: mutatePublications } = usePublications();
  const { flags, isLoading: flagsLoading, mutate: mutateFlags } = useFlags(isAdmin);
  const [recomputing, setRecomputing] = useState(false);
  const [recomputeMsg, setRecomputeMsg] = useState<{ success: boolean; text: string } | null>(null);

  const runRecompute = useCallback(async () => {
    setRecomputing(true);
    setRecomputeMsg(null);
    try {
      const res = await recomputeSnapshots();
      await mutatePublications();
      await mutateFlags();
      setRecomputeMsg({
        success: true,
        text: `Recomputed ${res.snapshots} snapshot(s) across ${res.publications} publication(s), ${res.signals} new signal(s).`,
      });
    } catch (err) {
      setRecomputeMsg({
        success: false,
        text: err instanceof Error ? err.message : "Recompute failed",
      });
    } finally {
      setRecomputing(false);
    }
  }, [mutatePublications, mutateFlags]);

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <div className="flex justify-end">
        {isAdmin && (
          <Button loading={recomputing} onClick={runRecompute}>
            Recompute now
          </Button>
        )}
      </div>

      {recomputeMsg && (
        <p
          className={`text-sm font-medium ${recomputeMsg.success ? "text-success" : "text-danger"}`}
          role={recomputeMsg.success ? "status" : "alert"}
        >
          {recomputeMsg.text}
        </p>
      )}

      <section aria-labelledby="publications-heading">
        <h2 id="publications-heading" className="mb-3 text-lg font-semibold text-ink">Registered Publications</h2>
        {isLoading ? (
          <div className="flex justify-center py-8">
            <Spinner />
          </div>
        ) : publications.length === 0 ? (
          <EmptyState text="No publications linked yet. Link one from an approved job's detail page." />
        ) : (
          <ul className="space-y-3">
            {publications.map((pub) => (
              <li key={pub.id}>
                <PublicationCard pub={pub} />
              </li>
            ))}
          </ul>
        )}
      </section>

      {isAdmin && (
        <section aria-labelledby="flags-heading">
          <div className="mb-3 flex items-center justify-between">
            <h2 id="flags-heading" className="text-lg font-semibold text-ink">Flag Signals</h2>
            {flags && (
              <Badge variant={flags.count > 0 ? "warning" : "success"}>
                {flags.count} active
              </Badge>
            )}
          </div>
          {flagsLoading ? (
            <div className="flex justify-center py-8">
              <Spinner />
            </div>
          ) : !flags || flags.signals.length === 0 ? (
            <EmptyState text="No flag signals yet — register publications and run weekly exports." />
          ) : (
            <div className="panel scroll-region">
              <table className="min-w-full divide-y divide-line-soft">
                <caption className="sr-only">Flag signals for registered publications</caption>
                <thead className="bg-raised">
                  <tr>
                    <th scope="col" className="px-4 py-3 text-left eyebrow">Flag</th>
                    <th scope="col" className="px-4 py-3 text-left eyebrow">URL</th>
                    <th scope="col" className="px-4 py-3 text-left eyebrow">Observation</th>
                    <th scope="col" className="px-4 py-3 text-right eyebrow">When</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line-soft">
                  {flags.signals.map((signal) => (
                    <SignalRow key={signal.id} signal={signal} />
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </div>
  );
}

function PublicationCard({ pub }: { pub: Publication }) {
  const movement = pub.latest?.movement;
  const movementLabel = movement == null
    ? ""
    : movement > 0
      ? "worse"
      : movement < 0
        ? "better"
        : "no change";

  return (
    <Card>
      <CardContent>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="break-all text-sm font-medium text-ink">{pub.publish_url}</p>
            <p className="mt-0.5 text-xs text-muted">
              {pub.job_title || "Unlinked job"}
              {pub.target_keyword ? ` · Keyword: ${pub.target_keyword}` : ""}
              {pub.publish_date ? ` · Published ${pub.publish_date}` : ""}
            </p>
          </div>
          <Badge variant={pub.status === "active" ? "success" : "default"}>{pub.status}</Badge>
        </div>
        {pub.latest ? (
          <div className="mt-3 rounded-chip border border-line-soft bg-canvas p-3 text-sm text-ink">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
              {pub.latest.position != null && (
                <span>Pos <strong>{pub.latest.position.toFixed(1)}</strong></span>
              )}
              <span>{pub.latest.impressions.toLocaleString()} imp</span>
              <span>{pub.latest.clicks.toLocaleString()} clicks</span>
              {pub.latest.ctr != null && <span>CTR <strong>{pub.latest.ctr.toFixed(1)}%</strong></span>}
              <span>{pub.latest.ai_overview_impressions} AI-imp</span>
              <span>{pub.latest.calls} calls</span>
              {pub.latest.est_visits != null && (
                <span>~{pub.latest.est_visits.toLocaleString()} visits</span>
              )}
              {movement != null && (
                <StatusChip
                  variant={movement > 0 ? "danger" : movement < 0 ? "success" : "neutral"}
                  title={`Ranking position: ${movementLabel}`}
                >
                  {movement > 0 ? "▼" : movement < 0 ? "▲" : "●"}{" "}
                  {Math.abs(movement).toFixed(1)} pos · {movementLabel}
                </StatusChip>
              )}
            </div>
            {pub.latest.flags.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {pub.latest.flags.map((flag) => (
                  <span key={flag} title={FLAG_LABELS[flag] ?? flag}>
                    <Badge variant={flagBadgeVariant(flag)}>{flag}</Badge>
                  </span>
                ))}
              </div>
            )}
          </div>
        ) : (
          <p className="mt-3 text-xs text-muted">
            No snapshot yet — it will appear after the next exports import.
          </p>
        )}
      </CardContent>
    </Card>
  );
}

function SignalRow({ signal }: { signal: PerformanceSignal }) {
  const shortName = signal.source.replace(/^pub_perf:/, "");
  return (
    <tr>
      <th scope="row" className="whitespace-nowrap px-4 py-3 text-left text-sm font-normal">
        <span title={FLAG_LABELS[shortName] ?? signal.source}>
          <Badge variant={flagBadgeVariant(shortName)}>{shortName}</Badge>
        </span>
      </th>
      <td className="px-4 py-3 text-sm text-ink">{signal.publish_url || "—"}</td>
      <td className="px-4 py-3 text-sm text-muted">{signal.observation}</td>
      <td className="whitespace-nowrap px-4 py-3 text-right text-sm text-muted">
        {new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" }).format(
          new Date(signal.created_at)
        )}
      </td>
    </tr>
  );
}

function EmptyState({ text }: { text: string }) {
  return (
    <div className="panel border-dashed p-6 text-center text-sm text-muted">
      {text}
    </div>
  );
}