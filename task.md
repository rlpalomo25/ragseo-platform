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
