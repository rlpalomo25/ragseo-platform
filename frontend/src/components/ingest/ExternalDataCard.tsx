"use client";

import { useCallback, useMemo, useRef, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { useAuth } from "@/lib/hooks/useAuth";
import {
  useExternalStatus,
  runExternalImport,
  uploadExternalFiles,
  deleteExternalFiles,
} from "@/lib/hooks/useIngest";
import type {
  ExternalFileStatus,
  ExternalImportResultResponse,
  ExternalTotals,
} from "@/types/ingest";

const SOURCE_LABELS: Record<string, string> = {
  search_console: "GSC",
  ai_overview: "AI Overview",
  ga4_event: "GA4",
  call_tracking: "Calls",
  lead_summary: "Leads",
  keyword_estimate: "Keywords",
  backlink: "Backlinks",
  top_page: "Top pages",
  traffic: "Traffic report",
  backlinks_report: "Backlink report",
};

const BULK_CONFIRM = "__bulk__";

export function ExternalDataCard() {
  const { data, isLoading, error, mutate } = useExternalStatus();
  const { user } = useAuth();
  const [running, setRunning] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [result, setResult] = useState<ExternalImportResultResponse | null>(null);
  const [deleteMessage, setDeleteMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [confirming, setConfirming] = useState<string | null>(null);
  const [filesToUpload, setFilesToUpload] = useState<File[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const deletableFiles = useMemo(
    () => (data?.files ?? []).filter((f) => f.deletable),
    [data]
  );

  const onFilesChosen = useCallback((files: FileList | null) => {
    if (!files) {
      setFilesToUpload([]);
      return;
    }
    setFilesToUpload(Array.from(files));
  }, []);

  const upload = useCallback(async () => {
    if (filesToUpload.length === 0) return;
    setRunning(true);
    setActionError("");
    setResult(null);
    try {
      const res = await uploadExternalFiles(filesToUpload);
      setResult(res);
      setFilesToUpload([]);
      if (fileInputRef.current) fileInputRef.current.value = "";
      mutate();
    } catch (err) {
      setActionError(`Export files: ${err instanceof Error ? err.message : "Upload failed"}`);
    } finally {
      setRunning(false);
    }
  }, [filesToUpload, mutate]);

  const runImport = useCallback(async () => {
    setRunning(true);
    setActionError("");
    setResult(null);
    try {
      const res = await runExternalImport();
      setResult(res);
      mutate();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Import failed");
    } finally {
      setRunning(false);
    }
  }, [mutate]);

  const deleteFiles = useCallback(
    async (names: string[]) => {
      if (names.length === 0) return;
      setDeleting(true);
      setActionError("");
      setDeleteMessage(null);
      try {
        const res = await deleteExternalFiles(names);
        setDeleteMessage(res.message);
        setSelected(new Set());
        mutate();
      } catch (err) {
        setActionError(err instanceof Error ? err.message : "Delete failed");
      } finally {
        setDeleting(false);
        setConfirming(null);
      }
    },
    [mutate]
  );

  const toggleFile = useCallback((filename: string, checked: boolean) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (checked) next.add(filename);
      else next.delete(filename);
      return next;
    });
  }, []);

  const toggleAll = useCallback(
    (checked: boolean) => {
      setSelected(checked ? new Set(deletableFiles.map((f) => f.filename)) : new Set());
    },
    [deletableFiles]
  );

  const isAdmin = user?.role === "admin";
  const allSelected = deletableFiles.length > 0 && selected.size === deletableFiles.length;
  const fileError = actionError.startsWith("Export files:") ? actionError : "";

  return (
    <section className="panel p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-ink">External market data</h2>
          <p className="text-sm text-muted">
            Weekly GSC / AI-Overview / GA4 / Ubersuggest / calls / leads exports. Idempotent by file hash.
          </p>
        </div>
        {isAdmin && (
          <div className="flex items-center gap-3">
            <Button onClick={runImport} loading={running} variant="secondary">
              {running ? "Importing…" : "Import Exports"}
            </Button>
          </div>
        )}
      </div>

      <div className="mt-5 rounded-card border border-dashed border-line bg-canvas p-4">
        <p className="text-sm font-medium text-ink">Upload this week&apos;s exports</p>
        <p id="export-files-hint" className="mt-0.5 text-xs text-muted">
          Pick all exported files at once (.zip, .csv, .txt, .md) — they&apos;re saved, imported, and
          deduped by content hash automatically. Delete old weeks from the table below when they&apos;re
          no longer needed.
        </p>
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <div className="min-w-0 flex-1">
            <label htmlFor="export-files" className="block text-sm font-medium text-ink">
              Export files
            </label>
            <input
              id="export-files"
              ref={fileInputRef}
              type="file"
              multiple
              accept=".zip,.csv,.txt,.md"
              onChange={(e) => onFilesChosen(e.target.files)}
              className="mt-1 block min-h-11 w-full max-w-sm text-sm text-ink file:mr-3 file:min-h-11 file:rounded-chip file:border-0 file:bg-accent file:px-4 file:py-2 file:text-sm file:font-semibold file:text-accent-ink hover:file:brightness-110 sm:max-w-md"
              aria-invalid={Boolean(fileError) || undefined}
              aria-describedby={fileError ? "export-files-hint external-action-error" : "export-files-hint"}
            />
          </div>
          <Button onClick={upload} loading={running} disabled={filesToUpload.length === 0}>
            {running ? "Uploading…" : `Upload & Import${filesToUpload.length ? ` (${filesToUpload.length})` : ""}`}
          </Button>
        </div>
        {filesToUpload.length > 0 && (
          <ul className="mt-3 space-y-1">
            {filesToUpload.map((f) => (
              <li key={f.name} className="flex items-center justify-between gap-3 text-xs text-muted">
                <span className="truncate">{f.name}</span>
                <span className="shrink-0 tabular-nums text-muted">
                  {(f.size / 1024 / 1024).toFixed(2)} MB
                </span>
              </li>
            ))}
          </ul>
        )}
        {actionError && (
          <p id="external-action-error" className="mt-2 text-sm font-medium text-danger" role="alert">
            {actionError}
          </p>
        )}
      </div>

      {isLoading ? (
        <div className="flex justify-center py-8"><Spinner /></div>
      ) : error || !data ? (
        <p className="py-6 text-sm font-medium text-danger" role="alert">
          Failed to load external export status. Is the backend running and the upload folder mounted?
        </p>
      ) : (
        <>
          <p className="mt-3 text-xs text-muted">
            Folder: <code className="kbd">{data.external_data_path}</code>
          </p>
          <ExternalSummaryTotals totals={data.totals} />
          {result && <ExternalImportResult result={result} />}
          {deleteMessage && (
            <div role="status" className="mt-4 rounded-card border border-line bg-canvas p-4">
              <h3 className="text-sm font-semibold text-success">{deleteMessage}</h3>
            </div>
          )}

          {deletableFiles.length > 0 && (
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-card border border-line bg-canvas px-3 py-2">
              <label className="flex min-h-11 cursor-pointer items-center gap-2 text-xs font-medium text-ink">
                <input
                  type="checkbox"
                  className="w-11 accent-accent"
                  checked={allSelected}
                  onChange={(e) => toggleAll(e.target.checked)}
                />
                Select all ({deletableFiles.length} deletable)
              </label>
              {confirming === BULK_CONFIRM ? (
                <div className="flex items-center gap-2">
                  <span className="text-xs font-medium text-danger" role="alert">
                    Delete {selected.size} file{selected.size === 1 ? "" : "s"}? This removes their data too.
                  </span>
                  <Button
                    variant="danger"
                    size="sm"
                    loading={deleting}
                    onClick={() => deleteFiles(Array.from(selected))}
                  >
                    Confirm
                  </Button>
                  <Button variant="ghost" size="sm" disabled={deleting} onClick={() => setConfirming(null)}>
                    Cancel
                  </Button>
                </div>
              ) : (
                <Button
                  variant="danger"
                  size="sm"
                  disabled={selected.size === 0}
                  onClick={() => setConfirming(BULK_CONFIRM)}
                >
                  Delete selected ({selected.size})
                </Button>
              )}
            </div>
          )}

          <ExternalFileList
            files={data.files}
            selected={selected}
            confirming={confirming}
            deleting={deleting}
            onToggle={toggleFile}
            onRequestDelete={setConfirming}
            onConfirmDelete={deleteFiles}
            onCancelDelete={() => setConfirming(null)}
          />
        </>
      )}
    </section>
  );
}

function ExternalSummaryTotals({ totals }: { totals: ExternalTotals }) {
  const tiles = [
    { label: "Exports on disk", value: totals.files, accent: "text-ink" },
    { label: "Imported", value: totals.imported, accent: "text-success" },
    { label: "Errors", value: totals.errors, accent: "text-danger" },
    { label: "Rows in DB", value: totals.rows, accent: "text-accent" },
  ];
  return (
    <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {tiles.map((t) => (
        <div key={t.label} className="rounded-card border border-line bg-canvas p-4">
          <p className="eyebrow">{t.label}</p>
          <p className={`mt-1 text-2xl font-bold ${t.accent}`} style={{ fontVariantNumeric: "tabular-nums" }}>
            {t.value.toLocaleString()}
          </p>
        </div>
      ))}
    </div>
  );
}

function ExternalImportResult({ result }: { result: ExternalImportResultResponse }) {
  return (
    <div role="status" className="mt-4 rounded-card border border-line bg-canvas p-4">
      <h3 className="text-sm font-semibold text-success">{result.message}</h3>
      <div className="mt-2 flex flex-wrap gap-x-8 gap-y-1">
        <p className="text-xs text-success">Imported: <b>{result.imported}</b></p>
        <p className="text-xs text-success">Skipped: <b>{result.skipped}</b></p>
        <p className="text-xs text-success">Errors: <b>{result.errors}</b></p>
      </div>
      {result.errors > 0 && (
        <ul className="mt-2 space-y-1">
          {result.files.filter((f) => f.status === "error").map((f, i) => (
            <li key={i} className="rounded-chip border border-line bg-canvas px-2 py-1 text-xs text-danger">
              Error — {f.filename}: {f.error}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

type ExternalFileListProps = {
  files: ExternalFileStatus[];
  selected: Set<string>;
  confirming: string | null;
  deleting: boolean;
  onToggle: (filename: string, checked: boolean) => void;
  onRequestDelete: (filename: string) => void;
  onConfirmDelete: (filenames: string[]) => void;
  onCancelDelete: () => void;
};

function ExternalFileList({
  files,
  selected,
  confirming,
  deleting,
  onToggle,
  onRequestDelete,
  onConfirmDelete,
  onCancelDelete,
}: ExternalFileListProps) {
  return (
    <div className="panel scroll-region mt-4">
      <table className="min-w-full divide-y divide-line">
        <caption className="sr-only">Weekly external export files and import status</caption>
        <thead className="bg-raised">
          <tr>
            <th scope="col" className="eyebrow w-12 px-4 py-2.5 text-left">
              <span className="sr-only">Select</span>
            </th>
            <th scope="col" className="eyebrow px-4 py-2.5 text-left">File</th>
            <th scope="col" className="eyebrow px-4 py-2.5 text-left">Type</th>
            <th scope="col" className="eyebrow px-4 py-2.5 text-left">Domain</th>
            <th scope="col" className="eyebrow px-4 py-2.5 text-right">Rows</th>
            <th scope="col" className="eyebrow px-4 py-2.5 text-left">Status</th>
            <th scope="col" className="eyebrow w-24 px-4 py-2.5 text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {files.map((f) => {
            const confirmingThis = confirming === f.filename;
            return (
              <tr key={f.filename} className={confirmingThis ? "bg-canvas" : ""}>
                <td className="px-4 py-2.5">
                  {f.deletable ? (
                    <label className="inline-flex h-11 w-11 cursor-pointer items-center">
                      <input
                        type="checkbox"
                        className="accent-accent"
                        checked={selected.has(f.filename)}
                        onChange={(e) => onToggle(f.filename, e.target.checked)}
                      />
                      <span className="sr-only">Select {f.filename}</span>
                    </label>
                  ) : (
                    <span className="text-xs text-muted" title="Baked into the base dataset; cannot be deleted">
                      —<span className="sr-only"> (cannot be deleted)</span>
                    </span>
                  )}
                </td>
                <th scope="row" className="max-w-[24rem] truncate px-4 py-2.5 text-left text-sm font-normal text-ink">
                  {f.filename}
                </th>
                <td className="whitespace-nowrap px-4 py-2.5 text-sm text-muted">
                  {SOURCE_LABELS[f.source_type ?? ""] ?? f.source_type ?? "—"}
                </td>
                <td className="whitespace-nowrap px-4 py-2.5 text-sm text-muted">{f.domain ?? "—"}</td>
                <td className="whitespace-nowrap px-4 py-2.5 text-right text-sm text-muted" style={{ fontVariantNumeric: "tabular-nums" }}>
                  {f.rows.toLocaleString()}
                </td>
                <td className="whitespace-nowrap px-4 py-2.5 text-sm">
                  {f.status === "error" ? (
                    <span className="text-xs font-medium text-danger">Error: {f.error}</span>
                  ) : (
                    <Badge variant={f.status === "imported" ? "success" : "default"}>{f.status}</Badge>
                  )}
                </td>
                <td className="whitespace-nowrap px-4 py-2.5 text-right">
                  {f.deletable ? (
                    confirmingThis ? (
                      <span className="inline-flex items-center gap-2">
                        <span className="text-xs font-medium text-danger" role="alert">Delete this file + data?</span>
                        <Button
                          variant="danger"
                          size="sm"
                          loading={deleting}
                          onClick={() => onConfirmDelete([f.filename])}
                        >
                          Confirm
                        </Button>
                        <Button variant="ghost" size="sm" disabled={deleting} onClick={onCancelDelete}>
                          Cancel
                        </Button>
                      </span>
                    ) : (
                      <Button variant="ghost" size="sm" disabled={deleting} onClick={() => onRequestDelete(f.filename)}>
                        Delete
                      </Button>
                    )
                  ) : (
                    <span className="text-xs text-muted" title="Baked into the base dataset">baked</span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}