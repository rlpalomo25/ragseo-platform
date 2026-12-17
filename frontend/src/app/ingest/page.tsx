"use client";

import { useState, useCallback } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Spinner } from "@/components/ui/Spinner";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { ExternalDataCard } from "@/components/ingest/ExternalDataCard";
import { SourceGscCard } from "@/components/ingest/SourceGscCard";
import { SourceGa4Card } from "@/components/ingest/SourceGa4Card";
import { SourceAhrefsCard } from "@/components/ingest/SourceAhrefsCard";
import { SourceAlsoAskedCard } from "@/components/ingest/SourceAlsoAskedCard";
import { SourceSerperCard } from "@/components/ingest/SourceSerperCard";
import { SourceUbersuggestCard } from "@/components/ingest/SourceUbersuggestCard";
import { SourceVisbyCard } from "@/components/ingest/SourceVisbyCard";
import { SourceDataForSeoCard } from "@/components/ingest/SourceDataForSeoCard";
import { SourceSerpCard } from "@/components/ingest/SourceSerpCard";
import {
  useIngestStatus,
  runReingest,
} from "@/lib/hooks/useIngest";
import type {
  IngestFileStatus,
  IngestResultResponse,
  IngestTotals,
} from "@/types/ingest";

const STATUS_VARIANT: Record<string, "success" | "warning" | "info" | "danger" | "default"> = {
  new: "info",
  changed: "warning",
  unchanged: "success",
  error: "danger",
};

export default function IngestPage() {
  return (
    <AppShell
      requireAdmin
      eyebrow="Administration"
      title="Data Ingest"
      description="Re-chunk and re-embed doctrine documents after source changes."
    >
      <IngestContent />
    </AppShell>
  );
}

function IngestContent() {
  const { data, isLoading, error, mutate } = useIngestStatus();
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<IngestResultResponse | null>(null);
  const [actionError, setActionError] = useState("");

  const reingest = useCallback(async () => {
    setRunning(true);
    setActionError("");
    setResult(null);
    try {
      const res = await runReingest();
      setResult(res);
      mutate();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Reingest failed");
    } finally {
      setRunning(false);
    }
  }, [mutate]);

  return (
    <div className="space-y-6">
      {isLoading ? (
        <div className="flex justify-center py-12">
          <Spinner size="lg" />
        </div>
      ) : error || !data ? (
        <p className="panel px-5 py-8 text-center text-sm font-medium text-danger" role="alert">
          <Icon name="alert" className="mr-2 inline h-4 w-4" />
          Failed to load ingest status. Is the backend running?
        </p>
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <p className="text-sm text-muted">
              Doctrine folder: <code className="kbd">{data.doctrine_path}</code>
              {" "}· add/edit <code className="kbd">.md</code> files there, then click Reingest.
            </p>
            <div className="flex items-center gap-3">
              {actionError && (
                <span className="inline-flex items-center gap-2 text-sm font-medium text-danger" role="alert">
                  <Icon name="alert" className="h-4 w-4 shrink-0" />
                  {actionError}
                </span>
              )}
              <Button onClick={reingest} loading={running}>
                {running ? "Ingesting…" : "Reingest Now"}
              </Button>
            </div>
          </div>

          <SummaryTiles totals={data.totals} />

          {result && <IngestResult result={result} />}

          <FileTable files={data.files} />

          <ExternalDataCard />
          <SourceGscCard />
          <SourceGa4Card />
          <SourceAhrefsCard />
          <SourceSerperCard />
          <SourceAlsoAskedCard />
          <SourceUbersuggestCard />
          <SourceDataForSeoCard />
          <SourceSerpCard />
          <SourceVisbyCard />
        </>
      )}
    </div>
  );
}

function SummaryTiles({ totals }: { totals: IngestTotals }) {
  const tiles = [
    { label: "Files on disk", value: totals.files, accent: "text-ink" },
    { label: "New", value: totals.new, accent: "text-info" },
    { label: "Changed", value: totals.changed, accent: "text-warning" },
    { label: "Unchanged", value: totals.unchanged, accent: "text-success" },
  ];
  const coveragePct = totals.chunks ? Math.round(totals.embedded / totals.chunks * 100) : 0;
  return (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-card border border-line-soft bg-line-soft sm:grid-cols-3 lg:grid-cols-5">
      {tiles.map((t) => (
        <div key={t.label} className="metric-tile">
          <p className="metric-label">{t.label}</p>
          <p className={`metric-value font-mono ${t.accent}`}>{t.value}</p>
        </div>
      ))}
      <div className="metric-tile">
        <p className="metric-label">Embed coverage</p>
        <p className="metric-value font-mono text-ink">{coveragePct}%</p>
        <p className="mt-1.5 text-xs text-muted">
          {totals.embedded.toLocaleString()} / {totals.chunks.toLocaleString()} chunks
        </p>
      </div>
    </div>
  );
}

function IngestResult({ result }: { result: IngestResultResponse }) {
  const { stats } = result;
  const rows = [
    { label: "Created", value: stats.created },
    { label: "Updated", value: stats.updated },
    { label: "Skipped", value: stats.skipped },
    { label: "Chunks written", value: stats.chunks },
    { label: "Embedding failures", value: stats.embedding_failures },
  ];
  return (
    <section aria-label="Last reingest result" className="panel p-4">
      <h3 className="flex items-center gap-2 text-sm font-semibold text-ink">
        <Icon name="check" className="h-4 w-4 shrink-0 text-success" />
        Last reingest · {result.message}
      </h3>
      <div className="mt-4 flex flex-wrap gap-x-8 gap-y-3">
        {rows.map((r) => (
          <div key={r.label}>
            <p className="text-xs text-muted">{r.label}</p>
            <p className="mt-0.5 font-mono text-lg font-semibold text-ink">{r.value}</p>
          </div>
        ))}
      </div>
      {stats.errors.length > 0 && (
        <ul className="mt-4 space-y-1" role="alert">
          {stats.errors.map((e, i) => (
            <li key={i} className="flex items-start gap-2 text-xs text-danger">
              <Icon name="alert" className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{e}</span>
            </li>
          ))}
        </ul>
      )}
      {stats.embedding_failures > 0 && (
        <p className="mt-2 flex items-center gap-2 text-sm text-warning">
          <Icon name="alert" className="h-4 w-4 shrink-0" />
          {stats.embedding_failures} chunk{stats.embedding_failures === 1 ? "" : "s"} stored without embeddings.
        </p>
      )}
    </section>
  );
}

function FileTable({ files }: { files: IngestFileStatus[] }) {
  return (
    <div className="panel overflow-x-auto">
      <table className="data-table">
        <caption className="sr-only">Doctrine files and ingest status</caption>
        <thead>
          <tr>
            <th scope="col" className="px-4">File</th>
            <th scope="col" className="px-4">Doc</th>
            <th scope="col" className="px-4">Words</th>
            <th scope="col" className="px-4">Embedded</th>
            <th scope="col" className="px-4">Status</th>
          </tr>
        </thead>
        <tbody>
          {files.map((f) => (
            <tr key={f.filename}>
              <td className="px-4 text-sm text-ink">
                <span className="block max-w-[22rem] truncate font-medium">{f.title}</span>
                <span className="block text-xs text-muted">{f.filename}</span>
              </td>
              <td className="px-4 text-sm text-muted">
                {f.doc_number || "—"}
                {f.series && <span className="ml-1 text-xs text-muted">(series {f.series})</span>}
              </td>
              <td className="whitespace-nowrap px-4 font-mono text-sm text-muted">
                {f.word_count.toLocaleString()}
              </td>
              <td className="whitespace-nowrap px-4 font-mono text-sm text-muted">
                {f.chunk_count > 0 ? `${f.embedded_chunks} / ${f.chunk_count}` : "—"}
              </td>
              <td className="max-w-[18rem] px-4 text-sm">
                {f.status === "error" ? (
                  <span className="inline-flex items-start gap-1.5 text-xs text-danger">
                    <Icon name="alert" className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    <span className="break-words"><span className="sr-only">Error: </span>{f.error}</span>
                  </span>
                ) : (
                  <Badge variant={STATUS_VARIANT[f.status] ?? "default"}>{f.status}</Badge>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
