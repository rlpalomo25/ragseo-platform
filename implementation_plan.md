# Implementation plan — Content Calendar on the live `:6969` UI

## Problem

The content calendar exists only in the original checkout (uncommitted). The live stack on
`:6969` / `:8000` runs this worktree overlay, which has no calendar page, no nav entry, no
backend router/model, and no `content_calendar_entries` table. Goal: make the calendar fully
work in this worktree's UI and API.

## Files to touch

### Backend

- **[NEW] `backend/alembic/versions/0012_content_calendar.py`**
  Copy the table/index/downgrade body from the original checkout's
  `0011_content_calendar.py`, but set `revision = "0012_content_calendar"` and
  `down_revision = "0011_editable_doctrine"`. The live DB is already stamped
  `0011_editable_doctrine`, so a new linear revision applies cleanly; do not reuse the
  conflicting `0011_content_calendar` id.
- **[NEW] `backend/app/models/calendar.py`** — port `ContentCalendarEntry` verbatim.
- **[NEW] `backend/app/schemas/calendar.py`** — port request/response models and the
  status/priority constants verbatim.
- **[NEW] `backend/app/services/calendar.py`** — port CRUD, `create_job_from_entry`,
  `serialize_entry` verbatim (depends on existing `orchestrator.create_job`, `AgentJob`,
  `ContentPublication`, `User`).
- **[NEW] `backend/app/routers/calendar.py`** — port the five `/calendar` routes verbatim
  (writer-gated, audit-logged).
- **[MODIFY] `backend/app/models/__init__.py`** — import and export `ContentCalendarEntry`.
- **[MODIFY] `backend/app/main.py`** — import `calendar` router and register it with
  `prefix="/api", tags=["calendar"]`.
- **[MODIFY] `backend/tests/conftest.py`** — import `ContentCalendarEntry` and add its table
  to `ALL_TABLES` so the SQLite fixture can create/drop it.
- **[NEW] `backend/tests/test_calendar.py`** — port the original checkout's calendar tests.

### Frontend

- **[NEW] `frontend/src/types/calendar.ts`** — port types and `calendarStatusVariant`.
- **[NEW] `frontend/src/lib/hooks/useCalendar.ts`** — port hook and mutation helpers.
- **[NEW] `frontend/src/app/calendar/page.tsx`** — rewrite for this worktree's design system
  rather than copying the old page:
  - Use `AppShell` (owns `<h1>`, AuthGuard, SkipLink, focus management) with eyebrow "Writer",
    title "Content Calendar", and the "New Entry" button as an `actions` slot.
  - Use `Card`/`CardHeader`/`CardContent`, `Button`, `Input`, `Badge`, `Modal`, `Spinner`,
    `Icon` from this worktree's primitives. Semantic tokens only (`ink`, `muted`, `line`,
    `canvas`, `surface`, `raised`, `accent`) — no `gray-*` / `brand-*` utilities.
  - Month grid becomes a semantic `<table>` with `<caption>` naming the month, `<th scope="col">`
    weekday headers, and `<td>` day cells; each entry button carries a descriptive accessible
    name and is at least 44×44px. Keep the 3-per-day limit with a "N more" text indicator.
  - Brand/status/type filters and modal selects get visible `<label htmlFor>` plus matching
    `id`, `min-h-11`, and visible `focus-visible` rings; no `aria-label`-only selects.
  - Modal form: `Input` for title/keyword/dates/notes, labelled `<textarea>` for brief,
    labelled selects for brand/type/priority/status; errors surfaced through `Input.error`
    or `role="alert"` text. Focus trapping is already provided by `Modal`.
  - `Unscheduled` and `Agenda` remain `<section>`s with `<h2>` headings; links and buttons
    have descriptive names and 44px targets.
- **[MODIFY] `frontend/src/components/layout/Sidebar.tsx`** — add
  `{ href: "/calendar", label: "Content calendar", icon: "clock" }` to the existing Writer
  group. Keep the deliberate two-accordion structure.

### Notes

- **[MODIFY] `system_architecture.md`** — record the calendar port, the `0012` revision,
  nav placement, and the accessibility decisions (semantic table, labelled selects).
- **[MODIFY] `task.md`** — execution checklist.

## Verification

1. `npx tsc --noEmit` and `npm run lint` in `frontend/`.
2. Intopia contrast script against `frontend/design/palette.json` (expect 44/44).
3. `npm run build` in `frontend/`.
4. Backend tests in the running container:
   `docker compose ... exec backend python -m pytest -m "not integration"`.
5. Rebuild + force-recreate both backend images with the worktree overlay:
   `docker compose -f <original>/docker-compose.yml -f docker-compose.worktree.yml build backend celery-worker`
   then `up -d --force-recreate backend celery-worker`.
6. Confirm alembic version is `0012_content_calendar`, `/api/calendar` returns 200 for the
   `admin` session, and `http://192.168.0.19:6969/calendar` returns 200.

---

# GSC Reporting page — implementation plan (current)

## Decisions locked by user
- Properties: both `https://mastershield.com/` and `https://kleangutter.com/`, with selector (default first).
- Ranges: 30 days / 3 months / 6 months. No 24-hour view.
- Search types: `webMultimodal` for Days, Pages, Devices, KPI totals. `web` for Queries (Google rejects `query` grouping for `WEB_MULTIMODAL`).
- History: bounded on-demand API reads, append-only cached in `external_exports` with full provenance; `force=true` refreshes.
- Measured facts only: `is_estimate=false`, `signal_family="measured"`, `dataState=final`, end date = Pacific D-3. Missing values stay `null` (rendered `—`), never coerced to `0`.

## Files to touch
- `[MODIFY] backend/app/services/gsc_client.py` — add bounded `query_range(start,end,...)` with optional `row_limit`/`max_pages`; keep `query()` as a one-day wrapper.
- `[NEW] backend/app/services/gsc_report.py` — range math, panel fetches, append-only cache in `external_exports`, run ledger, response shaping.
- `[MODIFY] backend/app/routers/gsc.py` — `GET /api/gsc/report?site_url=&range=&force=` and `GET /api/gsc/report/properties`.
- `[NEW] backend/tests/test_gsc_report.py` — fake-client coverage for range contract, cache reuse, web/webMultimodal split, null preservation, kill switch.
- `[MODIFY] frontend/src/types/ingest.ts` — report types.
- `[MODIFY] frontend/src/lib/hooks/useGsc.ts` — `useGscReport()`, `useGscReportProperties()`, `refreshGscReport()`.
- `[NEW] frontend/src/components/reporting/gsc/GscReport.tsx` — property selector, range toggles, KPI tiles, day trend, four dimension tables, provenance.
- `[MODIFY] frontend/src/app/reporting/google-search-console/page.tsx` — render `GscReport`.

## Verification
1. `npx tsc --noEmit` and `npm run lint` in `frontend/`.
2. Backend targeted + full pytest suite (407 passed).
3. `docker compose -f docker-compose.yml up -d --build frontend`; check `:6969` route and `:8000/api/health`.
4. Live smoke: both properties, all three ranges, cache reuse on second call.

---

# GSC Page Indexing tab — implementation plan (current)

## Decisions locked by user
- Add a second top-level tab inside `/reporting/google-search-console`, sharing the property selector and period.
- Google does not expose the aggregate Page Indexing UI report via API; use official URL Inspection + Sitemaps APIs instead.
- Top Pages: max 25 URLs per property, taken from the Search Analytics `page` panel for the selected range.
- Sitemaps get their own nested tab; Core Vitals is skipped for now because PageSpeed Insights requires a separate API key.
- Measured only, append-only cached, `force=true` refreshes; missing fields stay `null` and render `—`.

## Files to touch
- `[MODIFY] backend/app/services/gsc_client.py` — rate-limited wrappers for `urlInspection.index.inspect`, `sitemaps.list`, `sitemaps.get`.
- `[NEW] backend/app/services/gsc_indexing.py` — top-page URL inspections, sitemap declarations, provenance, cache and null-safe shaping.
- `[MODIFY] backend/app/routers/gsc.py` — reader-accessible `/api/gsc/indexing/top-pages` and `/api/gsc/indexing/sitemaps`.
- `[NEW] backend/tests/test_gsc_indexing.py` — measured/cache/null/kill-switch and reader-access coverage.
- `[MODIFY] frontend/src/types/ingest.ts` — indexing response types.
- `[MODIFY] frontend/src/lib/hooks/useGsc.ts` — indexing hooks and force-refresh helpers.
- `[NEW] frontend/src/components/reporting/gsc/GscIndexing.tsx` — nested Top Pages / Sitemaps tabs.
- `[MODIFY] frontend/src/components/reporting/gsc/GscReport.tsx` — top-level Performance / Page Indexing tabs.

## Verification
1. Targeted pytest (indexing + report + GSC) and full pytest suite in the running container.
2. `npx tsc --noEmit` and `npm run lint` in `frontend/` (no host `npm run build` while compose serves the app).
3. Compose rebuild frontend; smoke-test the GSC route, API health, live top-pages and sitemaps endpoints.

---

# Control-room monochrome visual refresh (current)

## Direction
Approved by user: **Control-room monochrome**. Source direction came from themes.dev MCP
(`initialize` → `tools/list` → `show_item` for `card`, `tabs`, `filter-bar`, `table`,
`stats-01`): hairline-ruled panels, segmented filter/tab controls, right-aligned tabular
figures and restrained use of the yellow-green accent. The free catalogue has no dashboard
template, so the existing shell stays structurally intact; only presentation changes.
No copy, metric, fetch logic, provenance text, route or approval flag changes.

## Files to touch
- `[MODIFY] frontend/src/app/globals.css` — add reusable `.page-head`, `.brand-block`,
  `.control-nav`, `.toolbar`, `.metric-grid`, `.metric-tile`, `.data-table` and `.login-frame`
  classes using only existing semantic tokens; keep contrast-safe colours and reduced-motion.
- `[MODIFY] frontend/src/components/layout/AppShell.tsx` — apply `.page-head`, a subtle
  title rule and tighter action alignment; keep one `<h1>` and route-change focus.
- `[MODIFY] frontend/src/components/layout/Sidebar.tsx` — apply `.brand-block` and
  `.control-nav`; keep all labels, links, icons and drawer behaviour.
- `[MODIFY] frontend/src/components/layout/Header.tsx` — refine sticky top bar, breadcrumb
  separators and user cluster visually; preserve all text and controls.
- `[MODIFY] frontend/src/components/layout/NavGroup.tsx` — refine active rail and child
  link presentation without changing disclosure semantics or tab order.
- `[MODIFY] frontend/src/components/ui/Button.tsx` — add a crisper pressed/hover treatment
  and consistent focus-visible ring; no new variants.
- `[MODIFY] frontend/src/components/ui/Card.tsx` — apply the refined panel rhythm and
  header rule.
- `[MODIFY] frontend/src/components/ui/StatusChip.tsx` — tighter chip layout with the same
  icon+text status semantics.
- `[MODIFY] frontend/src/components/ui/Tabs.tsx` — segmented tab treatment; keep ARIA
  tablist, roving tabindex and Arrow/Home/End handling.
- `[MODIFY] frontend/src/components/ui/Input.tsx` — refine field surface and focus ring;
  keep labels, hints, errors and ARIA wiring.
- `[MODIFY] frontend/src/components/dashboard/DashboardContent.tsx` — use shared metric
  tiles and data-table rhythm; preserve every displayed value and hint.
- `[MODIFY] frontend/src/components/reporting/gsc/GscReport.tsx` — use `.toolbar` for
  property/period controls, `.metric-grid`/`.metric-tile` for KPIs and `.data-table` for
  all four dimension tables; preserve null-as-dash behaviour.
- `[MODIFY] frontend/src/components/reporting/gsc/GscIndexing.tsx` — use the same toolbar,
  metric and table classes for Top Pages and Sitemaps; preserve filters, counts, links and notes.
- `[MODIFY] frontend/src/components/reporting/SourceReportPlaceholder.tsx` — apply the
  refined card header and status presentation; keep exact source text.
- `[MODIFY] frontend/src/app/login/page.tsx` — apply `.login-frame` to the existing two-pane
  card; keep logo, copy, form fields, validation and auth flow unchanged.
- `[MODIFY] frontend/design/accessibility-audit.md` — record the visual pass and re-run the
  Intopia contrast script against the unchanged palette.
- `[MODIFY] system_architecture.md` — persist the new shared-class design contract.

## Verification
1. `npx tsc --noEmit` and `npm run lint` in `frontend/` (no host `npm run build` while compose serves the app).
2. Intopia contrast script against `frontend/design/palette.json` (expect 44/44).
3. `docker compose -f docker-compose.yml up -d --build frontend`.
4. HTTP 200 on `/`, `/login`, `/calendar`, `/reporting/google-search-console` and
   `http://192.168.0.19:8000/api/health`; admin login remains 200.

---

# Bolder control-room pass (current)

## Direction
User confirmed the first restrained pass was not visible enough and chose **Make it bolder**.
Still the same themes.dev-informed control-room language; no information, route, fetch logic,
metric, provenance text or approval flag changes. Only presentation and semantic colour tokens.

## Files to touch
- `[MODIFY] frontend/src/app/globals.css` — darker dark canvas/surface/raised, brighter line,
  thicker panel/header/sidebar borders, accent rule on page head/header/login, larger page
  title and metric values, inset segmented control, stronger table headers and hover rows.
- `[MODIFY] frontend/design/palette.json` — mirror the new dark tokens; re-run Intopia contrast.
- `[MODIFY] frontend/src/components/layout/Sidebar.tsx` — apply `.control-sidebar` to desktop
  rail and mobile drawer.
- `[MODIFY] frontend/src/components/layout/Header.tsx` — current breadcrumb uses accent text,
  still paired with `aria-current="page"`.
- `[MODIFY] frontend/src/components/layout/NavGroup.tsx` — wider active accent rail and an
  accent-filled active child link with `accent-ink` text.
- `[MODIFY] frontend/src/components/ui/Tabs.tsx` — unselected segments get a visible border;
  labels and ARIA tablist contract unchanged.
- `[MODIFY] frontend/src/components/ui/Button.tsx` — bolder label and canvas-based secondary
  surface; variants and focus ring unchanged.
- `[MODIFY] frontend/src/app/login/page.tsx` — apply `.login-aside` and `.login-title`.
- `[MODIFY] frontend/src/components/dashboard/DashboardContent.tsx` — use shared `.metric-value`.
- `[MODIFY] task.md`, `system_architecture.md`, `frontend/design/accessibility-audit.md` —
  record the pass and verification.

## Verification
1. `npx tsc --noEmit` and `npm run lint` in `frontend/`.
2. Intopia contrast script against the updated palette (expect 44/44).
3. `docker compose -f docker-compose.yml up -d --build frontend`.
4. Smoke-test the same routes plus admin login and API health.

---

## GA4 reporting — approved 3-tab implementation

Scope approved by the user: three reader-facing tabs plus a Refresh button.

- **Overview**: daily trend + `sessionDefaultChannelGroup`; sessions, users, new users,
  engaged sessions, engagement rate, page views, key events.
- **Landing pages**: range-aggregated `landingPage`; sessions, engaged sessions,
  engagement rate, views/session, key events.
- **Audience & device**: toggle between `deviceCategory` and `country`; sessions,
  engaged sessions, engagement rate, average session duration, key events.
- **Refresh**: `force=true` bounded re-pull, append-only snapshot, no overwrite.

### Files to touch
- `[MODIFY] backend/app/services/ga4_client.py` — `supported_dimensions()` and preserve
  missing metric values as `None` in normalised rows.
- `[MODIFY] backend/app/services/ga4_sync.py` — keep legacy daily columns explicit when
  a metric is absent; skip absent observations rather than inventing zeroes.
- `[NEW] backend/app/services/ga4_report.py` — metadata intersection, six bounded panels,
  fingerprinted append-only `external_exports` snapshots, final D-3 / provisional D-1..D-2.
- `[MODIFY] backend/app/routers/ga4.py` — reader endpoints `/api/ga4/report/properties`
  and `/api/ga4/report` with `force`.
- `[NEW] backend/tests/test_ga4_report.py` — provenance, cache, force, missing-value and
  reader-role tests.
- `[MODIFY] frontend/src/types/ingest.ts` — GA4 report types.
- `[NEW] frontend/src/lib/hooks/useGa4Report.ts` — report hook + `refreshGa4Report`.
- `[NEW] frontend/src/components/reporting/ga4/Ga4Report.tsx` — three accessible tabs,
  property/range controls, Refresh button, KPI tiles, tables and provenance panel.
- `[MODIFY] frontend/src/app/reporting/google-analytics/page.tsx` — mount `Ga4Report`.

### Explicitly excluded
Content-pages tab, GA4-side Search Console reports, realtime-as-history, event dumps,
revenue reports and cross-property rollups.

---

## Admin Settings — approved 2026-11-28

Decisions locked by the user: admin-only access; seven sections (General, Reporting defaults,
Source status, Accessibility/display, Writing workflow, Users & audit, System health); source
control is read-only status; the Settings nav group sits at the bottom of both the desktop
sidebar and the mobile drawer. Display preferences are per-admin-browser only. Credentials,
kill switches and the three paid-source approval flags stay in backend config and are never
editable from this UI.

### Files to touch
- `[NEW] backend/app/models/settings.py` + `0020_app_settings` — one validated JSON value per key.
- `[NEW] backend/app/services/settings_service.py` — code defaults, DB overrides, allowlisted
  values, derived source/system status, audit writes.
- `[NEW] backend/app/routers/settings.py` — admin-only read, patch and status endpoints.
- `[MODIFY] backend/app/main.py`, `models/__init__.py`, `tests/conftest.py` — registration.
- `[NEW] backend/tests/test_settings.py` — admin gate, defaults, validation, audit, no secrets.
- `[NEW] frontend/src/types/settings.ts`, `lib/hooks/useSettings.ts`,
  `lib/hooks/useDisplayPreferences.ts` — typed document, dirty state, local display prefs.
- `[NEW] frontend/src/components/settings/*` — shell, editable sections, read-only status,
  audit panel.
- `[NEW] frontend/src/app/settings/**` — seven routes plus `/settings` redirect.
- `[MODIFY] frontend/src/components/layout/Sidebar.tsx`, `Header.tsx`, `ui/Icon.tsx`,
  `app/globals.css` — bottom-pinned admin-only nav group and display preference hooks.
- `[MODIFY] frontend/src/app/admin/users/page.tsx` — export the existing user list for reuse.
- `[MODIFY] task.md`, `system_architecture.md`, `frontend/design/accessibility-audit.md`.

### Verification
1. `pytest tests/test_settings.py` then the full backend suite.
2. `npx tsc --noEmit` and `npm run lint` (no host `npm run build` while compose serves `:6969`).
3. Intopia contrast script against the unchanged palette.
4. Compose rebuild backend + frontend; apply `0020_app_settings` on boot.
5. HTTP smoke: seven settings routes, `/api/settings` 200 for admin / 403 for writer,
   source and system status read-only, admin login still 200.

---

## Visby modules — approved 2026-11-28

Goal: bring the seven requested Visby surfaces into `/reporting/visby`: Prompt visibility,
Competitors, Citations, Tasks (sorted by priority), Content, Gap Analysis and Reviews.

### Source constraints

- Official OAuth MCP and user-provided official CSV exports only. No REST guessing, scraping,
  browser automation, CAPTCHA/2FA bypass or private endpoints.
- The public MCP docs still list five tools; the live token currently returns `401 invalid_token`
  and refresh returns HTTP `400`, so human re-authorisation is required before a live pull.
- Only Prompt Visibility CSV is publicly documented as an export. The other modules are built as
  strict importers keyed to canonical headers; unknown headers fail loudly until real Visby
  samples are supplied or Visby publishes a sanctioned tool/export.
- Visby values stay estimates. They are never written to GSC/GA4 fact tables and are never summed
  with measured data.

### Files to touch
- `[NEW] backend/alembic/versions/0021_visby_modules.py` — append-only module tables and
  `source_kind` widening after `0020_app_settings`.
- `[MODIFY] backend/app/models/visby.py`, `models/__init__.py`, `tests/conftest.py` —
  register `VisbyTask`, `VisbyContent`, `VisbyGapAnalysis`, `VisbyReview`.
- `[NEW] backend/app/services/visby_modules.py` — strict official CSV importers, hash dedupe,
  run ledger, provenance and read models.
- `[MODIFY] backend/app/services/visby_sync.py`, `routers/visby.py`, `tasks.py`, `celery_app.py`
  — source-kind mapping, admin reads/imports and bounded sweeps.
- `[NEW] backend/tests/test_visby_modules.py` — gate, schema strictness, dedupe, null semantics,
  priority order and no secret leakage.
- `[NEW] frontend/src/types/visby.ts`, `lib/hooks/useVisby.ts`,
  `components/reporting/visby/*.tsx` — typed seven-tab reader with provenance.
- `[MODIFY] frontend/src/app/reporting/visby/page.tsx` — replace the placeholder.
- `[MODIFY] task.md`, `system_architecture.md`, `frontend/design/accessibility-audit.md`.

### Verification
1. Targeted backend Visby tests plus the full backend suite.
2. `npx tsc --noEmit` and `npm run lint`.
3. Intopia contrast script against the unchanged palette.
4. Compose rebuild backend + frontend; apply `0021_visby_modules`.
5. HTTP smoke: admin module/status endpoints `200`, writer `403`, `/reporting/visby` `200`,
   no token or `credential_ref` in any response.

### Verification results (2026-11-28)
1. Targeted Visby tests: 22 passed; full backend suite: 431 passed.
2. `npx tsc --noEmit` and `npm run lint` clean.
3. Intopia contrast script against unchanged `palette.json`: 44/44 pass, 0 failures.
4. Compose backend + frontend rebuilt; `alembic current` is `0021_visby_modules (head)`.
5. Live smoke: admin `/api/visby/status` and all seven module reads `200`; temporary writer
   `403` on status, reads and import; `/reporting/visby` `200`; no token or `credential_ref` in
   any response. A sanctioned OAuth validation run logged `oauth_refresh_failed` and status now
   reports `reauth_required` without printing token material.
6. Existing official MCP snapshot insights are read for Tasks (50 shown from 70), Content (21),
   Gap Analysis (50 shown from 365) and Reviews (22); review bodies and brief bodies never leave
   the raw append-only export. Prompt visibility, competitors and citations stay empty until a
   sanctioned export with those fields is supplied.
