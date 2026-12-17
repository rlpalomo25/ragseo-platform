"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import {
  refreshDataForSeoReport,
  useDataForSeoReportStatus,
} from "@/lib/hooks/useDataForSeoReport";

export function SourceDataForSeoCard() {
  const { data, error, isLoading, mutate } = useDataForSeoReportStatus();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const ready = Boolean(data?.enabled && data.configured && data.ready);

  async function pullNewData() {
    if (!ready) return;
    setBusy(true);
    setNotice("");
    setActionError("");
    try {
      const result = await refreshDataForSeoReport();
      setNotice(
        `Stored ${result.summary.keywords} keywords from ${result.domains.length} domains (cost $${result.cost_usd.toFixed(4)}).`
      );
      await mutate();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not pull DataForSEO data.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel p-6" aria-labelledby="dataforseo-heading">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 id="dataforseo-heading" className="text-lg font-semibold text-ink">DataForSEO</h3>
          <p className="mt-1 text-sm text-muted">
            Pay-as-you-go keyword volume, CPC, competition, difficulty and ranked keywords.
            Values are estimates, kept separate from measured GSC/GA4 KPIs.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant={data?.enabled ? "success" : "warning"}>
            {data?.enabled ? "Enabled" : "Disabled"}
          </Badge>
          <Badge variant={data?.configured ? "success" : "warning"}>
            {data?.configured ? "Credentials configured" : "No credentials"}
          </Badge>
          <Badge variant={data?.ready ? "success" : "warning"}>
            {data?.ready ? "Ready" : "Not ready"}
          </Badge>
        </div>
      </div>

      {isLoading ? (
        <div className="mt-4"><Spinner size="sm" /></div>
      ) : error ? (
        <p className="mt-4 text-sm font-medium text-danger" role="alert">
          Could not load DataForSEO status.
        </p>
      ) : (
        <>
          <p className="mt-4 text-sm text-muted">
            {data?.estimate_note}
          </p>
          <p className="mt-2 text-sm text-muted">
            Domains: {(data?.domains ?? []).join(", ") || "—"} · Spend ceiling per pull: $
            {(data?.max_cost_per_refresh ?? 0).toFixed(2)} · Latest snapshot:{" "}
            {data?.latest_collected_at ?? "none stored yet"}
          </p>
          {!data?.ready && data?.reason && (
            <p className="mt-2 text-sm font-medium text-warning" role="status">
              {data.reason}
            </p>
          )}
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button onClick={pullNewData} loading={busy} disabled={!ready} variant="secondary">
              Pull new data
            </Button>
            <a
              className="text-sm text-accent underline underline-offset-2"
              href="/reporting/dataforseo"
            >
              View DataForSEO report
            </a>
          </div>
          {actionError && <p className="mt-3 text-sm font-medium text-danger" role="alert">{actionError}</p>}
          {notice && <p className="mt-3 text-sm text-success" role="status">{notice}</p>}
        </>
      )}
    </section>
  );
}
