# Zeus — Article Flow & Novice-UX Changes

Zeus is the mission-control view for one article: `/zeus` (recommendations) → `/zeus?job=<id>`
(per-article journey). God names are personas over the real agents
(Clio=Analyst, Pythia=Intel, Hermes=Router, Athena=Strategist, Daedalus=Skeleton,
Hephaestus=Full Plan, Apollo=Writer, Artemis=Auditor, Themis=Final Judgement, Iris=Export).

## Workflow

```mermaid
flowchart TD
    A["Clio recommends<br/>GET /api/zeus/recommendations<br/>(latest completed analysis run, ranked by rank_score)"] --> B{"Plan exists?"}
    B -- "No plan" --> C["Run fresh analysis (admin)<br/>POST /api/analysis/runs · ~10 min<br/>recommendations refresh automatically"]
    C --> A
    B -- "skeleton" --> D["Daedalus · Skeleton<br/>approve / reject (admin)<br/>Page Map confirmation if review_required / cannibalization_risk"]
    D -- "approve" --> E["Hephaestus · Full Plan<br/>generate (admin, takes several minutes)<br/>→ waiting for your approval (pending_sot)"]
    D -- "reject" --> A
    E -- "approve" --> F["Apollo · Writer<br/>POST …/execution-plans/{id}/create-job<br/>only from an approved full plan"]
    E -- "reject" --> D
    F --> G["Artemis · Auditor<br/>audit vs the approved plan"]
    G --> H["Themis · Final Judgement<br/>plan-vs-draft checklist → approve / reject & cancel article"]
    H -- "approved" --> I["Iris · Export<br/>GET /api/jobs/{id}/export.md"]
    H -- "rejected" --> J["Job cancelled (can be retried)"]
```

Every step has a read-only chat with that step's agent (router/writer/auditor profiles,
`job_id`-scoped mission context). Chat can advise and the writer chat can *propose* a job;
it can never approve or mutate an article.

## Changes (2026-12-18, Zeus novice-UX a–j)

All changes are frontend-only (`frontend/src/app/zeus/page.tsx`, hooks reused as-is).
No backend, migration, or API change; all approval gates remain enforced server-side.

| # | Change | Where |
|---|--------|-------|
| a | “Run fresh analysis” button in recommendations (admin; disabled-with-reason otherwise). Handles the backend 409 “already running” case. Recommendations already poll every 30 s, so results appear automatically. Also shows run age and a stale warning when the latest completed run is over a week old. | `ZeusContent` header, reuses `startAnalysisRun()` (`useAnalysis.ts`) |
| b | Human status labels + plain explainers everywhere (`pending_sot` → “Waiting for your approval”, `review_required`/`cannibalization_risk` → Page Map explanations, `canonical`, job/step statuses). | `STATUS_LABELS` / `STATUS_EXPLAINERS` |
| c | Async working states: elapsed timer + `aria-live` status on every guarded action (notably full-plan generation, which can take several minutes), with “keep this page open” copy. Buttons show the existing spinner/busy state for the whole request. | `useElapsed`, `runGuarded`, `act()` |
| d | Admin-only actions are shown disabled with a reason (“Admins only — ask an admin…”) instead of hidden. | `AdminDisabled` |
| e | Human rendering in `FieldList`: lists render as lists, simple objects as sentences, statuses labelled, everything else behind a collapsed “raw details” disclosure instead of a JSON dump. Validation errors render as a list. | `HumanValue` |
| f | Real plan-vs-draft checklist in Final Judgement/Export: H1 match, per-H2 ✓ matched / ✗ missing / + extra (normalised heading compare; no guessed “renamed”). | `planVsDraftDiff` |
| g | Chat starter questions per step (fill the input; nothing auto-sends) and persona reveal (“this is the Writer agent speaking under a persona name”). | `CHAT_STARTERS`, `ZeusChat` |
| h | Confirmation dialog (shared `Modal`, focus-trapped) for reject skeleton, reject full plan, and reject-&-cancel article. | `askConfirm` + `Modal` |
| i | Per-step “Your move: …” line derived from job/plan/step status, plus relative+absolute timestamps (created/last updated) in Overview. | `yourMove`, `formatRelative` |
| j | Recommendation recency label: absolute completion time plus relative age (“3 days ago”) and stale warning. | recommendations header |

## Constraints preserved

- Never invent missing metrics; partial/fallback/human-review states stay visible.
- Only an approved full plan may start a writer job; chat stays read-only advisory.
- Secrets remain only in untracked `.env` / `secrets/`.

## Ask Clio (Analyst)

After an analysis run has stored its keyword signals, Zeus exposes **Ask Clio**
on each recommendation and on the Analyst mission step. Clio is the Analyst
LLM advisor, not the Router persona. Each conversation is bound to the exact
`run_id + keyword + domain`, and the server injects the stored signal evidence,
rank score, source metrics, flags, analyst insight, and analyst recommendation.
Clio can explain or challenge the recorded judgement but cannot re-run the
analysis, edit a score, approve a plan, or create a job. The Agents page also
offers an unscoped Analyst profile for doctrine-level questions.

The API is `POST /api/chat/threads` with:

```json
{
  "agent_type": "analyst",
  "run_id": "<analysis run id>",
  "keyword": "gutter guard cost",
  "domain": "mastershield.com"
}
```

The server rejects missing or mismatched run/keyword signals rather than
allowing a chat to claim context it does not have.

## Verification (dev, 2026-12-18)

- `docker build ./frontend` — green (Next build = lint + type gate).
- Deployed to dev (`docker compose build frontend && up -d --force-recreate frontend`);
  `GET /zeus` → 200; built bundle contains the new UI strings
  (“Run fresh analysis”, “Your move”, “Plan vs draft”).
- Backend (unchanged) sanity: `pytest tests/test_zeus.py tests/test_chat.py` → **37 passed**.

## DataForSEO freshness

DataForSEO is pulled automatically **once a day at 05:45 UTC** by the Celery
task `dataforseo.daily_refresh` (`backend/app/tasks.py`, beat entry
`dataforseo-daily-refresh` in `backend/app/celery_app.py`). The task no-ops
when the source is disabled/unconfigured, skips if a snapshot was already
pulled that UTC day, and logs + swallows API/balance failures (yesterday's
snapshot stays latest; the next day retries). Spend stays capped by
`DATAFORSEO_MAX_COST_PER_REFRESH` (default $1.00; observed ~$0.07/pull).
The manual admin refresh at `/reporting/dataforseo` remains available.
Analysis runs and Zeus recommendations always read the newest snapshot, so
estimates are ready at a moment's notice; a fresh pull only affects runs
created after it (signals are frozen per run).

## Analysis progress on Zeus

The top of `/zeus` shows the active (or latest) analysis run stage by stage:
Analyst scoring → Executive summary → Intel Pack → Router Decision →
Strategist → Execution Plan skeletons, with a live elapsed timer while
running. Backed by `GET /api/zeus/analysis-progress`
(`backend/app/services/analysis/progress.py`), which derives each stage
honestly from committed artifacts (keyword signals, summary, batches):
done / active / pending / failed (stage the run died in) / unavailable
(completed run, generator skipped). Zeus polls it every 4 s during a run
and refreshes recommendations automatically when the run completes.
Note the Analyst stage stores all keywords in one commit at the end, so
it shows as “working” with no partial counts until scoring finishes.

## Deploy (production)

1. Commit + push to `origin/main`.
2. On the VPS (`/opt/ragseo-platform`): `git pull`, then
   `docker compose -f docker-compose.prod.yml build frontend && up -d --force-recreate frontend`
   (backend/worker untouched by this change, but a plain `build … && up -d` also works).
3. Smoke: load `/zeus` — recommendations, “Run fresh analysis”, and a mission step with
   “Your move” must render; `/docs` must still **not** serve Swagger.
4. Operational follow-up: run a fresh prod analysis so recommendations are current
   (prod’s latest completed run predates the Zeus recommendations feature).
