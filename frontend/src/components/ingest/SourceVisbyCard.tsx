"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import {
  queueVisbySummary,
  useVisbyStatus,
} from "@/lib/hooks/useVendorSources";

export function SourceVisbyCard() {
  const { data, error, isLoading } = useVisbyStatus();
  const [domain, setDomain] = useState("");
  const [projectId, setProjectId] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const ready = Boolean(data?.enabled && data.approved && data.mcp_configured && domain.trim() && projectId.trim());

  const queueSummary = async () => {
    if (!ready) return;
    setBusy(true);
    setNotice("");
    setActionError("");
    try {
      const result = await queueVisbySummary({ domain: domain.trim(), project_id: projectId.trim() });
      setNotice(`Queued visibility snapshot (task ${result.task_id}).`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not queue Visby summary");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel p-6" aria-labelledby="visby-heading">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 id="visby-heading" className="text-lg font-semibold text-ink">Visby (MCP)</h3>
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
              hint="From your Visby workspace; used for MCP snapshots."
            />
            <Button onClick={queueSummary} loading={busy} disabled={!ready} variant="secondary">
              Queue visibility snapshot
            </Button>
          </div>
          {actionError && <p className="mt-3 text-sm font-medium text-danger" role="alert">{actionError}</p>}
          {notice && <p className="mt-3 text-sm text-success" role="status">{notice}</p>}
        </>
      )}
    </section>
  );
}
