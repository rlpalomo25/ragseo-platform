# Execution checklist — Content Calendar on :6969

- [x] Port backend calendar model/schema/service/router into the worktree
- [x] Add `0012_content_calendar` migration after `0011_editable_doctrine`
- [x] Register model in `models/__init__.py` and router in `main.py`
- [x] Port backend tests and add the table to the test fixture
- [x] Port frontend types/hooks
- [x] Rewrite `app/calendar/page.tsx` with worktree tokens + accessible primitives
- [x] Add top-level "Calendar" nav group with "View calendar" and "New entry" submenu items
- [x] Update `system_architecture.md`
- [x] Run tsc, lint, contrast script, build, backend tests
- [x] Apply migration, recreate backend, verify API + page over HTTP

## Verification results (2026-11-25)

- `npx tsc --noEmit` — clean
- `npm run lint` — clean
- Intopia contrast script — 44/44 pass
- `npm run build` — includes route `/calendar`
- `pytest -m "not integration"` — 348 passed
- `alembic current` — `0012_content_calendar`
- `GET /api/health` — 200
- `POST /api/auth/login` (admin) — 200
- `GET /api/calendar` (authenticated) — 200 `{"entries":[]}`
- `GET http://192.168.0.19:6969/calendar` — 200, serves `app/calendar/page.js`

# Execution checklist — lightweight reconciliation (2026-11-26)

Plan: the step-by-step breakdown in chat. `W` = this worktree, `O` = original checkout.
DB snapshot: `/tmp/opencode/ragseo-before-lightweight.sql`.
Safety commit: `be34568` on branch `lightweight-cleanup`.

## Step 0 — safety snapshot

- [x] Record live HTTP state (health/login/docs/calendar all 200)
- [x] Commit W as `lightweight-cleanup` (symlink `frontend/node_modules` deliberately untracked)
- [x] Preserve O uncommitted calendar work (no deletions)
- [x] Take DB snapshot before any migration/deployment change

## Step 1 — low-risk frontend cleanup

- [x] Delete dead `DoctrineUploadCard.tsx` / `DoctrineManageCard.tsx`
- [x] Prune doctrine-only exports in `useIngest.ts` and `types/ingest.ts`
- [x] Remove unused `.hairline` / `.no-print` CSS and stale tsconfig include
- [x] Optional: drop `output: "standalone"` from `next.config.mjs`
- [x] Verify `npx tsc --noEmit`, `npm run lint`, and HTTP 200 on `/docs`, `/calendar`, `/ingest`

## Step 2 — low-risk backend cleanup

- [x] Remove dead `parse_date()` in `external_ingest.py`
- [x] Remove unused `app/schemas/__init__.py`
- [x] Remove duplicate `POST /api/docs/reingest`; README and plan now point to `/api/ingest/reingest`
- [x] Verify 348 backend tests pass and API health/login/calendar are 200

## Step 3 — dependency/runtime trim

- [x] Move `pytest==8.3.3` to `requirements-dev.txt`; production image no longer installs it
- [x] Lazy-load Anthropic in `llm_client.py` (TYPE_CHECKING + in-function imports)
- [x] Keep `kombu==5.4.2` + `redis==5.1.0` pins and explicit `python-dotenv` pin
- [x] Trim `uvicorn[standard]` to plain `uvicorn`; compose already overrides CMD without `--reload`
- [x] Build backend/celery from worktree context via overlay; 348 tests pass; health/login/calendar 200; worker ready

## Step 4 — cache/artifact cleanup

- [x] Delete stale `O/frontend/.next` (129 MB + 25 MB root-owned residue) and TS caches
- [x] Delete Python caches and ruff caches (0 remaining)
- [x] Prune dangling Docker images only — 3.636 GB reclaimed
- [x] Archive research/report docs to `/home/roberto/Documents/mmgg/RAGv2/ragseo-docs-archive/`
- [x] Update archived SEO plan paths to the archive location

## Step 5 — frontend/deployment consolidation

- [x] Final source of truth is O (`main`); W merged into O with `-X theirs`
- [x] Merge W commits into O; migration/design conflicts resolved in favour of W
- [x] Fold overlay mounts (`alembic`, `requirements-dev.txt`) into base compose; W overlay no longer needed for live stack
- [x] Serve rebuilt frontend from compose on `:6969` (`6969:3000`, HTTP 200)
- [x] Stop host `next dev`; build/start compose frontend (bundle bakes LAN API URL)
- [x] Retire `:3000` mapping — no listener on `:3000` remains
- [x] Remove W's `frontend/node_modules` symlink; keep O's real `node_modules` for tsc/lint

## Step 6 — migration consolidation

- [x] Delete O's competing `0011_content_calendar.py`
- [x] Verify one Alembic head (`0012_content_calendar`) and current revision
- [x] Run `alembic upgrade head` as no-op
- [x] Verify `/api/calendar` (200 authenticated) and `/calendar?new=1` (200, same build as verified earlier)

## Step 7 — Ollama decision

- [x] Decision (2026-11-26): **keep Ollama** and semantic doctrine search; `EMBEDDING_PROVIDER=ollama` unchanged
- [x] No service/depends_on/volume changes needed; container healthy, `/api/tags` 200
- [x] Verified keyword doctrine search still works (`GET /api/docs/search?q=doctrine` returns embedded docs)

Six-source SEO connectors are now an active implementation track. The authoritative
plan and research live in `/home/roberto/Documents/mmgg/RAGv2/ragseo-docs-archive/`.

## Step 8 — prod portability

- [x] Repoint prod backend/worker doctrine mount to tracked `./backend/doctrine`; update `backup_db.sh` and `restore_doctrine.sh` to match (the two trees were byte-identical)
- [x] Align dev CORS to `localhost:6969,192.168.0.19:6969`; prod keeps same-origin Caddy default and an unset `NEXT_PUBLIC_API_URL`
- [x] Note/resolve Caddy port 80 conflict: host 80 is taken by `pihole`; prod mapping is now `${CADDY_HTTP_PORT:-80}:80` (validate with `CADDY_HTTP_PORT=8083`)

## Step 9 — celery-beat (done with SEO Phase 0)

- [x] Add `celery-beat` service to both compose files
- [x] Start and verify beat scheduler

## Step 10 — final verification

- [x] 348 backend tests pass; Alembic head/current `0012_content_calendar`; health/login/calendar/docs API 200
- [x] Frontend `npx tsc --noEmit` and `npm run lint` clean; `/calendar?new=1` 200; login smoke test 200
- [x] Docker services reviewed; app tree 612 MB; build cache 72 GB (57 GB reclaimable, left alone — shared with other projects)

Note: the merge of W into O duplicated one `ContentCalendarEntry.__table__` line in
`backend/tests/conftest.py`; the duplicate broke teardown and cascaded into 279
failures/errors. Fixed and re-verified (348 passed).

# Execution checklist — six-source SEO connectors (Phases 0–6, 2026-11-26/27)

Authoritative plan and research:
`/home/roberto/Documents/mmgg/RAGv2/ragseo-docs-archive/implementation_plan_seo_sources.md`.
Rules: official APIs / MCP / paid CSV only — no scraping, browser automation, CAPTCHA/2FA
bypass or undocumented internal endpoints. Credentials stay backend-only. Every adapter
starts disabled, and paid sources additionally require a recorded written-approval flag.
Measured GSC/GA4 facts and third-party estimates never share a KPI.

## Phase 0 — foundations (commit `0af2ffa`)

- [x] `celery-beat` service in dev + prod compose; named tasks for every source
- [x] Shared source env block (credentials, caps, kill switches, approval gates)
- [x] Read-only credential mounts; pinned Google client libraries
- [x] `0013_source_foundations`: provenance columns, `metric_observations`,
      `source_runs`, `source_quota_ledger`, `v_measured_metrics` / `v_estimated_metrics`
- [x] `source_runs.py` (ledger, fingerprints, observation/quota helpers) and
      `source_limits.py` (Redis locks, rate limits, concurrency slots)
- [x] Seven foundation tests; all adapters default-off

## Phase 1 — Google Search Console (measured)

- [x] `0014_gsc_api`, `GscProperty`, exact `siteUrl` allowlist, `webmasters.readonly`
- [x] Explicit `type` / `rowLimit` / `startRow` / `dataState`; D-3 `final`, D-2/D-1 `all`
- [x] Detail rows never summed into KPIs; provisional rows flagged, not silent
- [x] Admin card + tests; backend/frontend gated by `GSC_ENABLED`

## Phase 2 — Google Analytics 4 (measured)

- [x] `0015_ga4_api`, numeric property IDs only, `BetaAnalyticsDataClient`
- [x] `analytics.readonly`; `runReport` / `getMetadata` / `runRealtimeReport`
- [x] ≤5 concurrent requests/property; realtime never enters history; key events never
      auto-mapped to leads; `has_other_row` / sampled / thresholded preserved
- [x] Admin card + tests; import path and fake-report shape corrected

## Phase 3 — Ahrefs (estimate, code-only)

- [x] `0016_ahrefs_api`, allowlisted v3 endpoints, bearer auth, keyset pagination
- [x] `max(50, row_cost × rows)` unit accounting, cache HIT = 0, monthly cap fail-closed
- [x] `AHREFS_MIRROR_APPROVED` gate, PAYG off by default, "Data by Ahrefs" attribution
- [x] No numeric `spam_score`; admin card + tests

## Phase 4 — AnswerThePublic (estimate, code-only)

- [x] `0017_atp_api`, scoped `atp_pk_live_` PAT gate, `/api/public/v1` only
- [x] Beta-tolerant raw payloads; completion requires `status=completed` + `snapshot`
- [x] 24h dedupe; null volume/CPC preserved; `ATP_STORAGE_APPROVED` gate
- [x] Admin card + tests

## Phase 5 — Ubersuggest (estimate, code-only)

- [x] `0018_ubersuggest_estimates`, official MCP tools only (12 allowlisted tools)
- [x] OAuth with one refresh-and-retry on 401; 429/quota errors never retried blindly;
      tool-level `isError` recorded, not treated as success
- [x] 150 daily searches / 250 monthly credits, same-day subject dedupe, bounded concurrency
- [x] Hash-idempotent paid CSV import with explicit header specs and declared row caps;
      unexpected headers fail loudly; nulls preserved
- [x] `UBERSUGGEST_TERMS_APPROVED` gate; admin card (MCP queue + CSV upload) + 5 tests

## Phase 6 — Visby (estimate, code-only)

- [x] `0019_visby_snapshots`, append-only versioned snapshots keyed to an export hash
- [x] Official Prompt Visibility CSV + five documented MCP tools only; no REST guessing
- [x] Explicit engine roles: Perplexity/Copilot are traffic sources, never visibility engines
- [x] Prompt-set / competitor-set / methodology versions recorded; a methodology change is
      not treated as a real trend; null visibility scores stay null
- [x] `visibility_fusion_daily` view keeps Visby estimates beside (never summed with) GSC facts
- [x] `VISBY_STORAGE_APPROVED` gate; admin card (MCP queue + CSV upload) + 6 tests

## Verification results (2026-11-26/27)

- Targeted source tests: **42 passed** (GSC/GA4/Ahrefs/ATP/Ubersuggest/Visby/foundations/tasks)
- Full backend `pytest -m "not integration" -q`: **386 passed**
- `alembic current`: **`0019_visby_snapshots (head)`**
- Frontend `npx tsc --noEmit` + `npm run lint`: clean
- Intopia contrast script: **44/44 pass** (no failures)
- Live stack: all containers up incl. `celery-beat` (`beat: Starting...`); rebuilt from
  `docker compose -f docker-compose.yml up -d --build frontend`, then `--build` worker/beat
  (a plain `up -d celery-worker celery-beat` reused a stale pre-0019 image and made beat loop)
- HTTP: `:6969` `/`, `/login`, `/calendar`, `/calendar?new=1`, `/ingest` all 200;
  backend `/api/health` 200; admin login 200; `/api/{ahrefs,atp,ubersuggest,visby}/status` 200
  and all report `enabled:false` / `approved:false` (default-off gates intact)

## Still blocked (no credentials or written permission supplied)

- GSC: GCP project, service-account file and exact `siteUrl` strings
- GA4: numeric property IDs and service-account file
- Ahrefs: paid tier, API key, unit cap / PAYG decision and written mirroring permission
- ATP: paid plan, scoped PAT and written storage confirmation
- Ubersuggest: owned account, written NP Digital permission and paid-account confirmation
  of MCP response shapes / CSV headers
- Visby: paid plan / engine choice, written Visby permission and explicit decision against
  browser automation

---

# GSC Reporting — execution checklist (current)

- [x] Add `query_range()` to `gsc_client.py` (bounded row/page overrides, keep `query()` behavior)
- [x] Add `gsc_report.py` service (5 panels, cache, provenance, run ledger, null-safe shaping)
- [x] Add `GET /api/gsc/report` + `GET /api/gsc/report/properties` endpoints
- [x] Add backend tests and run them (407 passed full suite)
- [x] Add frontend report types + SWR hook
- [x] Build `GscReport` component (selector, ranges, KPI tiles, trend, 4 tables)
- [x] Wire the GSC reporting page to the new component
- [x] Type-check + lint frontend (clean)
- [x] Compose rebuild frontend and smoke-test routes/API (all 200)

---

# GSC Page Indexing — execution checklist (current)

- [x] Confirm official API coverage with live URL Inspection and Sitemaps calls
- [x] Add rate-limited inspect/list/get wrappers to `GscClient`
- [x] Add `gsc_indexing.py` with 25-URL cap, append-only cache, provenance and null-safe shaping
- [x] Add reader-accessible top-pages and sitemaps endpoints
- [x] Add indexing tests (measured, cache, missing values, kill switch, reader access)
- [x] Add frontend types, hooks and force-refresh helpers
- [x] Build nested Top Pages / Sitemaps tabs in `GscIndexing`
- [x] Add top-level Performance / Page Indexing tabs to `GscReport`
- [x] Run targeted + full backend tests (16 targeted, 412 full)
- [x] Type-check + lint frontend
- [x] Compose rebuild frontend and live smoke-test both indexing endpoints

---

# Control-room monochrome visual refresh — execution checklist (current)

- [x] Add shared presentation classes to `globals.css` using existing semantic tokens
- [x] Refine AppShell page header and shell rhythm
- [x] Refine Sidebar, Header and NavGroup presentation without changing navigation
- [x] Refine Button, Card, StatusChip, Tabs and Input primitives
- [x] Apply metric/table/control classes to DashboardContent, GscReport and GscIndexing
- [x] Apply the refined card treatment to SourceReportPlaceholder and login
- [x] Run tsc + lint (no host build while compose serves `:6969`)
- [x] Re-run Intopia contrast script against the unchanged palette (44/44)
- [x] Compose rebuild frontend and smoke-test key routes + API health
- [x] Update `system_architecture.md` and `accessibility-audit.md`

---

# Bolder control-room pass — execution checklist (current)

- [x] Darken dark canvas/surface/raised and brighten line; mirror in `palette.json`
- [x] Strengthen panel/header/sidebar/login borders and shadows; add accent rules
- [x] Enlarge page title and KPI values; thicken table headers and add row hover
- [x] Make active nav child and selected tab accent-filled with `accent-ink` text
- [x] Keep semantic landmarks, headings, captions, ARIA tabs and 44px targets unchanged
- [x] Run tsc + lint (no host build while compose serves `:6969`)
- [x] Re-run Intopia contrast script against the updated palette (44/44)
- [x] Compose rebuild frontend and smoke-test key routes + API health
- [x] Update `implementation_plan.md`, `system_architecture.md`, `accessibility-audit.md`

---

# GA4 reporting — execution checklist (current)

- [x] Add `supported_dimensions()` and preserve missing metric values in `ga4_client.py`
- [x] Keep legacy daily-write behaviour explicit when a metric is absent in `ga4_sync.py`
- [x] Add metadata-validated `ga4_report.py` with six bounded, append-only panels
- [x] Add reader endpoints and `force` refresh to `ga4.py`
- [x] Add `test_ga4_report.py` for provenance, cache/force, null handling and reader access
- [x] Add GA4 report types and `useGa4Report` hook
- [x] Build accessible `Ga4Report` with Overview / Landing pages / Audience & device tabs
- [x] Add the Refresh button and wire the reporting page to `Ga4Report`
- [x] Run backend targeted tests (12) and full suite (418)
- [x] Run `npx tsc --noEmit` and `npm run lint`
- [x] Re-run Intopia contrast script (44/44, no new colours)
- [x] Compose rebuild frontend and smoke-test `/reporting/google-analytics` + APIs
- [x] Update `system_architecture.md` and `frontend/design/accessibility-audit.md`
- [x] Add a fresh Traffic acquisition tab with session-share and engagement-rate charts
- [x] Re-run `npx tsc --noEmit` and `npm run lint` after the chart tab; rebuild frontend and smoke-test the new tab

---

# Admin Settings — execution checklist (current)

- [x] Add `AppSetting` model, `0020_app_settings` migration and test-table registration
- [x] Add settings service with defaults, allowlisted validation, audit writes and derived status
- [x] Add admin-only settings router and register it in `main.py`
- [x] Add settings types, hooks, shell and seven route pages
- [x] Reuse the existing user-management list and add a read-only audit panel
- [x] Hide Settings from non-admins and pin the nav group to the bottom on desktop + mobile
- [x] Add safe density / font-scale / reduced-motion hooks for display preferences
- [x] Run targeted + full backend tests
- [x] Run `npx tsc --noEmit` and `npm run lint`
- [x] Re-run Intopia contrast script (unchanged palette)
- [x] Compose rebuild backend + frontend and smoke-test routes, admin `200`, writer `403`
- [x] Update `system_architecture.md` and `frontend/design/accessibility-audit.md`

---

# Visby modules — execution checklist (current)

- [x] Add `0021_visby_modules` and register the four new append-only tables
- [x] Add strict official CSV importers with hash dedupe and run ledger
- [x] Add admin-only module read/import endpoints with provenance and no secret leakage
- [x] Sort tasks by explicit priority rank, never inferred priority
- [x] Replace `/reporting/visby` with seven accessible tabs and provenance panel
- [ ] Human re-authorise Visby MCP and verify the live tool list; OAuth validation logged
  `oauth_refresh_failed` and status now surfaces `reauth_required` without leaking token data
- [ ] Supply official CSV samples for modules without documented exports
- [x] Run targeted (22 passed) + full backend tests (431 passed)
- [x] Run `npx tsc --noEmit` and `npm run lint`
- [x] Re-run Intopia contrast script (unchanged palette)
- [x] Compose rebuild backend + frontend and smoke-test admin `200`, writer `403`, page `200`
- [x] Update `system_architecture.md` and `frontend/design/accessibility-audit.md`

