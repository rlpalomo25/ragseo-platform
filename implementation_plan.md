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
