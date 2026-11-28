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
