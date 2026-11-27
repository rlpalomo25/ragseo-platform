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
import { SourceAtpCard } from "@/components/ingest/SourceAtpCard";
import { SourceUbersuggestCard } from "@/components/ingest/SourceUbersuggestCard";
import { SourceVisbyCard } from "@/components/ingest/SourceVisbyCard";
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
      <div>
        <h2 className="text-xl font-semibold tracking-tight text-ink">Data Ingest</h2>
        <p className="mt-1 text-sm text-muted">
          Scan the doctrine folder, preview changes, then re-ingest.
        </p>
      </div>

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
          <SourceAtpCard />
          <SourceUbersuggestCard />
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
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
      {tiles.map((t) => (
        <div key={t.label} className="panel p-4">
          <p className="eyebrow">{t.label}</p>
          <p className={`mt-1 text-2xl font-bold ${t.accent}`} style={{ fontVariantNumeric: "tabular-nums" }}>
            {t.value}
          </p>
        </div>
      ))}
      <div className="panel p-4">
        <p className="eyebrow">Embed coverage</p>
        <p className="mt-1 text-2xl font-bold text-ink" style={{ fontVariantNumeric: "tabular-nums" }}>
          {coveragePct}%
        </p>
        <p className="text-xs text-muted">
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
    <section aria-label="Last reingest result" className="panel border-l-2 border-l-success p-4">
      <h3 className="flex items-center gap-2 text-sm font-semibold text-success">
        <Icon name="check" className="h-4 w-4 shrink-0" />
        Last reingest · {result.message}
      </h3>
      <div className="mt-3 flex flex-wrap gap-x-8 gap-y-2">
        {rows.map((r) => (
          <div key={r.label}>
            <p className="eyebrow">{r.label}</p>
            <p className="text-lg font-bold text-ink" style={{ fontVariantNumeric: "tabular-nums" }}>
              {r.value}
            </p>
          </div>
        ))}
      </div>
      {stats.errors.length > 0 && (
        <ul className="mt-3 space-y-1" role="alert">
          {stats.errors.map((e, i) => (
            <li key={i} className="flex items-start gap-2 rounded-chip border border-line bg-raised px-2 py-1 text-xs text-danger">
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
    <div className="panel scroll-region overflow-hidden">
      <table className="min-w-full divide-y divide-line">
        <caption className="sr-only">Doctrine files and ingest status</caption>
        <thead className="bg-raised">
          <tr>
            <th scope="col" className="eyebrow px-4 py-3 text-left">File</th>
            <th scope="col" className="eyebrow px-4 py-3 text-left">Doc</th>
            <th scope="col" className="eyebrow px-4 py-3 text-left">Words</th>
            <th scope="col" className="eyebrow px-4 py-3 text-left">Embedded</th>
            <th scope="col" className="eyebrow px-4 py-3 text-left">Status</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {files.map((f) => (
            <tr key={f.filename}>
              <td className="px-4 py-3 text-sm text-ink">
                <span className="block max-w-[26rem] truncate font-medium">{f.title}</span>
                <span className="block text-xs text-muted">{f.filename}</span>
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-sm text-muted">
                {f.doc_number || "—"}
                {f.series && <span className="ml-1 text-xs text-muted">(series {f.series})</span>}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-sm text-muted" style={{ fontVariantNumeric: "tabular-nums" }}>
                {f.word_count.toLocaleString()}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-sm text-muted" style={{ fontVariantNumeric: "tabular-nums" }}>
                {f.chunk_count > 0 ? `${f.embedded_chunks} / ${f.chunk_count}` : "—"}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-sm">
                {f.status === "error" ? (
                  <span className="inline-flex items-center gap-1.5 text-xs text-danger">
                    <Icon name="alert" className="h-3.5 w-3.5 shrink-0" />
                    <span className="sr-only">Error: </span>{f.error}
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