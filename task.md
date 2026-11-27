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

Six-source SEO connectors remain a separate backlog; Phase 0 is not started. The plan
and research live in `/home/roberto/Documents/mmgg/RAGv2/ragseo-docs-archive/`.

## Step 8 — prod portability

- [x] Repoint prod backend/worker doctrine mount to tracked `./backend/doctrine`; update `backup_db.sh` and `restore_doctrine.sh` to match (the two trees were byte-identical)
- [x] Align dev CORS to `localhost:6969,192.168.0.19:6969`; prod keeps same-origin Caddy default and an unset `NEXT_PUBLIC_API_URL`
- [x] Note/resolve Caddy port 80 conflict: host 80 is taken by `pihole`; prod mapping is now `${CADDY_HTTP_PORT:-80}:80` (validate with `CADDY_HTTP_PORT=8083`)

## Step 9 — celery-beat (separate backlog)

- [ ] Add `celery-beat` service to both compose files
- [ ] Start and verify beat scheduler

## Step 10 — final verification

- [x] 348 backend tests pass; Alembic head/current `0012_content_calendar`; health/login/calendar/docs API 200
- [x] Frontend `npx tsc --noEmit` and `npm run lint` clean; `/calendar?new=1` 200; login smoke test 200
- [x] Docker services reviewed; app tree 612 MB; build cache 72 GB (57 GB reclaimable, left alone — shared with other projects)

Note: the merge of W into O duplicated one `ContentCalendarEntry.__table__` line in
`backend/tests/conftest.py`; the duplicate broke teardown and cascaded into 279
failures/errors. Fixed and re-verified (348 passed).
