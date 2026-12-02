"use client";

import { useId, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import {
  queueUbersuggestReport,
  uploadUbersuggestCsv,
  useUbersuggestStatus,
} from "@/lib/hooks/useVendorSources";

const MCP_REPORTS = ["keyword_ideas", "top_pages", "backlinks", "domain_keywords"];
const CSV_REPORTS = ["keyword_ideas", "top_pages", "backlinks_overview"];

export function SourceUbersuggestCard() {
  const { data, error, isLoading } = useUbersuggestStatus();
  const selectId = useId();
  const [domain, setDomain] = useState("");
  const [reportType, setReportType] = useState(MCP_REPORTS[0]);
  const [csvReportType, setCsvReportType] = useState(CSV_REPORTS[0]);
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [busy, setBusy] = useState<"report" | "csv" | null>(null);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const ready = Boolean(data?.enabled && data.approved && data.mcp_configured && domain.trim());
  const csvReady = Boolean(data?.enabled && data.approved && domain.trim() && csvFile);

  const queueReport = async () => {
    if (!ready) return;
    setBusy("report");
    setNotice("");
    setActionError("");
    try {
      const result = await queueUbersuggestReport({ domain: domain.trim(), report_type: reportType });
      setNotice(`Queued ${reportType} report (task ${result.task_id}).`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not queue Ubersuggest report");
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
      form.append("report_type", csvReportType);
      form.append("file", csvFile);
      const result = await uploadUbersuggestCsv(form);
      setNotice(`Imported ${result.imported} estimated rows from paid CSV.`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not import Ubersuggest CSV");
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="panel p-6" aria-labelledby="ubersuggest-heading">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 id="ubersuggest-heading" className="text-lg font-semibold text-ink">Ubersuggest (MCP / CSV)</h3>
          <p className="mt-1 text-sm text-muted">
            Official MCP and paid CSV exports only. All values are estimates, never measured KPIs.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant={data?.enabled ? "success" : "warning"}>
            {data?.enabled ? "Enabled" : "Disabled"}
          </Badge>
          <Badge variant={data?.approved ? "success" : "warning"}>
            {data?.approved ? "Terms approved" : "Approval required"}
          </Badge>
          <Badge variant="info">Estimates</Badge>
        </div>
      </div>

      {isLoading ? (
        <div className="mt-4"><Spinner size="sm" /></div>
      ) : error ? (
        <p className="mt-4 text-sm font-medium text-danger" role="alert">Could not load Ubersuggest status.</p>
      ) : (
        <>
          <p className="mt-4 text-sm text-muted">
            {data?.note ?? "No REST API or internal endpoints; browser automation and CAPTCHA/2FA bypass are prohibited."}
            {" "}Caps: {data?.daily_searches ?? "—"} daily searches / {data?.monthly_credits ?? "—"} monthly credits.
          </p>
          {!data?.approved && (
            <p className="mt-2 text-sm font-medium text-warning" role="status">
              Set <code className="kbd">UBERSUGGEST_TERMS_APPROVED=true</code> only after written NP Digital
              permission and a paid-account confirmation are recorded.
            </p>
          )}

          <div className="mt-4 max-w-md space-y-3">
            <Input
              label="Domain"
              value={domain}
              onChange={(event) => setDomain(event.target.value)}
              placeholder="example.com"
              hint="Used for both MCP reports and CSV imports."
            />
            <div className="space-y-1.5">
              <label htmlFor={selectId} className="block text-sm font-medium text-ink">MCP report</label>
              <select
                id={selectId}
                value={reportType}
                onChange={(event) => setReportType(event.target.value)}
                className="block w-full rounded-chip border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-accent"
              >
                {MCP_REPORTS.map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
            </div>
            <Button onClick={queueReport} loading={busy === "report"} disabled={!ready} variant="secondary">
              Queue MCP report
            </Button>

            <div className="border-t border-line-soft pt-3">
              <p className="eyebrow">Paid CSV export</p>
              <div className="mt-2 space-y-1.5">
                <label htmlFor={`${selectId}-csv`} className="block text-sm font-medium text-ink">CSV report type</label>
                <select
                  id={`${selectId}-csv`}
                  value={csvReportType}
                  onChange={(event) => setCsvReportType(event.target.value)}
                  className="block w-full rounded-chip border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-accent"
                >
                  {CSV_REPORTS.map((value) => <option key={value} value={value}>{value}</option>)}
                </select>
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
