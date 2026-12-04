"use client";

import { useMemo, useState, type ReactNode } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import { Tabs, type TabItem } from "@/components/ui/Tabs";
import {
  VISBY_LIMIT,
  useVisbyModules,
  useVisbyStatus,
  type VisbyModules,
} from "@/lib/hooks/useVisby";
import type {
  VisbyCompetitorRow,
  VisbyContentRow,
  VisbyCitationRow,
  VisbyGapAnalysisRow,
  VisbyModuleResponse,
  VisbyPromptVisibilityRow,
  VisbyReviewRow,
  VisbyStatusResponse,
  VisbyTaskRow,
} from "@/types/visby";
import {
  VisbyTable,
  decimal,
  firstText,
  integer,
  link,
  pick,
  text,
  yesNo,
  MISSING,
  type VisbyColumn,
} from "./VisbyTable";

const EMPTY_MESSAGE = "No sanctioned Visby data imported for this module yet.";

function message(error: unknown): string {
  return error instanceof Error ? error.message : "The Visby module could not be read.";
}

function needsReauth(tokenState: string | null | undefined): boolean {
  if (typeof tokenState !== "string" || !tokenState) return false;
  const value = tokenState.toLowerCase();
  return [
    "reauth",
    "re-auth",
    "invalid_token",
    "expired",
    "unauthorized",
    "unauthenticated",
    "token_missing",
    "401",
  ].some((marker) => value.includes(marker));
}

/** A blocked-source note is an alert; ordinary provenance notes are status text. */
function noteIsBlocked(note: string): boolean {
  const value = note.toLowerCase();
  return [
    "sanction",
    "disabled",
    "approv",
    "blocked",
    "no source",
    "token",
    "reauth",
    "re-auth",
    "401",
  ].some((marker) => value.includes(marker));
}

const promptColumns: VisbyColumn<VisbyPromptVisibilityRow>[] = [
  { key: "engine", label: "Engine", render: (row) => text(pick(row, ["engine"])) },
  { key: "visibility", label: "Visibility score", numeric: true, render: (row) => decimal(pick(row, ["visibility_score"])) },
  { key: "mentioned", label: "Mentioned", render: (row) => yesNo(pick(row, ["mentioned"])) },
  { key: "answers", label: "Answers analyzed", numeric: true, render: (row) => integer(pick(row, ["answers_analyzed"])) },
  { key: "observed", label: "Observed at", render: (row) => text(pick(row, ["observed_at"])) },
  { key: "method", label: "Methodology version", render: (row) => text(pick(row, ["methodology_version"])) },
];

const competitorColumns: VisbyColumn<VisbyCompetitorRow>[] = [
  { key: "engine", label: "Engine", render: (row) => text(pick(row, ["engine"])) },
  { key: "share", label: "Share of voice", numeric: true, render: (row) => decimal(pick(row, ["share_of_voice"])) },
  { key: "mention", label: "Mention rate", numeric: true, render: (row) => decimal(pick(row, ["mention_rate"])) },
  { key: "position", label: "Avg position", numeric: true, render: (row) => decimal(pick(row, ["avg_position"])) },
  { key: "visibility", label: "Visibility score", numeric: true, render: (row) => decimal(pick(row, ["visibility_score"])) },
];

const citationColumns: VisbyColumn<VisbyCitationRow>[] = [
  { key: "domain", label: "Cited domain", render: (row) => text(pick(row, ["cited_domain"])) },
  { key: "own", label: "Own domain", render: (row) => yesNo(pick(row, ["is_own_domain"])) },
  { key: "position", label: "Position", numeric: true, render: (row) => integer(pick(row, ["position", "citation_position"])) },
  { key: "prompt", label: "Prompt text", render: (row) => firstText(row, ["prompt_text", "prompt"]) },
];

const PRIORITY_ORDER: Record<string, number> = { high: 3, medium: 2, low: 1, unknown: 0 };

function priorityLabel(value: string | null): string {
  if (!value) return MISSING;
  return value.charAt(0).toUpperCase() + value.slice(1);
}

/** Ranks come from the source; the label order only breaks ties. No rank is invented. */
function sortTasks(rows: VisbyTaskRow[]): VisbyTaskRow[] {
  return rows
    .map((row, index) => ({ row, index }))
    .sort((a, b) => {
      const rankA = typeof a.row.priority_rank === "number" && Number.isFinite(a.row.priority_rank)
        ? a.row.priority_rank
        : null;
      const rankB = typeof b.row.priority_rank === "number" && Number.isFinite(b.row.priority_rank)
        ? b.row.priority_rank
        : null;
      if (rankA !== null && rankB !== null && rankA !== rankB) return rankB - rankA;
      if (rankA !== null && rankB === null) return -1;
      if (rankA === null && rankB !== null) return 1;
      const labelA = PRIORITY_ORDER[(a.row.priority ?? "").toLowerCase()] ?? 0;
      const labelB = PRIORITY_ORDER[(b.row.priority ?? "").toLowerCase()] ?? 0;
      if (labelA !== labelB) return labelB - labelA;
      return a.index - b.index;
    })
    .map(({ row }) => row);
}

const taskColumns: VisbyColumn<VisbyTaskRow>[] = [
  {
    key: "priority",
    label: "Priority",
    render: (row) => {
      const priority = row.priority?.toLowerCase() ?? "";
      const variant =
        priority === "high" ? "warning" : priority === "medium" ? "info" : "default";
      return <Badge variant={variant}>{priorityLabel(row.priority)}</Badge>;
    },
  },
  { key: "rank", label: "Rank", numeric: true, render: (row) => integer(row.priority_rank) },
  { key: "status", label: "Status", render: (row) => text(row.status) },
  { key: "impact", label: "Impact", render: (row) => text(row.impact) },
  { key: "category", label: "Category", render: (row) => text(row.category) },
  { key: "due", label: "Due at", render: (row) => text(row.due_at) },
];

const contentColumns: VisbyColumn<VisbyContentRow>[] = [
  { key: "status", label: "Status", render: (row) => text(row.status) },
  { key: "url", label: "URL", render: (row) => link(row.url) },
  { key: "stage", label: "Funnel stage", render: (row) => text(row.funnel_stage) },
  { key: "updated", label: "Updated at", render: (row) => text(row.updated_at) },
];

const gapColumns: VisbyColumn<VisbyGapAnalysisRow>[] = [
  { key: "prompt", label: "Prompt", render: (row) => text(row.prompt) },
  { key: "competitor", label: "Competitor", render: (row) => text(row.competitor) },
  { key: "score", label: "Opportunity score", numeric: true, render: (row) => decimal(row.opportunity_score) },
  { key: "task", label: "Recommended task ID", render: (row) => text(row.recommended_task_id) },
  { key: "content", label: "Recommended content ID", render: (row) => text(row.recommended_content_id) },
];

const reviewColumns: VisbyColumn<VisbyReviewRow>[] = [
  { key: "rating", label: "Rating", numeric: true, render: (row) => decimal(row.rating, 1) },
  { key: "sentiment", label: "Sentiment", render: (row) => text(row.sentiment) },
  { key: "reviewed", label: "Reviewed at", render: (row) => text(row.reviewed_at) },
  { key: "source", label: "Source URL", render: (row) => link(row.source_url) },
];

interface ModuleState<T> {
  data?: VisbyModuleResponse<T>;
  error: unknown;
  isLoading: boolean;
}

function ModulePanel<T extends object>({
  label,
  state,
  renderRows,
}: {
  label: string;
  state: ModuleState<T>;
  renderRows: (rows: T[]) => ReactNode;
}) {
  const { data, error, isLoading } = state;
  const rows = data?.rows ?? [];
  if (error) {
    return <p role="alert" className="text-sm font-medium text-danger">{message(error)}</p>;
  }
  if (isLoading && !data) {
    return <Spinner />;
  }
  if (!data) {
    return (
      <p className="text-sm text-muted">
        Enter a domain and choose “Load modules” to read sanctioned Visby rows.
      </p>
    );
  }
  return (
    <div className="space-y-5">
      {rows.length === 0
        ? <p className="text-sm text-muted">{EMPTY_MESSAGE}</p>
        : (
          <>
            {rows.some((row) => pick(row, ["source_kind"]) === "mcp_summary_insights") && (
              <p className="flex flex-wrap items-center gap-2 text-sm text-muted" role="status">
                <Badge variant="info">Partial snapshot</Badge>
                Source is MCP snapshot insights; CSV-only metrics stay blank.
              </p>
            )}
            {renderRows(rows)}
          </>
        )}
      <ProvenancePanel rows={rows} note={data.note} label={label} />
    </div>
  );
}

/** Provenance stays attached to the visible module, including when rows are absent. */
function ProvenancePanel({ rows, note, label }: { rows: object[]; note?: string; label: string }) {
  const first = rows[0];
  const estimate = pick(first, ["is_estimate"]);
  const estimateText = typeof estimate === "boolean"
    ? estimate ? "Estimate" : "Not an estimate"
    : MISSING;
  const noteText = text(note);
  return (
    <Card>
      <CardHeader>
        <h3 className="text-sm font-semibold text-ink">Data provenance · {label}</h3>
      </CardHeader>
      <CardContent>
        <dl className="grid gap-2 text-sm sm:grid-cols-2">
          <div><dt className="text-muted">Source kind</dt><dd className="text-ink">{firstText(first, ["source_kind"])}</dd></div>
          <div><dt className="text-muted">Observed at</dt><dd className="text-ink">{firstText(first, ["observed_at"])}</dd></div>
          <div><dt className="text-muted">Methodology version</dt><dd className="text-ink">{firstText(first, ["methodology_version"])}</dd></div>
          <div><dt className="text-muted">Is estimate</dt><dd className="text-ink">{estimateText}</dd></div>
          <div><dt className="text-muted">Signal family</dt><dd className="text-ink">{firstText(first, ["signal_family"])}</dd></div>
        </dl>
        <p
          role={noteText !== MISSING && noteIsBlocked(noteText) ? "alert" : "status"}
          className="mt-3 text-xs leading-relaxed text-muted"
        >
          {noteText}
        </p>
      </CardContent>
    </Card>
  );
}

function StatusStrip({
  data,
  error,
  isLoading,
}: {
  data?: VisbyStatusResponse;
  error: unknown;
  isLoading: boolean;
}) {
  if (error) {
    return (
      <p role="alert" className="rounded-chip border border-line-soft bg-raised px-4 py-3 text-sm font-medium text-danger">
        Visby status is unavailable: {message(error)}
      </p>
    );
  }
  if (isLoading && !data) return <Spinner />;
  if (!data) return null;

  const blocked = !data.enabled || !data.approved;
  const reauth = needsReauth(data.token_state);
  const tokenState = text(data.token_state);
  return (
    <Card role={blocked ? "alert" : reauth ? "status" : undefined}>
      <CardHeader className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-ink">Visby source status</h2>
        <div className="flex flex-wrap gap-2">
          <Badge variant={data.enabled ? "success" : "warning"}>
            {data.enabled ? "Enabled" : "Disabled"}
          </Badge>
          <Badge variant={data.approved ? "success" : "warning"}>
            {data.approved ? "Approved" : "Not approved"}
          </Badge>
          <Badge variant={data.mcp_configured ? "info" : "warning"}>
            {data.mcp_configured ? "MCP configured" : "MCP not configured"}
          </Badge>
          {tokenState !== MISSING && (
            <Badge variant={reauth ? "warning" : "default"}>Token: {tokenState}</Badge>
          )}
        </div>
      </CardHeader>
      <CardContent>
        {blocked && (
          <p className="text-sm font-medium text-ink">
            Read-only warning: the Visby source is disabled or storage approval is not recorded.
            No live pull is attempted.
          </p>
        )}
        {reauth && !blocked && (
          <p className="text-sm font-medium text-ink">
            Read-only warning: the Visby MCP token needs human re-authorisation.
          </p>
        )}
        <p className="mt-2 text-xs leading-relaxed text-muted">{text(data.note)}</p>
      </CardContent>
    </Card>
  );
}

/** Seven read-only Visby surfaces, one bounded domain at a time. */
export function VisbyReport() {
  const [domain, setDomain] = useState("");
  const [appliedDomain, setAppliedDomain] = useState("");
  const status = useVisbyStatus();
  const modules: VisbyModules = useVisbyModules(appliedDomain, VISBY_LIMIT);
  const busy = Object.values(modules).some((module) => module.isLoading);

  const sortedTasks = useMemo(
    () => sortTasks(modules.tasks.data?.rows ?? []),
    [modules.tasks.data]
  );

  const load = () => {
    const trimmed = domain.trim();
    if (trimmed) setAppliedDomain(trimmed);
  };

  const reload = () => {
    void Promise.all(Object.values(modules).map((module) => module.mutate()));
  };

  const items: TabItem[] = [
    {
      id: "prompt-visibility",
      label: "Prompt visibility",
      content: (
        <ModulePanel
          label="Prompt visibility"
          state={modules["prompt-visibility"]}
          renderRows={(rows) => (
            <VisbyTable
              title="Prompt visibility"
              caption={`Sampled Visby prompt visibility rows for ${appliedDomain}. An em dash means the source did not report a value.`}
              rowHeaderLabel="Prompt"
              rows={rows}
              columns={promptColumns}
              rowHeader={(row) => {
                const prompt = firstText(row, ["prompt", "prompt_text", "text"]);
                return prompt === MISSING ? firstText(row, ["prompt_id"]) : prompt;
              }}
            />
          )}
        />
      ),
    },
    {
      id: "competitors",
      label: "Competitors",
      content: (
        <ModulePanel
          label="Competitors"
          state={modules.competitors}
          renderRows={(rows) => (
            <VisbyTable
              title="Competitor benchmarks"
              caption={`Sampled Visby competitor rows for ${appliedDomain}. An em dash means the source did not report a value.`}
              rowHeaderLabel="Competitor"
              rows={rows}
              columns={competitorColumns}
              rowHeader={(row) => {
                const competitor = firstText(row, ["competitor", "competitor_id"]);
                return competitor;
              }}
            />
          )}
        />
      ),
    },
    {
      id: "citations",
      label: "Citations",
      content: (
        <ModulePanel
          label="Citations"
          state={modules.citations}
          renderRows={(rows) => (
            <VisbyTable
              title="Cited sources"
              caption={`Sampled Visby citation rows for ${appliedDomain}. An em dash means the source did not report a value.`}
              rowHeaderLabel="Cited URL"
              rows={rows}
              columns={citationColumns}
              rowHeader={(row) => link(pick(row, ["cited_url", "url"]))}
            />
          )}
        />
      ),
    },
    {
      id: "tasks",
      label: "Tasks",
      content: (
        <ModulePanel
          label="Tasks"
          state={modules.tasks}
          renderRows={() => (
            <VisbyTable
              title="Priority-ordered tasks"
              caption={`Visby tasks for ${appliedDomain}, ordered by source priority. Order is display position; Rank is the vendor rank, blank as an em dash when absent.`}
              rowHeaderLabel="Task"
              rows={sortedTasks}
              columns={taskColumns}
              rowHeader={(row, index) => (
                <span>
                  <span className="mr-2 text-muted tabular-nums">{index + 1}.</span>
                  {firstText(row, ["title"]) === MISSING
                    ? firstText(row, ["task_id"])
                    : firstText(row, ["title"])}
                </span>
              )}
            />
          )}
        />
      ),
    },
    {
      id: "content",
      label: "Content",
      content: (
        <ModulePanel
          label="Content"
          state={modules.content}
          renderRows={(rows) => (
            <VisbyTable
              title="Content inventory"
              caption={`Visby content rows for ${appliedDomain}. An em dash means the source did not report a value.`}
              rowHeaderLabel="Title"
              rows={rows}
              columns={contentColumns}
              rowHeader={(row) => firstText(row, ["title"]) === MISSING
                ? firstText(row, ["content_id"])
                : firstText(row, ["title"])}
            />
          )}
        />
      ),
    },
    {
      id: "gap-analysis",
      label: "Gap Analysis",
      content: (
        <ModulePanel
          label="Gap Analysis"
          state={modules["gap-analysis"]}
          renderRows={(rows) => (
            <VisbyTable
              title="Gap analysis"
              caption={`Sampled Visby gap rows for ${appliedDomain}. An em dash means the source did not report a value.`}
              rowHeaderLabel="Gap type"
              rows={rows}
              columns={gapColumns}
              rowHeader={(row) => firstText(row, ["gap_type"]) === MISSING
                ? firstText(row, ["gap_id"])
                : firstText(row, ["gap_type"])}
            />
          )}
        />
      ),
    },
    {
      id: "reviews",
      label: "Reviews",
      content: (
        <ModulePanel
          label="Reviews"
          state={modules.reviews}
          renderRows={(rows) => (
            <VisbyTable
              title="Review metadata"
              caption={`Visby review metadata for ${appliedDomain}. Review text is never ingested; an em dash means the source did not report a value.`}
              rowHeaderLabel="Platform"
              rows={rows}
              columns={reviewColumns}
              rowHeader={(row) => firstText(row, ["platform"]) === MISSING
                ? firstText(row, ["review_id"])
                : firstText(row, ["platform"])}
            />
          )}
        />
      ),
    },
  ];

  return (
    <AppShell
      eyebrow="Reporting"
      title="Visby"
      description="Read-only, admin-only AI visibility modules. Vendor estimates stay separate from measured GSC and GA4 data."
      requireAdmin
    >
      <div className="space-y-5">
        <StatusStrip data={status.data} error={status.error} isLoading={status.isLoading} />

        <form
          className="toolbar"
          onSubmit={(event) => {
            event.preventDefault();
            load();
          }}
        >
          <div className="toolbar-field min-w-[240px] flex-1">
            <Input
              label="Domain"
              value={domain}
              onChange={(event) => setDomain(event.target.value)}
              placeholder="example.com"
              hint="One domain at a time. Reads are bounded to 50 rows per module."
            />
          </div>
          <Button type="submit" disabled={!domain.trim()} loading={busy}>
            Load modules
          </Button>
          {appliedDomain && (
            <Button type="button" variant="secondary" onClick={reload} disabled={busy}>
              Reload
            </Button>
          )}
        </form>

        <Tabs label="Visby report modules" items={items} />
      </div>
    </AppShell>
  );
}
