"use client";

import { useId, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import {
  queueVisbySummary,
  uploadVisbyCsv,
  useVisbyStatus,
} from "@/lib/hooks/useVendorSources";

export function SourceVisbyCard() {
  const { data, error, isLoading } = useVisbyStatus();
  const versionId = useId();
  const [domain, setDomain] = useState("");
  const [projectId, setProjectId] = useState("");
  const [methodology, setMethodology] = useState("unversioned");
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [busy, setBusy] = useState<"summary" | "csv" | null>(null);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const ready = Boolean(data?.enabled && data.approved && data.mcp_configured && domain.trim() && projectId.trim());
  const csvReady = Boolean(data?.enabled && data.approved && domain.trim() && projectId.trim() && csvFile);

  const queueSummary = async () => {
    if (!ready) return;
    setBusy("summary");
    setNotice("");
    setActionError("");
    try {
      const result = await queueVisbySummary({ domain: domain.trim(), project_id: projectId.trim() });
      setNotice(`Queued visibility snapshot (task ${result.task_id}).`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not queue Visby summary");
    } finally {
      setBusy(null);
    }
  };

  const uploadCsv = async () => {
    if (!csvReady || !csvFile) return;
    setBusy("csv");
    setNotice("");
    setActionError("");
    try {
      const form = new FormData();
      form.append("domain", domain.trim());
      form.append("project_id", projectId.trim());
      form.append("methodology_version", methodology.trim() || "unversioned");
      form.append("file", csvFile);
      const result = await uploadVisbyCsv(form);
      setNotice(`Imported ${result.imported} sampled visibility rows from the official CSV.`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not import Visby CSV");
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="panel p-6" aria-labelledby="visby-heading">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 id="visby-heading" className="text-lg font-semibold text-ink">Visby (CSV / MCP)</h3>
          <p className="mt-1 text-sm text-muted">
            Sampled AI-visibility estimates. Kept separate from GSC impressions and GA4 sessions.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant={data?.enabled ? "success" : "warning"}>
            {data?.enabled ? "Enabled" : "Disabled"}
          </Badge>
          <Badge variant={data?.approved ? "success" : "warning"}>
            {data?.approved ? "Storage approved" : "Approval required"}
          </Badge>
          <Badge variant="info">5 MCP tools</Badge>
        </div>
      </div>

      {isLoading ? (
        <div className="mt-4"><Spinner size="sm" /></div>
      ) : error ? (
        <p className="mt-4 text-sm font-medium text-danger" role="alert">Could not load Visby status.</p>
      ) : (
        <>
          <p className="mt-4 text-sm text-muted">
            {data?.note ?? "Official Prompt Visibility CSV and five documented MCP tools only; no browser/2FA/CAPTCHA bypass."}
            {" "}Visibility engines: {data?.visibility_engines?.join(", ") || "—"}.
          </p>
          {!data?.approved && (
            <p className="mt-2 text-sm font-medium text-warning" role="status">
              Set <code className="kbd">VISBY_STORAGE_APPROVED=true</code> only after written Visby
              permission and an explicit decision against browser automation are recorded.
            </p>
          )}

          <div className="mt-4 max-w-md space-y-3">
            <Input
              label="Domain"
              value={domain}
              onChange={(event) => setDomain(event.target.value)}
              placeholder="example.com"
            />
            <Input
              label="Project ID"
              value={projectId}
              onChange={(event) => setProjectId(event.target.value)}
              placeholder="visby project id"
              hint="From your Visby workspace; used for both CSV and MCP snapshots."
            />
            <Button onClick={queueSummary} loading={busy === "summary"} disabled={!ready} variant="secondary">
              Queue visibility snapshot
            </Button>

            <div className="border-t border-line-soft pt-3">
              <p className="eyebrow">Official Prompt Visibility CSV</p>
              <div className="mt-2">
                <Input
                  id={versionId}
                  label="Methodology version"
                  value={methodology}
                  onChange={(event) => setMethodology(event.target.value)}
                  hint="A new version marks a vendor methodology change, not a real trend."
                />
              </div>
              <div className="mt-2">
                <Input
                  label="CSV file"
                  type="file"
                  accept=".csv,text/csv"
                  onChange={(event) => setCsvFile(event.target.files?.[0] ?? null)}
                  hint="Hash-deduped; unrecognised headers fail loudly. Max 20 MB."
                />
              </div>
              <div className="mt-3">
                <Button onClick={uploadCsv} loading={busy === "csv"} disabled={!csvReady} variant="secondary">
                  Import CSV
                </Button>
              </div>
            </div>
          </div>
          {actionError && <p className="mt-3 text-sm font-medium text-danger" role="alert">{actionError}</p>}
          {notice && <p className="mt-3 text-sm text-success" role="status">{notice}</p>}
        </>
      )}
    </section>
  );
}
