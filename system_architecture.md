# Frontend architecture — Control Room UI

Persistent notes for future changes. This worktree is an isolated copy; the original
working tree was not modified.

## Design system

- `tailwind.config.ts` maps semantic colour names (`canvas`, `surface`, `raised`, `line`,
  `ink`, `muted`, `accent`, `info`, `success`, `warning`, `danger`) to CSS variables declared
  in `src/app/globals.css` for `:root` and `.dark`. Components should use these names only —
  do not reintroduce `gray-*`/`brand-*` colour utilities.
- Light/dark flip happens by toggling `.dark` on `<html>` (`useTheme`); don't duplicate
  `dark:` variants for tokenised colours.
- `panel`, `eyebrow`, `scroll-region`, `kbd`, `markdown` are component classes in
  `globals.css`. `markdown` styles rendered doctrine/draft content without the typography plugin.
- Palette is yellow-green `#BAFF39`, dim grey `#6E6E6E` and white `#FFFFFF`. The exact
  yellow-green is the fill accent in both themes; light-theme accent text/focus uses
  `#557000` because `#BAFF39` on white is 1.20:1. Dark canvas is `#111111`, surfaces are
  stepped greys derived from `#6E6E6E`, and muted text is a lighter grey. Semantic tokens
  remain the only colour API; the legacy `brand-*` scale was removed from `tailwind.config.ts`.
- `frontend/design/palette.json` + `frontend/design/accessibility-audit.md` record the
  contrast evidence. Any colour change must re-run the Intopia contrast script.

## Shell and navigation

- Every authenticated page renders `<AppShell title description eyebrow actions requireAdmin>`.
  AppShell owns `AuthGuard`, `SkipLink`, `Sidebar`, `Header`, the `<main id="main-content">`
  landmark, the single `<h1>`, and focus-on-route-change.
- Never reintroduce the old per-page `Sidebar` + `Header` + `ml-64` wrapper: the sidebar is
  a 15rem grid column on `lg` and a focus-trapped drawer below `lg`.
- `Header` takes `onOpenNav`; `Sidebar` takes `mobileOpen` / `onCloseMobile`. Nav icons come
  from `Icon.tsx`; active state uses `aria-current="page"` plus an accent rail.
- The main nav has four accordion groups: Writer, Calendar, Doctrine and Reporting. Old pages
  (dashboard, exports, pipeline, performance, agents, ingest, users) stay routable by URL but
  are not listed. `NavGroup.tsx` is a button-driven disclosure (`aria-expanded` /
  `aria-controls`) whose panel animates `grid-template-rows` + opacity; children are removed
  from the tab order while collapsed. Every motion transition carries `motion-reduce:transition-none`.
- `Sidebar` calls `useSearchParams()` to match the Writer sub-routes, so `AppShell` wraps it in
  `<Suspense>`; `jobs/page.tsx` wraps `JobsContent` for the same reason.
- Writer submenus open `/jobs?new=1` (auto-opens the existing create-job modal) and
  `/jobs?view=rewrite` (adds a Rewrite button per job that seeds a fresh job from that job’s
  title/brand/type). `/retry` is deliberately not used here: it only accepts failed/cancelled
  jobs, so it cannot rewrite a finished article.

## Primitives

- `StatusChip` is the single status presentation (icon + text + colour). `Badge` is a
  compatibility wrapper so legacy call sites get the same treatment.
- `Modal` uses `createPortal(document.body)`, `useId` for its title, traps focus, applies
  `inert` to `header/nav/main/aside` while open, and restores focus/overflow on close.
- `Tabs` owns roving tabindex and arrow-key handling; `TabItem.content` mounts only for the
  active tab. `ProgressRail` is decorative; its `summary` prop carries the meaning.
- `Input` supports `error` and `hint`, prefixes the field name into error text, and wires
  `aria-invalid`/`aria-describedby`.

## Page structure

- Job workspace (`src/app/jobs/[jobId]/page.tsx`) uses tabs:
  Overview / Stages / Draft / Audit / Publication. Draft renders via `react-markdown` in a
  `.markdown` container with a raw-markdown toggle. Audit is a semantic table including the
  previously ignored `finding.scope` field.
- Dashboard uses semantic `dl`/`table` instead of visual-only bars; bar visuals are
  `aria-hidden` and text carries the value.
- Doctrine (`src/app/docs/page.tsx` → `DocList.tsx`) is a **full-bleed library table**, not a
  boxed two-pane card. `AppShell` accepts `fullWidth` (used only by `/docs`) and drops the
  `max-w-[1400px]` wrapper and outer padding so the toolbar, column headings, rows and
  pagination span the entire window; each section supplies its own small responsive gutter.
  `DocCard` is now a bordered table row (title/filename, classification badges, version,
  chunk-coverage bar, actions, snippet) with no card chrome. Every row has three 44px
  icon+text actions — View / Read, Modify, Delete — with no nested interactive elements.
- `DocReader.tsx` opened by View / Read is a **full-viewport reader** like the editor: it
  portals over the whole screen, with a top bar, a scrollable `DocViewer` article and a
  sticky `DocTableOfContents` rail on `xl`. Escape or the back button closes it; focus is
  trapped, the background is `inert`, and focus returns to the triggering row.
- `DocEditor.tsx` is a **full-viewport editor**, not a dialog card: it portals to
  `document.body`, owns the whole screen with a top bar, a line-number gutter, the Markdown
  textarea and a bottom status bar (Ln/Col, line/word/char counts). The gutter is a div whose
  `translateY(-scrollTop)` mirrors the textarea's own scroll, and `wrap="off"` keeps one text
  line equal to one visual row so the numbers stay aligned. Both use the same 14px/24px
  monospace metrics. Ctrl/⌘+S saves; Escape and the back button close; Tab is left to the
  browser so keyboard users can always leave the editor. The dirty-state guard, focus trap,
  `inert` background and trigger-focus return are implemented locally (the shared `Modal`
  is not used). `DocDeleteDialog` still uses `Modal` to confirm the soft delete.
- Both use `useDocMutations` (`PUT`/`DELETE /api/docs/{id}`) which revalidates every cached
  `/api/docs` key with one `useSWRConfig().mutate` call. Modify/Delete only render for
  admin/writer roles.

## Doctrine write API (new in §8)

- `PUT /api/docs/{id}` accepts `{ content }`, requires writer/admin, updates content, word
  count, hash and `last_updated`, re-chunks/re-embeds via `_rechunk_document`, rebuilds
  references, writes an audit entry and sets `content_overridden = true`.
- `DELETE /api/docs/{id}` is a **soft** delete (`status = "deleted"`), requires writer/admin,
  and is also audit-logged. Retrieval filters on `status = 'active'`, so a deleted document
  leaves agent search immediately. The source file is never touched.
- Live deployment of these changes uses `docker-compose.worktree.yml` as a second `-f`
  overlay on the original compose file. It replaces only the `app`/`alembic`/`tests` bind
  mounts for `backend` and `celery-worker`; doctrine, external and upload folders stay on
  the originals. The entrypoint runs `alembic upgrade head` on boot, so migration `0011`
  is applied automatically. Recreate with
  `docker compose -f <original>/docker-compose.yml -f docker-compose.worktree.yml up -d backend celery-worker`.
- `content_overridden` (migration `0011_editable_doctrine`) is the load-bearing flag: baked
  and uploaded doctrine files are re-scanned hourly by `reconcile_doctrine`, which would
  otherwise restore the old on-disk bytes. Both `_needs_backfill` and `_ingest_one` skip
  overridden rows. A soft-deleted row whose hash still matches the file also stays deleted,
  because `_ingest_one` returns early on an unchanged hash.

## Content calendar (ported 2026-11-25)

- The calendar feature originally lived only in the main checkout (uncommitted). It is now
  part of this worktree: `backend/app/{models,schemas,services,routers}/calendar.py` plus
  `frontend/src/{types/calendar.ts,lib/hooks/useCalendar.ts,app/calendar/page.tsx}`.
- Migration `0012_content_calendar` follows `0011_editable_doctrine`; the main checkout's
  `0011_content_calendar` is a competing head and must not be copied into this worktree.
  The live DB was already stamped `0011_editable_doctrine`, so `upgrade head` applies 0012.
- Navigation: "Calendar" is its own top-level accordion group with two children —
  "View calendar" (`/calendar`) and "New entry" (`/calendar?new=1`). The page reads the
  `new=1` query param (inside `Suspense`, as `/jobs` does) to open the create modal, and
  clears the param with `router.replace("/calendar")` on close. The header "New entry"
  button was removed so the action lives only in the nav submenu.
- The month grid is a semantic `<table>` with a visually hidden `<caption>`, `<th scope="col">`
  weekday headers, and entry buttons whose accessible name carries title, status and date.
  Filters and modal selects have visible `<label htmlFor>`; inputs come from `Input`; the
  modal reuses the shared focus-trapped `Modal`. Only semantic colour tokens are used.

## Frontend on :6969

- Since the lightweight cleanup (Step 5) the live UI is the `ragseo-platform-frontend-1`
  container, mapped `6969:3000`, built from the consolidated `main` checkout with
  `NEXT_PUBLIC_API_URL=http://192.168.0.19:8000` baked into the client bundle. The host
  `next dev -H 0.0.0.0 -p 6969` process and the old `:3000` mapping are retired.
- Never start a host `next dev` on the same port while the compose frontend is running,
  and never run `npm run build` in the source tree while a dev server uses that `.next`
  directory — Next 14 corrupts the chunk manifest (blank/"0" page, `Cannot find module
  './NNN.js'`, `/login` 500).
- Frontend code changes now deploy with `docker compose -f docker-compose.yml up -d --build
  frontend`; the API/browser split and CORS allow `http://192.168.0.19:6969`.
- Embedding provider stays `ollama` by explicit decision (2026-11-26): semantic doctrine
  search is retained. Keyword search also verified through `/api/docs/search`.

## Intel Pack pipeline (2026-12-02)

- A completed analysis run now generates a Doc 300 Intel Pack batch after keyword signals and the executive summary are stored.
- The batch is required to contain exactly two validated Intel Pack objects, ordered by `rank_score`; invalid LLM output falls back to explicit review-required packs rather than inventing evidence.
- `intel_pack_batches` stores the wrapper, validation state, source snapshot, and doctrine provenance. `intel_packs` stores the normalized fields used by future Router handoff.
- Domain-level GA4 totals remain outside keyword evidence and are never copied into an Intel Pack as keyword conversions.
- The API surface is `GET /api/analysis/runs/{run_id}/intel-pack` and `/intel-pack/validation`; the Overview renders the section below the Analyst report.
- Intel Pack and Router Decision are views inside the selected Analysis Run on `/analysis`; there are no standalone Intel Pack or Router Decision pages. The Intel Pack view renders the Router Decision beneath the Intel Pack.
- `router_decision_batches` and `router_decisions` persist routing output, validation state, provenance, and the future Strategist handoff. Missing Page Map evidence remains `review_required`.
- Router fallback is explicit and never assigns a competitor as a brand; unresolved brand assignment is marked `assigned-brand-review`.

## Strategist pipeline (2026-12-03)

- After the latest validated Router Decision batch, Doc 304 Strategist produces one
  `StrategicDirective` per routed keyword. `strategic_directive_batches` stores status,
  validated payload, source snapshot, validation errors, and doctrine provenance;
  `strategic_directives` stores the normalized handoff fields and links back to the
  Router Decision.
- The Strategist is a strategy handoff, not a writer: it does not create finished copy,
  invent metrics, attribute GA4 totals to keywords, claim Page Map matches, or approve
  production. Missing Page Map/cannibalization evidence routes to `human-review`.
- Missing/unavailable Anthropic output produces deterministic directives with `partial`
  status, low confidence, and explicit evidence/prohibited-claim requirements. The UI
  renders this state inside the selected Analysis Run at
  `#strategic-directives-section`.

## Execution Plan pipeline (2026-12-03)

- After the latest validated Strategic Directive batch, Doc 153 Execution Plan Generator
  produces one `ExecutionPlanItem` per directive. `execution_plan_batches` stores status,
  validated payload, source snapshot, validation errors, and doctrine provenance;
  `execution_plans` stores the normalized plan fields and links back to the Strategic
  Directive.
- The Execution Plan follows a two-phase process: Phase 1 generates a skeleton
  (intent_verdict, H1, key takeaways, H2 structure, open questions) that must receive
  human approval via `POST /runs/{run_id}/execution-plans/{plan_id}/approve-skeleton`.
  Phase 2 is per-plan and only runs from `skeleton_approved`:
  `POST /runs/{run_id}/execution-plans/{plan_id}/generate-full-plan` expands the locked
  skeleton into the Doc 153 full structured plan, and
  `POST /runs/{run_id}/execution-plans/{plan_id}/approve-full` approves or rejects it.
  The skeleton checkpoint is Doc 153 Step 0C.
- Phase 2 verifies every locked field (H1, win vector, content angle, intent verdict,
  archetype, page type/subtype, canonical URL, H2 headings and order, TL;DR bullets)
  against the approved skeleton in Python. Drift, schema failures, or an unavailable LLM
  leave `full_plan_payload` untouched and the plan at `skeleton_approved` so the attempt
  can be retried; there is no templated full-plan fallback. Docs 430-434 (Knowledge Graph)
  and Doc 113 (Citation Resource Bank) are not structured data here, so their references
  are stripped server-side and recorded in `doctrine_gaps`.
- Skeleton plans track `human_approval_status` (pending/approved/rejected) and
  `plan_status` (skeleton → skeleton_approved → pending_sot → approved). A successfully
  generated full plan lands in `pending_sot`, because Doc 354 (SOT) is not implemented and
  `faq_section` carries sourced questions only. No plan advances to writer handoff without
  both explicit human approvals.
- Missing/unavailable Anthropic output produces deterministic fallback skeletons with
  `partial` status, low confidence, `brand: "assigned-brand-review"`, and explicit
  `[BLOCKS HANDOFF]` open questions. The UI renders this state inside the selected
  Analysis Run at `#execution-plan-section`.
- The Execution Planner does not invent SERP data, PAA questions, keyword volumes,
  Page Map matches, or brand assignments. All unresolved inputs route to open questions.
- SERP intelligence is wired from two sources: (1) `AnalysisKeywordSignal` persisted
  during the analysis run (page type, position, top competitor, content gaps, question
  count), and (2) the full SERP report from Google Drive via `serp_report.build_report()`
  (content gaps, related questions, competitor coverage, AI overview detail, dominant
  formats, top URLs). Both are optional — the planner degrades gracefully when SERP data
  is unavailable. When present, SERP data informs Doc 153 Steps 0A (Intent Gate),
  0D (Competitor Coverage Map), and Step 1 (Structure Generation). The fallback skeleton
  uses real related questions as `above_fold_faqs` and reports content gaps in open
  questions. The source snapshot records which keywords had SERP coverage.

### Writer/Auditor handoff from an approved full plan

- `POST /runs/{run_id}/execution-plans/{plan_id}/create-job` starts the writer/auditor
  pipeline from a Doc 153 full plan. Only a plan with `plan_status == "approved"` and
  `human_approval_status == "approved"` is eligible; every other state returns `409`.
- The handoff gate and input translation live in `services/analysis/handoff.py`. The
  stored `full_plan_payload` is re-validated against `FullExecutionPlan` on every
  creation, revision, and retry, so a payload edited after approval cannot reach an agent.
- Plan-origin jobs skip the router on purpose: the approved plan already fixes the brand,
  page type, keyword, structure, and evidence decisions. Re-routing could silently
  override a human-approved direction.
- `agent_jobs.source_plan_id` links a job to its plan (database FK; no ORM FK because the
  analysis models use a separate declarative Base). Only one job per plan may be
  `running` or `awaiting_approval`; a new job may start once the previous one is approved,
  failed, or cancelled.
- The writer receives the full approved plan JSON plus the skeleton's locked H1 and meta
  title. The plan is the brief and is marked binding in the prompt. After generation the
  writer overwrites `title`/`meta_title` from the locked plan fields (Doc 153 JSON Drift
  Prevention Rule) and records `execution_plan_id` in its output.
- The writer re-checks the plan at the agent boundary: `execution_plan_id` must resolve to
  a stored plan with both approvals and the submitted payload must equal the stored
  payload. This closes the direct `POST /api/agents/run` route as a bypass.
- The auditor receives the same approved plan and must audit H1/H2 order, meta title,
  canonical URL, CTAs, narrative roles, prohibited moves, honesty constraints, execution
  targets, required entities, internal links, and FAQ questions against it.
- Audit-failure revisions and `retry_job` keep the plan: both dispatch a fresh writer
  stage with the approved plan context instead of falling back to the router brief. If the
  plan is no longer eligible, retry refuses before changing job state.
- `faq_section` still carries sourced questions only (Doc 354/SOT is unimplemented). The
  writer answers from the approved `answer_direction`; no SOT answers are invented or
  attributed to Doc 354.

### Conversational agents (chat)

- `chat_threads` / `chat_messages` (migration `0032_chat`) persist one user's conversation
  with one agent profile. A thread is owned by its creator; every route filters by
  `user_id`, so another user's thread id returns `404`.
- `services/agents/chat.py` is one shared service with four profiles: `analyst`, `router`,
  `writer`, and `auditor`. The profiles differ in system prompt, governing-doc selection, and which
  context blocks they receive; retrieval, history, citations, and streaming are shared.
- Analyst (Clio) threads are run-scoped by migration `0039_chat_thread_run_scope`: they
  carry `run_id`, `keyword`, and `domain`, and the API verifies that the signal exists in
  that run before creating the thread. The analyst context includes the complete stored
  signal evidence and analyst recommendation/insight, so users can ask why a keyword was
  ranked without mutating or re-running the analysis. Zeus exposes Clio on recommendation
  cards and the Analyst mission step; the Agents page exposes the Analyst profile too.
- Chat is read-only advisory. It never approves plans or mutates jobs. The only write it
  can prepare is the writer's `create_writer_job` proposal.
- Each turn retrieves doctrine fresh. The retrieval query is the last three user turns
  concatenated, so follow-ups like "and for Klean Gutter?" keep their subject without an
  extra condensation LLM call. The full (capped) history is passed to the model.
- Brand-scoped threads exclude the other brands' writer playbooks and structure docs via
  `exclude_prefixes` in `retrieve()` (e.g. Klean Gutter excludes `316*` and `130`). This
  prevents cross-brand doctrine leakage.
- Evidence rules are enforced in code, not only in the prompt: if no governing doc and no
  retrieved chunk exists, the service returns a deterministic "I couldn't find doctrine"
  answer without calling the LLM. Otherwise the prompt requires `[Doc N]` citations and
  forbids outside knowledge, invented metrics, plans, and job ids.
- `context_status` on every assistant message reports the brand, cited docs, whether market
  data and performance memory were available, how many approved plans were visible, and
  whether evidence was insufficient. The UI renders this so missing data is explicit.
- The writer may propose a job from an approved plan. It appends a
  `===RAGSEO_ACTION===` JSON block; the service strips it from the displayed answer,
  re-validates the plan with `validate_plan_for_handoff`, rejects active jobs, and stores
  the proposal on the message (`action_status = proposed`). Nothing is dispatched yet.
- `POST /chat/threads/{id}/messages/{message_id}/confirm-action` executes the proposal by
  calling the existing `create_job_from_plan`. The plan id comes from the stored message,
  never the request body, so a tampered client cannot redirect the action. The route
  re-validates eligibility, links the created job, and writes an `AuditLog` entry
  (`chat.create_writer_job`) in the same commit.
- `POST /chat/threads/{id}/messages/stream` returns SSE (`token`, `done`, `error`). The
  generator uses its own session because FastAPI closes yield-dependencies before a
  `StreamingResponse` body is consumed. `Caddyfile` sets `flush_interval -1` on `/api/*`
  so the proxy does not buffer the stream.
- Chat settings: `chat_timeout_seconds` (90), `chat_max_tokens` (2048),
  `chat_retrieval_top_k` (10), `chat_history_messages` (20), `chat_history_chars` (8000).
  `stream_llm()` retries only before the first token so a retry cannot duplicate text.

### Page Map and canonical URL resolution (Doc 153 Step 0 / Step 0B)

- `page_map_entries` is the persisted, per-domain build queue. Rows are synced from the
  real GSC page dimension (`search_console_dims` where `dim_type='page'`) or curated via
  the API. Each row stores the canonical URL/path, anchor keyword, page type, parent
  pillar, build status (`live`, `next`, `queued`, `refresh`, `archived`), what folds in,
  provenance, and aggregated GSC clicks/impressions/position.
- URL normalisation collapses scheme, host, query, fragment, casing, duplicate slashes,
  and trailing slashes. GSC exports that contain the same page under several raw URLs are
  merged into one Page Map row before insert, so a sync is idempotent.
- `services/analysis/page_map.py` matches each directive keyword against the Page Map and
  returns one of four statuses: `matched` (one live page owns the topic), `new_page`
  (stated net-new with a proposed URL), `cannibalization_risk` (multiple live pages
  compete), or `review_required` (missing domain/evidence). Parent hub segments do not
  absorb specific long-tail topics; broader pages surface as candidates instead.
- `folds_in` is an explicit ownership decision, not just metadata: when a keyword matches
  a curated `folds_in` topic, that page is treated as the owner (`matched`) and the plan
  refreshes/extends it instead of creating a duplicate.
- The same keyword can appear under several domains because the analysis measures it
  against every brand. When exactly one of those domains has a Page Map page that owns
  the keyword, the run-level matcher resolves the keyword to that domain using real page
  evidence. If several domains own it, or none does, the result stays `review_required`
  so a human makes the brand decision. No domain is ever guessed. Planning callers
  disable this tie-break, so an execution plan never adopts a canonical URL from another
  brand's domain; those keywords stay `review_required` until routing picks the brand.
- Where a GSC property has no API access (as with `micromeshgutterguards.com`), a real
  GSC export file can be imported (`dim_type='page'` rows) and synced into the Page Map.
  File-based and API-based GSC evidence aggregate identically; provenance records the
  source, so a missing property never becomes an invented page.
- Canonical URLs must be internal lower-case paths with no host, query string, fragment,
  whitespace, or bare site root. Every canonical URL is validated; invalid proposals set
  `requires_human_review`.
- Matches are resolved deterministically after generation and override any URL the LLM
  paraphrased. They populate `existing_content_check`, `canonical_url`,
  `page_map_status`, and `page_map_match` on the skeleton and item, and
  `[BLOCKS HANDOFF]` open questions for unresolved cases. Router decisions validate their
  canonical URL the same way and mark `cannibalization_status`.
- Skeleton approval is gated: when `page_map_status` is `review_required` or
  `cannibalization_risk`, the admin must send `page_map_confirmed: true` or the API
  returns `409`. The GET response overlays live item approval/Page Map state over the
  frozen validated payload so the UI never shows a stale approval.

### Keyword bundle visibility in Zeus

- Completed analysis runs persist `keyword_bundles` and
  `keyword_bundle_members`. Each bundle has one `main_keyword`; supporting
  `cluster` members are exact keywords from the same run.
- Bundles are proposed through the existing LLM client, then validated against
  known signals and intent-family rules. If the LLM is unavailable or returns
  invalid JSON, deterministic lexical grouping is used and the bundle method is
  recorded as `deterministic_fallback`.
- The bundle score is an evidence score, not Google search volume. Missing
  source metrics remain null. Bundles remain `review_required` until Page Map
  ownership is explicitly resolved.
- Zeus exposes the latest completed bundles through
  `GET /api/zeus/keyword-bundles` and renders the main keyword, supporting
  keywords, intent, confidence, evidence score, and review status above its
  recommendation cards.

## Branding

- User-facing product name is **Hephaestus: SEO Engine** (renamed from Odin on
  2026-11-30): sidebar, login, page metadata, docs description,
  README/LICENSE/REQUIREMENTS/plan headings, and the Settings product document.
- Logo is vendored locally at `frontend/public/hephaestus-seo-engine-logo.jpg`
  (1000×1000 source supplied by the product owner). `src/app/icon.png` and
  `src/app/apple-icon.png` are generated from it. Brand marks are decorative
  (`alt=""`, `aria-hidden`) because adjacent text names the product.
- Deliberately **not** renamed: `===RAGSEO_META===` / `===RAGSEO_CONTENT===` delimiters,
  DB/user names, filesystem paths, Docker image tags, SSH key names, package names and
  the `ragseo-theme` localStorage key. These are machine contracts; changing them would
  break ingestion, auth, deployment or saved theme preferences.

## SEO source connectors (Phases 0–6)

Six sources are wired end to end but remain deliberately inert until credentials and
written approval are supplied. The authoritative plan is in
`/home/roberto/Documents/mmgg/RAGv2/ragseo-docs-archive/implementation_plan_seo_sources.md`.

### Non-negotiable rules

- Official APIs / MCP servers / paid CSV exports only. No scraping, browser automation,
  CAPTCHA or 2FA bypass, and no undocumented internal endpoints.
- Credentials and API keys live only in the backend (env + read-only `./secrets` mounts);
  the browser bundle never sees them.
- Every adapter has a kill switch (default off). Paid sources also require a separate
  written-approval flag: `AHREFS_MIRROR_APPROVED`, `ALSOASKED_STORAGE_APPROVED`,
  `SERPER_STORAGE_APPROVED`, `UBERSUGGEST_TERMS_APPROVED`, `VISBY_STORAGE_APPROVED` — enforced
  by `Settings.source_approved()`.
- All observations are append-only and carry provenance (`provenance_source`,
  `import_method`, `capture_method`, `request_fingerprint`, `data_as_of`). A rerun of the
  same request is deduped via `source_runs`; a CSV re-import is deduped by file hash.
- Measured (GSC/GA4/AlsoAsked/Serper) and estimated (Ahrefs/Ubersuggest/Visby) numbers never mix:
  `v_measured_metrics` and `v_estimated_metrics` are the only curated read surfaces, and
  `metric_observations.signal_family` / `is_estimate` are immutable per source family.
- A missing vendor value stays `NULL`; it is never coerced to `0`. Provisional / sampled /
  thresholded data is flagged rather than silently treated as final.

### Storage and services

- Migrations `0013_source_foundations` → `0019_visby_snapshots` add the provenance ledger,
  source run/quota tables, GSC properties, GA4 connections, and per-vendor estimate tables.
  Single Alembic head is the current latest migration.
- `app/services/source_runs.py` owns the run ledger, request fingerprints and observation /
  quota writes; `source_limits.py` owns Redis-backed locks, rate limits and concurrency slots.
- `celery-beat` schedules the source sweeps. Paid-source beat entries no-op until their kill
  switch and approval flag are both on. **When changing migrations, rebuild worker and beat
  with `--build`** — they bake the Alembic script directory and do not mount `backend/alembic`,
  so a plain `up -d` can leave them on a stale image that cannot locate the new head.
- Admin UI lives in `frontend/src/components/ingest/Source{Csc,Ga4,Ahrefs,AlsoAsked,Serper,Ubersuggest,Visby}Card.tsx`
  and is mounted on `/ingest`. Every card shows enabled/approval state and the exact env
  flag needed to activate it; none can bypass the backend gate.
- Reporting (reader-facing) lives at `/reporting/<source>` with a source-specific view;
  the GSC page renders `components/reporting/gsc/GscReport.tsx`. Its data comes from
  `GET /api/gsc/report`, available to any authenticated reader (not just admins), with
  `/api/gsc/report/properties` as the minimal picker feed. Admin sync controls stay on
  `/api/gsc/*` behind `require_admin`.

### Per-source boundaries

- **GSC** — exact `siteUrl` strings only, `webmasters.readonly`; explicit `type`, `rowLimit`,
  `startRow`, `dataState`; D-3 final, D-2/D-1 provisional. Detail rows are stored for drill-down
  but never summed into the KPI tiles. `GscClient.query()` is the one-day sync wrapper over
  `query_range()`; the latter takes optional `row_limit`/`max_pages` caps for top-N panels.
- **GSC reporting** — `services/gsc_report.py` fetches 30d/3mo/6mo on demand, stops at Pacific
  D-3 `dataState=final`, and appends each panel to `external_exports` as
  `source_type=search_console_report_api` with full provenance. A repeat request reuses the
  fingerprinted snapshot; `force=true` appends a new capture instead of overwriting. Days,
  Pages, Devices and totals use `webMultimodal`; Queries uses `web` because Google rejects
  query grouping for multimodal. Absent metrics stay `NULL` and render as `—`.
- **GSC Page Indexing** — the GSC UI's aggregate Page Indexing screen has no public API, so the
  second tab uses official per-URL `urlInspection.index.inspect` results for up to 25 top pages
  from the selected window plus official `sitemaps.list/get` declarations. `services/gsc_indexing.py`
  caches both as append-only `external_exports` (`gsc_url_inspection`, `gsc_sitemaps`,
  `gsc_indexing_top_pages`) with full provenance, `is_estimate=false` and `signal_family=measured`.
  Missing canonicals/verdicts/counts stay `NULL` (rendered `—`); a sitemap total is only shown when
  every contributing value is known. Core Vitals is deliberately absent: PageSpeed Insights needs
  its own API key and the user chose to skip it for now.
- **GA4** — numeric property IDs only, `BetaAnalyticsDataClient`, `analytics.readonly`,
  ≤5 concurrent requests/property, realtime isolated from history; key events are never
  auto-mapped to leads.
- **Ahrefs** — v3 endpoints only, keyset pagination, `max(50, row_cost × rows)` unit accounting
  with cache HIT = 0, monthly cap fail-closed with PAYG off; "Data by Ahrefs" attribution;
  no numeric spam score.
- **AlsoAsked** — `X-Api-Key` against `/v1.1` (live) or the sandbox host; async search with
  bounded polling; flat PAA questions/answers/AI Overview citations; no volume/CPC invented;
  24h dedupe. Plan and credit errors are surfaced verbatim.
- **Serper.dev** — backend-only `SERPER_API_KEY` against `https://google.serper.dev/search`;
  normalized PAA and related-search rows are append-only, measured observations with
  locale, retrieval time, source URL and raw-response provenance. No volume/CPC is inferred.
  Requests are approval-gated, deduplicated for 24 hours and exposed at
  `/reporting/serper`. Historical ATP tables remain read-compatible but ATP routes, tasks and
  UI are retired.
- **Ubersuggest** — 12 allowlisted MCP tools, no REST/internal endpoints; 401 triggers one
  token refresh + retry, 429/quota errors are not blindly retried, tool `isError` is recorded.
  150 daily searches / 250 monthly credits; hash-idempotent CSV with explicit header specs.
- **Visby** — official Prompt Visibility CSV + five documented MCP tools; versioned,
  append-only snapshots with prompt/competitor/methodology versions; Perplexity and Copilot
  are traffic-only sources. `visibility_fusion_daily` shows Visby estimates next to GSC facts
  side by side, never summed into one score.

## Control-room monochrome visual system (2026-11-27)

- Direction came from themes.dev MCP (`card`, `tabs`, `filter-bar`, `table`, `stats-01`):
  monochrome hairline-ruled panels, segmented controls, right-aligned tabular figures and
  restrained accent. No data, copy, fetch logic, provenance or approval flag changed.
- Shared presentation classes live only in `globals.css`: `page-head`, `page-title`,
  `page-description`, `app-header`, `control-sidebar`, `brand-block`, `brand-mark`,
  `brand-name`, `control-nav`, `toolbar`, `toolbar-field`, `field-label`, `segmented`,
  `segment-button`, `metric-grid`, `metric-tile`, `metric-label`, `metric-value`,
  `data-table`, `login-frame`, `login-aside` and `login-title`. Components should use these
  instead of repeating spacing/border combinations.
- Dark tokens are deliberately high-contrast: `canvas #080808`, `surface #1a1a1a`,
  `raised #2e2e2e`, `line #9a9a9a`. Light tokens are unchanged. `.panel`, `.app-header` and
  `.login-frame` use stronger shadows; `.app-header`, `.page-head` and `.login-aside` carry a
  short accent rule. All colours still come from semantic tokens, so the light/dark flip stays
  in `:root` / `.dark`.
- The bolder pass also uses 2px rules on the shell and login frame, 34px KPI figures, an
  inset segmented control, `ink` table headers and a hover tint on table rows. No displayed
  text, data, link, filter, tab behaviour or approval flag changed.
- `Tabs` is a segmented control but keeps the ARIA tablist contract. Active tabs and primary
  buttons switch their focus ring to `accent-ink` because an accent-on-accent ring would be
  invisible. Status chips still pair icon + text.
- GSC Performance, GSC Page Indexing and dashboard KPIs share `metric-grid`/`metric-tile`;
  their tables share `.data-table`. Missing values still render `—` and are never coerced.
- `frontend/design/accessibility-audit.md` records the refresh; the Intopia script must be
  re-run against `frontend/design/palette.json` whenever these tokens change.

## Verification commands

```
cd frontend && npx tsc --noEmit
cd frontend && npm run lint
node <intopia-skill>/scripts/check-colour-contrast.js frontend/design/palette.json
docker compose -f docker-compose.yml up -d --build frontend
```

## GA4 reporting (2026-11-28)

- `services/ga4_report.py` is the measured reporting layer. It calls the property's official
  `getMetadata` once, intersects requested fields, and fetches six bounded `runReport` panels:
  totals, `date`, `sessionDefaultChannelGroup`, `landingPage`, `deviceCategory` and `country`.
  Final reports stop at property-local D-3; `data_state=provisional` may end at D-1 and is
  always labelled. Realtime snapshots never enter this path.
- Every panel is an append-only `external_exports` row with `source_type=ga4_report_api`,
  `is_estimate=false`, `signal_family=measured`, the request fingerprint, quality flags
  (sampled/thresholded/other-row), quota and raw rows. A repeat request reuses the fingerprinted
  snapshot; `force=true` appends a new capture instead of overwriting it.
- Reader endpoints are `/api/ga4/report/properties` and `/api/ga4/report` (with `range` and
  `force`). They use `get_current_user`, not `require_admin`; sync/realtime controls stay admin-only.
- The reader UI at `/reporting/google-analytics` has four tabs: Overview (KPIs + daily trend +
  channels), Traffic acquisition (session-share and engagement-rate bar charts, daily trend and
  channel detail), Landing pages (range-aggregated entry pages) and Audience & device
  (device/country toggle). The Refresh button calls `force=true`, writes a new append-only
  snapshot and updates the provenance panel. Missing metrics stay `NULL` and render as `—`; chart
  geometry is only drawn for measured values, never for absent ones. Key events are counted but
  never mapped to leads. No cross-property rollup is shown while all connections are canonical.

## Admin Settings (2026-11-28)

- `backend/app/models/settings.py` + `0020_app_settings` add one JSON value per allowlisted key.
  `services/settings_service.py` merges code defaults with DB overrides, validates every write,
  derives source/system status from the same config and registries the adapters use, and writes
  an `AuditLog` row in the same transaction. No credentials, kill switches or approval flags are
  writable through this API.
- `routers/settings.py` is mounted at `/api/settings` and every read/write uses `require_admin`.
  Writes are `PATCH /api/settings` with `{section, values}`; status reads are
  `/api/settings/sources` and `/api/settings/system`. Section writes are limited to General,
  Reporting defaults, Writing workflow and Accessibility/display defaults.
- Seven pages live under `/settings/*`, all wrapped by `SettingsShell` (`requireAdmin`) with a
  per-page `nav aria-label="Settings sections"`. Users & audit reuses `UsersContent` from
  `/admin/users` and adds a read-only audit table; Source status and System health are read-only.
- Accessibility/display choices are per-admin-browser (`localStorage`), not workspace data. They
  set `data-density`, `data-font-scale` and `data-motion` on `<html>` and keep the existing theme
  token in sync. No new colours or contrast overrides were introduced.
- `Sidebar` adds a distinct Settings accordion group in a separate named `<nav>`, rendered only
  for `user.role === "admin"`. The desktop rail and mobile drawer are flex columns with the main
  nav as `flex-1` and the Settings block as `mt-auto`, so it stays at the bottom without moving
  Writer, Calendar, Doctrine or Reporting above it.
- Verification: 423 backend tests passed (5 settings tests), `npx tsc --noEmit` and
  `npm run lint` clean, Intopia contrast 44/44, one Alembic head `0020_app_settings`, live
  migration applied, all seven routes 200, `/settings` 307 to General, admin `/api/settings*`
  200, temporary writer `/api/settings*` 403, admin login still 200.

## Visby modules (2026-11-28)

- Scope: Prompt visibility, Competitors, Citations, Tasks sorted by priority, Content, Gap
  Analysis and Reviews. All are vendor estimates with append-only provenance; none enter GSC or
  GA4 measured facts.
- `0021_visby_modules` adds `visby_tasks`, `visby_content`, `visby_gap_analyses` and
  `visby_reviews`, and widens `source_kind` to 40 characters for names such as
  `prompt_visibility_csv`. Natural-id uniqueness is always scoped to `source_export_id`.
- `services/visby_modules.py` accepts only documented/canonical CSV headers. Unknown headers fail
  with an explicit error instead of being renamed silently. Blank values stay `NULL`; explicit
  vendor zero is the only zero. Priority labels map to `priority_rank` 3/2/1, unknown stays `NULL`
  and is never inferred.
- Admin-only reads are `/api/visby/{prompt-visibility,competitors,citations,tasks,content,
  gap-analysis,reviews}`; admin import is `POST /api/visby/import/{module}`. Every row carries
  `source_kind`, `observed_at`, `methodology_version`, `is_estimate` and `signal_family`. No token,
  credential reference or approval flag value is present in responses.
- `/api/visby/status` reports `token_state` from the local token file plus the append-only run
  ledger. It never calls MCP. Auth error codes (`auth_required`, `oauth_required`,
  `oauth_refresh_failed`) newer than the last successful run become `reauth_required`; only the
  state string is returned, never the error body or token material.
- All seven modules also read the append-only `external_exports.raw_payload` from the sanctioned
  MCP tools, accepting both the current top-level `insights` and the legacy `data.insights` shape:
  Tasks from `insights[].tasks`, Content from `CONTENT_BRIEF_GENERATION.brief`, Gap Analysis from
  `CITATION_CONTENT_GAP.gaps`, Reviews from `REVIEW_ANALYSIS.reviews`, Competitors from the unique
  cited domains in `CITATION_CONTENT_GAP.gaps`, Citations from those cited URLs plus
  `UNLIST_REASONS_ANALYSIS.citations`, and Prompt Visibility from
  `CITATION_CONTENT_GAP.gaps[].affectedPrompts` (`yourBrandMentioned` only). Derived rows carry
  `source_kind=mcp_summary_insights` plus the export's fingerprint, methodology and estimate flags.
  Snapshot-derived visibility rows are explicitly partial: prompt scores, engines, positions,
  share-of-voice and similar CSV-only metrics stay `NULL`, never zero. `URGENT` tasks are displayed
  verbatim but keep `priority_rank=NULL` because it is not in the approved High/Medium/Low scale; no
  rank is inferred. Review bodies and brief bodies are never copied out of the raw payload.
- `/reporting/visby` replaces the placeholder with seven tabs. Empty states say that no sanctioned
  data has been imported; blocked modules display the backend note verbatim. Modules with only
  snapshot evidence show that source kind in provenance instead of implying a full CSV read.
- Current live blocker: the stored Visby OAuth token returns `401 invalid_token` and refresh
  returned HTTP `400`. A sanctioned validation run logged `oauth_refresh_failed`, so status shows
  `reauth_required`. A human must re-approve the official MCP connection before live pulls.
  Dashboard-only modules remain blocked until an official CSV/MCP export is available.
- Verification: 22 targeted Visby tests and 431 backend tests passed, `npx tsc --noEmit` and
  `npm run lint` clean, Intopia contrast 44/44, one Alembic head `0021_visby_modules` applied live,
  compose backend + frontend rebuilt, admin module/status endpoints `200`, temporary writer `403`,
  `/reporting/visby` `200`, no token or credential reference in responses. Live snapshot reads
  expose 50 tasks (of 70), 21 content briefs, 50 gaps (of 365), 22 reviews, and partial prompt /
  competitor / citation rows derived from the same snapshot insights (CSV-only metrics stay null).
