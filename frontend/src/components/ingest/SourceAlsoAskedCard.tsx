"use client";

import { useId, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import {
  checkAlsoAskedAccount,
  queueAlsoAskedSearch,
  useAlsoAskedSearches,
  useAlsoAskedStatus,
} from "@/lib/hooks/useVendorSources";

const DEPTHS = [
  { value: 1, label: "Depth 1 — direct questions (1 credit/term)" },
  { value: 2, label: "Depth 2 — + related questions (1 credit/term)" },
  { value: 3, label: "Depth 3 — full tree (4 credits/term)" },
];

export function SourceAlsoAskedCard() {
  const { data, error, isLoading } = useAlsoAskedStatus();
  const { data: searches, mutate: mutateSearches } = useAlsoAskedSearches();
  const depthId = useId();
  const [keyword, setKeyword] = useState("");
  const [depth, setDepth] = useState(2);
  const [fresh, setFresh] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const [accountNotice, setAccountNotice] = useState("");
  const [checkingAccount, setCheckingAccount] = useState(false);

  const ready = Boolean(data?.enabled && data.approved && data.configured && keyword.trim());

  const checkPlan = async () => {
    setCheckingAccount(true);
    setAccountNotice("");
    try {
      const account = await checkAlsoAskedAccount();
      if (account.ok) {
        setAccountNotice("Account reachable. The live API is available for searches.");
      } else if (account.status === "insufficient_plan") {
        setAccountNotice(
          "The key is valid, but this account has no live API plan. Upgrade to Pro before searching.",
        );
      } else if (account.status === "insufficient_credits") {
        setAccountNotice("The account has no credits left for this billing period.");
      } else {
        setAccountNotice(account.message || "The AlsoAsked account could not be read.");
      }
    } catch (err) {
      setAccountNotice(err instanceof Error ? err.message : "Could not check the AlsoAsked account");
    } finally {
      setCheckingAccount(false);
    }
  };

  const queue = async () => {
    if (!ready) return;
    setBusy(true);
    setNotice("");
    setActionError("");
    try {
      const result = await queueAlsoAskedSearch({
        terms: [keyword.trim()],
        depth,
        fresh,
      });
      setNotice(`Queued AlsoAsked search (task ${result.task_id}).`);
      mutateSearches();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not queue AlsoAsked search");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel p-6" aria-labelledby="alsoasked-heading">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 id="alsoasked-heading" className="text-lg font-semibold text-ink">
            AlsoAsked — People Also Ask
          </h3>
          <p className="mt-1 text-sm text-muted">
            Live Google PAA questions, answers and AI Overview sources. AlsoAsked does not
            return search volume or CPC; no values are invented.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant={data?.enabled ? "success" : "warning"}>
            {data?.enabled ? "Enabled" : "Disabled"}
          </Badge>
          <Badge variant={data?.approved ? "success" : "warning"}>
            {data?.approved ? "Approval recorded" : "Approval required"}
          </Badge>
          <Badge variant={data?.configured ? "success" : "warning"}>
            {data?.configured ? (data.sandbox ? "Sandbox key" : "Live key") : "No API key"}
          </Badge>
        </div>
      </div>

      {isLoading ? (
        <div className="mt-4">
          <Spinner size="sm" />
        </div>
      ) : error ? (
        <p className="mt-4 text-sm font-medium text-danger" role="alert">
          Could not load AlsoAsked status.
        </p>
      ) : (
        <>
          <p className="mt-4 text-sm text-muted">{data?.note}</p>
          {!data?.approved && (
            <p className="mt-2 text-sm font-medium text-warning" role="status">
              Set <code className="kbd">ALSOASKED_STORAGE_APPROVED=true</code> only after written
              permission for the stored PAA snapshot is recorded.
            </p>
          )}
          <div className="mt-4 grid max-w-xl gap-4 sm:grid-cols-[minmax(0,1fr)_12rem]">
            <Input
              label="Search term"
              value={keyword}
              onChange={(event) => setKeyword(event.target.value)}
              placeholder="gutter guards"
              hint="Repeat searches reuse the stored snapshot for 24 hours unless Fresh is on."
              className="focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
            />
            <div>
              <label htmlFor={depthId} className="mb-1 block text-sm font-medium text-ink">
                Depth
              </label>
              <select
                id={depthId}
                value={depth}
                onChange={(event) => setDepth(Number(event.target.value))}
                className="w-full rounded-control border border-line bg-surface px-3 py-2 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
              >
                {DEPTHS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <label className="mt-3 flex items-center gap-2 text-sm text-ink">
            <input
              type="checkbox"
              checked={fresh}
              onChange={(event) => setFresh(event.target.checked)}
              className="h-4 w-4 rounded border-line text-accent focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
            />
            Fresh — bypass the 24-hour cache and spend credits now
          </label>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <Button onClick={queue} loading={busy} disabled={!ready} variant="secondary">
              Queue PAA search
            </Button>
            <Button onClick={checkPlan} loading={checkingAccount} variant="ghost">
              Check plan and credits
            </Button>
          </div>
          {accountNotice && (
            <p className="mt-3 text-sm text-muted" role="status">
              {accountNotice}
            </p>
          )}
          {actionError && (
            <p className="mt-3 text-sm font-medium text-danger" role="alert">
              {actionError}
            </p>
          )}
          {notice && (
            <p className="mt-3 text-sm text-success" role="status">
              {notice}
            </p>
          )}
          {searches && searches.searches.length > 0 && (
            <div className="mt-5">
              <h4 className="text-sm font-semibold text-ink">Recent searches</h4>
              <ul className="mt-2 divide-y divide-line-soft text-sm">
                {searches.searches.slice(0, 5).map((search) => (
                  <li key={search.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                    <span className="min-w-0 truncate text-ink">
                      {search.terms.join(", ")}
                      <span className="ml-2 text-muted">
                        {search.question_count} questions · {search.ai_overview_count} with AI Overview
                      </span>
                    </span>
                    <a
                      className="text-accent underline underline-offset-2"
                      href={`/reporting/also-asked?search=${encodeURIComponent(search.search_id)}`}
                    >
                      View
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </section>
  );
}
