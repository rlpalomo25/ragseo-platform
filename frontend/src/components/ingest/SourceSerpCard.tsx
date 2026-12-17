"use client";

import { useId, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import {
  collectSerpKeywords,
  refreshSerpReport,
  useSerpFiles,
  useSerpStatus,
} from "@/lib/hooks/useSerp";

export function SourceSerpCard() {
  const { data, error, isLoading, mutate: mutateStatus } = useSerpStatus();
  const { data: filesData } = useSerpFiles(Boolean(data?.enabled));
  const keywordsId = useId();
  const [keywords, setKeywords] = useState("");
  const [busy, setBusy] = useState<"refresh" | "collect" | null>(null);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const parsedKeywords = keywords
    .split(/[\n,]+/)
    .map((keyword) => keyword.trim())
    .filter(Boolean);
  const collectReady = Boolean(data?.enabled && data.configured && parsedKeywords.length > 0);

  async function refreshReport() {
    setBusy("refresh");
    setNotice("");
    setActionError("");
    try {
      await refreshSerpReport();
      setNotice("SERP report rebuilt from the Drive folder.");
      await mutateStatus();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not refresh the SERP report.");
    } finally {
      setBusy(null);
    }
  }

  async function collect() {
    if (!collectReady) return;
    setBusy("collect");
    setNotice("");
    setActionError("");
    try {
      const result = await collectSerpKeywords(parsedKeywords);
      setNotice(`Dispatched ${result.keywords.length} keyword(s) to SERP collection.`);
      setKeywords("");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not dispatch SERP collection.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <section className="panel p-6" aria-labelledby="serp-heading">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 id="serp-heading" className="text-lg font-semibold text-ink">SERP (Google Drive)</h3>
          <p className="mt-1 text-sm text-muted">
            Keyword-level SERP runs produced externally and dropped into a shared Drive folder.
            The backend reads the folder read-only; it never writes to Drive.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant={data?.enabled ? "success" : "warning"}>
            {data?.enabled ? "Enabled" : "Disabled"}
          </Badge>
          <Badge variant={data?.configured ? "success" : "warning"}>
            {data?.configured ? "Credentials configured" : "No credentials"}
          </Badge>
        </div>
      </div>

      {isLoading ? (
        <div className="mt-4"><Spinner size="sm" /></div>
      ) : error ? (
        <p className="mt-4 text-sm font-medium text-danger" role="alert">
          Could not load SERP status.
        </p>
      ) : (
        <>
          <p className="mt-4 text-sm text-muted">
            {filesData
              ? `${filesData.files.length} file(s) in “${filesData.folder.name}”.`
              : "Folder contents load with the report."}{" "}
            {data?.folder_url && (
              <a
                className="text-accent underline underline-offset-2"
                href={data.folder_url}
                target="_blank"
                rel="noreferrer"
              >
                Open the SERP Drive folder (external site)
              </a>
            )}
          </p>
          <div className="mt-4 max-w-xl">
            <Input
              id={keywordsId}
              label="Keywords to collect"
              value={keywords}
              onChange={(event) => setKeywords(event.target.value)}
              placeholder="gutter guard installation, leaf filter alternative"
              hint="Comma- or line-separated. Dispatched to the configured n8n collection webhook."
            />
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <Button onClick={collect} loading={busy === "collect"} disabled={!collectReady} variant="secondary">
              Dispatch SERP collection
            </Button>
            <Button
              onClick={refreshReport}
              loading={busy === "refresh"}
              disabled={!data?.enabled}
              variant="secondary"
            >
              Refresh report
            </Button>
            <a
              className="text-sm text-accent underline underline-offset-2"
              href="/reporting/serp"
            >
              View SERP report
            </a>
          </div>
          {actionError && <p className="mt-3 text-sm font-medium text-danger" role="alert">{actionError}</p>}
          {notice && <p className="mt-3 text-sm text-success" role="status">{notice}</p>}
        </>
      )}
    </section>
  );
}
