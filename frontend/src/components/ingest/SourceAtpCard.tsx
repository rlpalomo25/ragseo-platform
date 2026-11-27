"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import { queueAtpSearch, useAtpStatus } from "@/lib/hooks/useVendorSources";

export function SourceAtpCard() {
  const { data, error, isLoading } = useAtpStatus();
  const [keyword, setKeyword] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const ready = Boolean(data?.enabled && data.approved && keyword.trim());

  const queue = async () => {
    if (!ready) return;
    setBusy(true);
    setNotice("");
    setActionError("");
    try {
      const result = await queueAtpSearch(keyword.trim());
      setNotice(`Queued search (task ${result.task_id}).`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not queue ATP search");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel p-6" aria-labelledby="atp-heading">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 id="atp-heading" className="text-lg font-semibold text-ink">AnswerThePublic API (beta)</h3>
          <p className="mt-1 text-sm text-muted">
            Server-to-server scoped PAT. Null volume/CPC stays null; estimates never enter measured KPIs.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant={data?.enabled ? "success" : "warning"}>
            {data?.enabled ? "Enabled" : "Disabled"}
          </Badge>
          <Badge variant={data?.approved ? "success" : "warning"}>
            {data?.approved ? "Approval recorded" : "Approval required"}
          </Badge>
          <Badge variant="warning">Withheld results possible</Badge>
        </div>
      </div>

      {isLoading ? (
        <div className="mt-4"><Spinner size="sm" /></div>
      ) : error ? (
        <p className="mt-4 text-sm font-medium text-danger" role="alert">Could not load ATP status.</p>
      ) : (
        <>
          <p className="mt-4 text-sm text-muted">{data?.note ?? "Beta contract: unknown fields are preserved, not coerced."}</p>
          {!data?.approved && (
            <p className="mt-2 text-sm font-medium text-warning" role="status">
              Set <code className="kbd">ATP_STORAGE_APPROVED=true</code> only after written confirmation
              from ATP Support.
            </p>
          )}
          <div className="mt-4 max-w-md">
            <Input
              label="Keyword"
              value={keyword}
              onChange={(event) => setKeyword(event.target.value)}
              placeholder="best plumber"
              hint="24-hour dedupe applies per keyword, language and region."
              className="focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
            />
            <div className="mt-3">
              <Button onClick={queue} loading={busy} disabled={!ready} variant="secondary">
                Queue search and report
              </Button>
            </div>
          </div>
          {actionError && <p className="mt-3 text-sm font-medium text-danger" role="alert">{actionError}</p>}
          {notice && <p className="mt-3 text-sm text-success" role="status">{notice}</p>}
        </>
      )}
    </section>
  );
}
