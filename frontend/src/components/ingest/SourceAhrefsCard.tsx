"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import { queueAhrefsRank, useAhrefsStatus } from "@/lib/hooks/useVendorSources";

export function SourceAhrefsCard() {
  const { data, error, isLoading } = useAhrefsStatus();
  const [domain, setDomain] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const ready = Boolean(data?.enabled && data.approved && domain.trim());

  const queue = async () => {
    if (!ready) return;
    setBusy(true);
    setNotice("");
    setActionError("");
    try {
      const result = await queueAhrefsRank(domain.trim());
      setNotice(`Queued rank snapshot (task ${result.task_id}).`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not queue Ahrefs sync");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel p-6" aria-labelledby="ahrefs-heading">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 id="ahrefs-heading" className="text-lg font-semibold text-ink">Ahrefs API v3</h3>
          <p className="mt-1 text-sm text-muted">
            Paid API with unit caps. All values are estimates and never enter measured KPIs.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant={data?.enabled ? "success" : "warning"}>
            {data?.enabled ? "Enabled" : "Disabled"}
          </Badge>
          <Badge variant={data?.approved ? "success" : "warning"}>
            {data?.approved ? "Approval recorded" : "Approval required"}
          </Badge>
          <Badge variant="info">Data by Ahrefs</Badge>
        </div>
      </div>

      {isLoading ? (
        <div className="mt-4"><Spinner size="sm" /></div>
      ) : error ? (
        <p className="mt-4 text-sm font-medium text-danger" role="alert">Could not load Ahrefs status.</p>
      ) : (
        <>
          <p className="mt-4 text-sm text-muted">
            {data?.note ?? "DR and UR keep their official names; there is no numeric spam score."}
            {" "}Cap: {data?.monthly_unit_cap?.toLocaleString() ?? "—"} units/month.
          </p>
          {!data?.approved && (
            <p className="mt-2 text-sm font-medium text-warning" role="status">
              Set <code className="kbd">AHREFS_MIRROR_APPROVED=true</code> only after written permission
              and a cost/cap decision are recorded.
            </p>
          )}
          <div className="mt-4 max-w-md">
            <Input
              label="Target domain"
              value={domain}
              onChange={(event) => setDomain(event.target.value)}
              placeholder="example.com"
              hint="Uses the free Rank Tracker overview; no scraping."
              className="focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
            />
            <div className="mt-3">
              <Button onClick={queue} loading={busy} disabled={!ready} variant="secondary">
                Queue rank snapshot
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
