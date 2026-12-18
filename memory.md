# Project Memory — Hephaestus: SEO Engine

> **Read § UI rebuild — 2026-11-24 (near the end of this file) for the current state of the
> in-progress worktree.** The snapshot table below is historical (2026-10-28).

## Objective
Ship a production-grade SEO content platform: weekly external market data (GSC/GA4/Ubersuggest/
calls/leads from `09042026/`) ingested idempotently and wired into agent decision-making (SERP +
Router/Writer data context) — **done and validated 2026-09-10**; and in-app self-service so
writers can manage doctrine without an ops deploy — **Markdown export shipped (`0fa1b6b`), doctrine
 upload shipped 2026-10-01 (validated, committed and deployed 2026-10-01 night)**.

## Dec 2026 state — READ THIS FIRST (supersedes every snapshot below)

**Updated 2026-12-18. `main` = `5e53314` on GitHub/local/dev/prod (prod repo pulled to the
same commit; runtime includes everything below). Working tree clean. Backend suite was
660 passed (2026-12-17) before the Zeus additions (36 zeus/chat tests pass on top).
All secrets live ONLY in each machine's untracked `.env` / `secrets/` — never in this
file or git. Prod SSH: `root@157.230.2.51`, repo `/opt/ragseo-platform`, read-only GitHub
deploy key on the VPS. Deploy = git pull + `docker compose -f docker-compose.prod.yml
build <services> && up -d` (see `prompts/03-push-redeploy.md`). Dev = this machine,
`docker compose` (ports 8000/6969).

### What shipped Dec 16–18
- **All data sources configured on prod** (were all disabled/empty): the prod `.env` had
  zero source credentials and `secrets/` was empty. Copied source config from dev `.env`
  (40 vars, backup `.env.bak.20261216`) + `google-oauth-client.json`, its `.token.json`,
  `visby-oauth.json` into prod `secrets/`. ALSO fixed `docker-compose.prod.yml` missing
  `SERP_*` + 6 Ahrefs env pass-throughs (`b5fc75f`).
- **GSC**: seeded properties + 28-day backfill on prod; MMGG added as
  **`sc-domain:micromeshgutterguards.com`** (URL-prefix form 403s; domain property works).
  `GSC_PROPERTIES` both machines now lists mastershield, kleangutter, sc-domain MMGG.
- **GA4**: seeded 5 connections + 28-day backfill on prod (140 daily rows).
- **SERP/Drive**: verified prod reads folder "Keyword Research" (216 files, 61 parsed runs).
- **Visby MCP fixed properly**: stored refresh token was dead (400). Re-consented twice;
  root bug was the provider's refresh omitting the RFC 8707 `resource` param and sending
  `scope` (endpoint rejects that). Fixed in `visby_oauth.py`, mirrored in new
  `ubersuggest_oauth.py` + `scripts/ubersuggest_oauth.py` consent script (live-verified:
  initialize + tools/list, 21 tools, `list_workspaces` OK). **Refresh tokens rotate
  single-use**, so providers now PERSIST rotated tokens back to the token file
  (`_persist`), and `secrets/` mounts are rw in both compose files (`02fe6dc`).
  Dev and prod have **separate dedicated OAuth clients** (prod `307c6437…`, dev
  `a121bd94…`) so their rotations don't invalidate each other — do NOT copy one
  machine's visby token file over the other's. Monday 07:00 sweep should now work.
- **DataForSEO LIVE** (user created account, $50 top-up): API login/password decoded
  from user-supplied base64 blob (that blob was pasted in chat — regenerating the API
  password someday is tidy, not urgent). Installed dev+prod with backups
  (`.env.bak.20261217b` prod). Auth verified (`20000 Ok`), balance was $50.87.
  Pulls are ~$0.07/pull under the $1.00 cap; snapshot = 221 keywords
  on both. **Daily beat added Dec 18**: `dataforseo.daily_refresh` at 05:45 UTC
  (skips if already pulled that day, failures logged/swallowed) — manual pull from
  `/reporting/dataforseo` still available. First scheduled-style pull verified on dev
  Dec 18 07:15 UTC (221 keywords, $0.066).
- **Prod Anthropic key was invalid** (different key, 401 on every LLM call — only surfaced
  when Zeus chat was tried). Replaced with the valid dev key on prod (backup
  `.env.bak.20261218b`); verified `/v1/models` 200, sonnet-5-5 + haiku-5-5 available.
- **Backup cron INSTALLED on VPS** (was the long-standing 🔴): proof run OK
  (20.8 MB dump + content tar), crontab `15 2 * * *` with explicit PATH, cron active,
  14-day retention in-script. **`OFFBOX NOT CONFIGURED`** — backups are on-host only
  until the user picks a destination for `OFFBOX_CMD` (e.g. rclone gdrive).
- **Manual data import REMOVED from the UI** (user decision, UI-only): `/exports` page
  deleted (404), `ExternalDataCard` deleted, CSV upload sections removed from
  Ubersuggest/Visby cards, upload hooks removed. Backend upload endpoints
  (`/ingest/external/upload|delete`, `/ubersuggest/csv`, `/visby/csv`) intentionally
  KEPT for scripts/internal use. Doctrine upload untouched. RUNBOOK updated.
- **Pipeline speedup (levers 1–4), dev+prod**: Analyst batches parallel
  (`ANALYST_CONCURRENCY=4`, per-worker DB sessions), cross-run evidence-fingerprint
  cache (`analyst_result_cache`, migration 0037), triage cap
  (`ANALYST_MAX_KEYWORDS_PER_DOMAIN=150`; triaged-out keywords take deterministic
  fallback but still store signals), `ANALYST_MODEL=claude-haiku-5-5` for Analyst only
  (planning stages keep Sonnet). Measured: full run **44.0 → 9.1 min**, all stages
  generated. Watch quality drift (Haiku judgments differ: high-revenue counts changed).
- **Break fixes from the Dec 17 full-run test** (660-test suite green; live run found):
  (1) Router Decision died on `varchar(64)` buyer_state/evaluation_state vs LLM prose →
  migration **0036** widens to TEXT (`8cc68d5`). (2) Full-plan generation failed validation
  (invented enum literals + forbidden `language_direction` on secondary CTAs; prompt never
  enumerated literals) → prompt now enumerates every schema literal set (`aa744bf`).
  NOTE: full-plan generation has NOT been re-run live since the prompt fix — first prod
  run will be its proof. Pre-existing fallback skeletons are correctly hard-blocked.
- **All article-writing attempts cleaned** on dev+prod at user request (jobs/stages/tasks/
  job-scoped chats: dev 2 jobs, prod 16 jobs). Pre-clean dumps kept: dev
  `/tmp/opencode/pre-clean-dev-20261218.dump`, prod `backups/pre-clean-20261218.dump`.
  Analysis runs/plans/source data untouched.
- **ZEUS built** (`ec1c852` + recommendations `5e53314`): sidebar section "Zeus"
  (Mission control / Final judgement / Export) → `/zeus` per-article mission view.
  Backend: `GET /api/zeus/jobs|jobs/{id}` (stages + linked plan skeleton/full-plan +
  analysis artifacts + draft + audit + derived steps), `GET /api/zeus/recommendations`
  (latest completed run signals ranked by rank_score, plan-linked). Chat threads gained
  `job_id` (migration 0038): Zeus per-step chat (Clio/Pythia/Hermes/Athena → router
  profile; Apollo → writer; Artemis/Themis/Iris → auditor) injects mission context
  (stages/plan/audit/draft) and inherits job brand. Steps: Clio·Analyst, Pythia·Intel,
  Hermes·Router, Athena·Strategist, Daedalus·Skeleton, Hephaestus·Full Plan,
  Apollo·Writer, Artemis·Auditor, Themis·Final Judgement, Iris·Export. Approvals
  (skeleton/full-plan/article) work in-view; final step shows rendered draft beside
  planned structure. **Zeus now STARTS from recommendations**: "Clio recommends" cards
  walk a keyword skeleton→full plan→writer draft without typing a topic. Dev top rec
  (Dec 18 run `8cc0742d`): "micromesh gutter guards" score 60 with skeleton plan.
  Prod's latest completed run is older (129 keywords, `1ffdd27a`) — run a fresh prod
  analysis to populate current recommendations/plans there.

### Source status summary (Dec 18)
Working: GSC (incl. MMGG sc-domain), GA4, SERP Drive, Visby MCP, Serper (dev-verified;
prod never queued yet), DataForSEO (pull on demand).
Broken/blocked on user-supplied account items: **Ahrefs** 401 dead key (0 data anywhere;
Backlinks/KBT files in `09042026/` are Moz/Ubersuggest formats — do NOT import as Ahrefs),
**AlsoAsked** 402 needs Pro plan (Serper covers PAA meanwhile), **Ubersuggest** no
subscription (OAuth code ready; CSV-only alternative needs just enabled+terms_approved env).
Redundancy verdict (analysis in `docs/SOURCES-PENDING.md`, updated Dec 16): keyword-estimate
cluster triple-wired (Ahrefs/Ubersuggest/DataForSEO) — DataForSEO is the keeper; questions
cluster double-wired (Serper/AlsoAsked) — Serper suffices; AI-visibility partial overlap
(Visby vs SERP Drive). Currently $0 duplicate spend because duplicates are off/broken.

### Still open (next actions)
1. **User-parked: root password rotation** — user said "forget 1 until I say so" (Dec 17).
   Do NOT nag about it; it was re-used for SSH on Dec 17–18 by explicit instruction at the
   time. (No passwords are recorded here.)
2. Ahrefs valid key / AlsoAsked Pro / DataForSEO already live / Ubersuggest optional —
   account items only the user can supply.
3. ~~**Zeus novice-UX fixes**~~ ✅ **SHIPPED Dec 18** (frontend-only `zeus/page.tsx`; flow doc `docs/ZEUS_FLOW.md`): (a) "Run fresh analysis"
   button inside Zeus recommendations (prod recs currently dead-end), (b) human labels for
   statuses (`pending_sot`, page_map, canonical) + plain explainers, (c) async working
   states for Generate-full-plan (elapsed + completion notice; button looks broken for
   ~9 min today), (d) admin actions shown disabled-with-reason instead of hidden,
   (e) human rendering instead of JSON dumps in FieldList, (f) real plan-vs-draft diff
   checklist (matched/missing/renamed) instead of two lists, (g) chat starter questions +
   reveal the real bot behind each god persona, (h) confirm dialogs for reject/cancel,
   (i) per-step "Your move: …" line and timestamps, (j) recommendation recency label.
4. Backup `OFFBOX_CMD` destination (user choice) — cron already installed.
5. Page Map curation (35 review cases from old run `4f6eb194…` — prefer fresh run first);
   writer-live verification on prod (needs an approved plan; first prod analysis run);
   Doc 354/SOT (`faq_section` QA answers) still unimplemented.
6. Branch leftovers: `lightweight-cleanup` worktree (1 docs commit not on main),
   old `Writer` branch. Two stale Serper WIP stashes — superseded, don't pop blindly.

### Standing constraints (unchanged)
Never invent missing metrics; GA4 stays domain-level; preserve partial/fallback/human-review
states; only approved full plans may start writer jobs; chat is read-only advisory (writer
may only propose, confirm re-reads stored plan id); secrets only in untracked `.env`/`secrets/`.

## Where things stand right now (updated 2026-10-28, read this first)
| | |
|---|---|
| Local `main` | `825e101` + **the 2026-10-28 security wave, uncommitted** |
| `origin/main` | `73d2e99` — **8 local commits + this wave NOT pushed** |
| VPS (`157.230.2.51`) | `73d2e99` — deployed and healthy, **no backup cron installed** |
| Backend suite | **341 passed**, ruff clean, both compose configs valid |
| Dev DB | clean: 122 active docs, 3052 chunks, 1635 refs, 0 uploads, 0 missing |
| Dev `admin` | ✅ rotated 2026-10-01; new value not recorded here |

**Next Move:** commit/push the 2026-10-28 security wave, then install the backup
cron on the VPS (still the only unscheduled thing with real consequences). The
wave invalidates every existing session (tokens are now stored hashed), so expect
a one-time re-login for all users after deploy.

## Upload atomicity (fixed 2026-10-01, review pass)
`stage_uploads` originally staged in the **system temp dir** and committed with `shutil.move`.
Two real defects, both found by review of my own `7871532` and both now covered by regression tests:

1. **Non-atomic commit.** `/tmp` is `st_dev=59`, the upload bind mount is `st_dev=38`, so
   `shutil.move` silently degrades to `copy2`+unlink and the destination is observable
   part-written. Measured live: 6 partial states on a 5.5 MB file, 53 on 40 MB. A concurrent
   hourly `reconcile` would ingest a truncated doc. Staging now lives in a dot-prefixed
   `dest/.staging-*/` subdir so the commit is a same-device `os.replace` rename.
2. **Rollback cleaned the wrong path.** The `except` block unlinked the *staged* path, which
   no longer exists after a rename, so the destination copy survived a mid-commit failure
   (proved: `a.md` left behind on an injected ENOSPC). It now tracks and removes the
   destinations *this call* committed.

Scanners hardened to match: both `rglob("*")` walkers used a **basename**-only dot check, and
`rglob` descends *into* dot-dirs, so a staged file inside `.staging-abc/` had an innocent
basename and was ingested. New `is_hidden_path(path, root)` in `services/uploads.py` checks
**every** path component; used at `routers/ingest.py:450` and `services/external_ingest.py:871`.
The doctrine scanner uses non-recursive `iterdir()` + `is_file()` and needed no change.

**Test-design note worth keeping:** the atomicity test asserts the *mechanism*
(`shutil.move` never called, `os.replace` called from inside dest), not a "was a partial size
observed?" result. The suite runs in `tmp_path` under `/tmp`, so a `/tmp`-staged mutant is on
the same filesystem as its destination and its `shutil.move` is atomic anyway — a
result-based assertion passes for that mutant and proves nothing. Verified by mutation:
`/tmp`-staging and the basename-only dot check each fail a specific test.

## Important Details
- Data: **`/home/roberto/RAGv2/ragseo-platform/09042026/`** (56 files, period Aug 28–Sep 3/4 2026). Contains **3 byte-identical duplicate pairs** under different names (verified by sha256); hash-dedup correctly skips them.
- Importer runs **in-memory via Python `zipfile`** (no `unzip` binary); GSC `.csv.zip.zip` are single-level zips (test fixture built nested to prove recursion).
- Deployment: frontend is a Docker `next-server` **prod build, no bind mount → rebuild container per UI change**. Backend + celery-worker bind-mount `./backend/app:/app/app:ro` → deploy via `up -d`. DB: pgvector Postgres via compose. Migrations auto-apply on container start via `backend/docker-entrypoint.sh` (`python scripts/migrate.py`) — no manual alembic step. Full current-state notes: "Deployed state" below + `CONTEXT-2026-09-30.md`. ⚠️ `up -d` never rebuilds — see the gotcha section.
- Alembic chain (current head **0010**): 0001_baseline → 0002_jobs → 0003_local_embeddings → 0004_external_data → 0005_job_stage_idempotency → 0006_doc_number_unique → 0007_login_throttle → 0008_learning_loop → 0009_user_soft_delete → 0010_audit_logs. Conftest `ALL_TABLES` includes external + audit tables (sqlite fixture creates them).
- Tests: **313 passed / 0 failed** as of 2026-10-05. **Runnable on this host, no rebuild needed:**
  `docker compose exec backend python -m pytest -q` — dev compose now mounts `./backend/tests`
  and `./backend/pytest.ini` (the image can never carry them; `backend/.dockerignore` excludes
  `tests/`). Lint without a local binary:
  `docker run --rm -v "$PWD/backend:/w" -w /w ghcr.io/astral-sh/ruff:0.16.8 check app/ tests/`.
  Frontend gate = `docker build ./frontend` (lint + types, full gate in one).
- Compose mounts for backend + worker: `./09042026:/app/external:ro`, `./external_uploads:/app/uploads/external`, `./doctrine_uploads:/app/uploads/doctrine`; `external_data_path=/app/external`, `doctrine_upload_path=/app/uploads/doctrine`. ⚠️ In **prod compose the celery-worker had no `volumes:` block at all** — fixed 2026-10-01; the worker needs the upload mounts or its hourly reconcile misbehaves.
- Writer provenance contract kept intact: market data exposed via new `market_sources` key (NOT `provenance`) to preserve `{"100":..,"130":..,"316":..,"316-C":..}` assertion.

## External-data build (completed)
- **Models + migration**: `backend/app/models/external.py` + `backend/alembic/versions/0004_external_data.py` — `external_exports` (registry, `file_hash` unique), `search_console_dim`, `search_console_daily`, `ai_overview_impressions`, `keyword_estimate`, `backlink`, `top_page`, `call_tracking`, `lead_summary`, `ga4_event`, `domain_report`, `domain_metric`. Registered in `models/__init__.py`.
- **Importer** `app/services/external_ingest.py`: `classify()` (10 types incl. messy names/renamed dups, header-sniff for `_KBT`/`ubersuggest`), parsers, `DOMAIN_ALIASES`+`BRAND_DOMAINS` (kleangutter/mastershield/mmgg; rest = competitors), duration/percent/MDY/MDDD coercers, per-file transactions, `import_external_folder(db, path, force)`. `_read_zip` recursively unwraps nested archives (probe, not extension).
- **API** `app/routers/ingest.py`: `GET /api/ingest/external/status`, `POST /api/ingest/external` (admin). Verified 401/403 + flow in tests.
- **Agent wiring**: `app/services/external_data.py` `build_market_context(db, brand)` → GSC queries/AI-impressions/GA4/calls/leads/backlink-health/top-pages/competitor snapshot. Injected into `app/services/agents/writer.py` (`## Supporting Market Data` block, `market_sources`), `app/services/agents/router.py` (pre-brand context). NOTE: scalar queries use `.scalar()` not `.first()`; Row access via `kw[1]` tuple index.
- **CLI**: `backend/scripts/import_external.py` (`--path`, `--force`).
- **Frontend**: External market data card on `/ingest` (tiles: exports/imported/errors/rows; import button; per-file table w/ type labels) — `frontend/src/types/ingest.ts` ext + `frontend/src/lib/hooks/useIngest.ts` hooks.
- **Live validation**: real folder → **56 files: 53 imported, 3 skipped (dups), 0 errors**; rows by type: search_console 16,875 · keyword_estimate 17,397 · top_page 13,050 · backlink 19,646 (+78 metrics) · calls 375 · GA4 210 · ai_overview 1,155 · leads 12 · traffic reports 55.
  (Skipped rows shown = full counts of the originals: 270/2250/3000.)
- **⚠️ Baseline purged 2026-09-14**: the baked seed was removed from `backend/external` (empty dir kept via `.gitkeep`; scanners skip dotfiles) and all **53 imported exports + detail rows were wiped** from prod. Status now zeroes out; every file listed on `/exports` is a user upload and deletable. To re-bake a baseline later: run `cd backend && ./scripts/sync_doctrine.sh`, commit `backend/external/`, rebuild image, then `RUN_EXTERNAL=1 up` on an empty DB.

## Weekly Import SOP (standard operating procedure)
Full runnable prompts: **`WEEKLY_GSC_IMPORT_PROMPT.md`** (master) + **`prompts/01..05`** (per-step), all addressed to a coding agent.
- **Upload via website (regular users)**: log in → **Weekly Exports** `/exports` → select files → **Upload & Import**. Backend `POST /api/ingest/external/upload` saves to writable `external_upload_path` (`/app/uploads/external`, bind-mounted to `./external_uploads`) and imports immediately; any logged-in user (writer/admin). Per-file error isolation, basename-sanitized filenames, 200 MB/file cap, hash-deduped.
- **Ops/admin offline flow** (or to refresh baked seed folder):
1. Copy fresh exports → `09042026/` (same filename format).
2. `cd backend && ./scripts/sync_doctrine.sh` (mirrors weekly folder → `backend/external/`, doctrine → `backend/doctrine/`; baked content is now git-tracked, so commit the staged copy).
3. Deploy via **git** (repo = private `github.com/rlpalomo25/ragseo-platform`): commit + `git push origin main` locally, then on the VPS `cd /opt/ragseo-platform && git pull origin main && docker compose -f docker-compose.prod.yml build backend celery-worker frontend && docker compose -f docker-compose.prod.yml up -d` (VPS uses a read-only GitHub **deploy key**; `.env`/`external_uploads` are gitignored and survive pulls). Full steps: `prompts/03-push-redeploy.md`.
   - ⚠️ Never push the local dev `.env` — it's gitignored; the rsync-era incident where a bare `rsync ./` clobbered prod `.env` (DB_PASSWORD change → db recreated → backend/worker crash-loop `password authentication failed`) is now impossible. Real prod values live in the VPS `.env`; reference copy `/tmp/opencode/server.env`.
4. Import: first boot auto-runs via `RUN_EXTERNAL=1` (`docker-compose.prod.yml:64-68`); subsequent weeks → admin `POST /api/ingest/external` (auth required). Verify with `GET /api/ingest/external/status`; expect imported=files, skipped=dups, err=0.
Theme: `external_status`/`import_external` scan BOTH baked `/app/external` and upload dir (deduped by hash); uploaded files show under status. Status/import GET+POST remain admin-only; **upload AND delete are writer-open** (`require_writer`). Delete (`DELETE /api/ingest/external/delete`, writer) removes upload-dir files + their DB rows (cascades detail rows explicitly, DB-agnostic); baked files are flagged `deletable: false` and always refused.
Notes: importer is in-memory `zipfile` (no `unzip` binary); hash-dedup skips duplicates regardless of name; forced reload via `python scripts/import_external.py --path ... --force`.

## Audit fixes, wave 1 (2026-09-15, in code — DEPLOYED as of 2026-09-30)
- **Brand keys are canonical**: `mastershield` / `kleangutter` / `mmgg`. `detect_brand` returns `kleangutter`
  (was `klean_gutter`) for all Klean spellings incl. underscore; `BRAND_CONFIG` updated. Fixes Klean jobs
  having NO market context (`DOMAIN_FOR_BRAND` only knew `kleangutter`). See `backend/app/services/doctrine.py`.
- **`retrieval.py`**: `IN :doc_numbers` now uses `bindparam(..., expanding=True)` (raw tuple silently failed →
  applicable-docs context empty). Keyword SQL switched `ILIKE` → `lower()/LIKE` (dialect-agnostic; Postgres+SQLite).
- **Delete endpoint** (`routers/ingest.py`): baked-name files hard-rejected (never unlink/delete, even same-named upload copy);
  baked rows additionally protected when hash-matched from a differently-named upload. Policy: uploads = shared team folder,
  any writer/admin may delete. Status/import still admin-only; upload+delete writer-open.
- **`/docs/[docId]`** uses `useParams` (React 18/Next 14) — no React 19 `use()`.
- **Test-zip determinism**: `make_gsc_zip`/`make_ai_zip` pin `ZipInfo(date_time=FIXED)` — zipfile embeds wall-clock time by
  default, which made SHA-256 (and thus hash-dedup/skip assertions) flaky across second boundaries. Keep fixed timestamps.
- Tests: **154 passed** (added `tests/test_retrieval.py`, `tests/test_doctrine.py`, +2 delete-guard tests). Session: `CONTEXT-2026-09-15.md`.

## Audit fixes, wave 1b (Fix 6 — decompression limits, DONE)
Another agent attempted fixes 5–8 into the working tree (uncommitted), but Fix 6 was
**broken**: `_read_zip` referenced `_ZipBudget`/`ZipBudgetError`/`MAX_ZIP_*` that were never
defined → every external import died with `NameError` (swallowed per-file) → 9 test failures.
Now implemented + green:
- `backend/app/services/external_ingest.py`: `ZipBudgetError(ValueError)` (per-file isolation
  treats it as a skippable import error), `_ZipBudget` (`check_entry` pre-flights declared
  `ZipInfo.file_size` before read; `spend_entry(len(payload))` accounts actual bytes against
  per-entry / entry-count / total-expansion caps). Constants: `MAX_ZIP_ENTRIES=2000`,
  `MAX_ZIP_EXPANDED_BYTES=512 MB`, `MAX_ZIP_ENTRY_BYTES=100 MB`, `MAX_ZIP_DEPTH=5`.
- +8 tests in `backend/tests/test_external_ingest.py` (budget units + `_read_zip` integration
  w/ monkeypatched caps: oversized entry, too many entries, deep nesting, nested-zip unwrap,
  ValueError subclass). **Full suite: 163 passed** (was 146 pass / 9 fail).
- ⚠️ **Fix 7 in the same wave is still BROKEN — re-verified 2026-09-15, work started** (see Next Move):
  `tasks.py:10` imports `reconcile_doctrine` from `app.services.doc_ingestion`; `tasks.py:49-50`
  defines task `reconcile_doctrine` that **shadows** it → line 54 `reconcile_doctrine(db)` self-calls
  the task → TypeError on every scheduled run (real service is `doc_ingestion.reconcile_doctrine`,
  `doc_ingestion.py:229`). Beat entry (`celery_app.py:35`) names task `app.tasks.reconcile_doctrine`
  but it's registered as `doctrine.reconcile` → beat dispatch fails. Current code re-read this
  session; nothing fixed yet. `ingest_all_docs` (`doc_ingestion.py:113`) supersede-order quirk may
  supersede BOTH rows of a duplicate `doc_number` on timestamp ties — verify with a test.

## Audit fixes, wave 2 — Fixes 5/7/8 COMPLETE (2026-09-18, in code — DEPLOYED as of 2026-09-30)
- **Fix 7 (doctrine freshness)**: `tasks.py` now aliases the service import
  (`reconcile_doctrine_service`) so the celery task body calls the real
  `doc_ingestion.reconcile_doctrine(db)` — the old shadowed self-call TypeError
  is gone. Beat entry renamed to the registered name `doctrine.reconcile`
  (was `app.tasks.reconcile_doctrine`, which never matched).
- **Fix 8 (login throttle)**: `auth.prune_sessions` now scheduled in
  `celery_app.py` beat (`session-prune`, every 6h at :30).
- **Fix 5 (LLM retry + idempotency)**:
  - `advance_job` guard 1 (redelivery no-op) is now precise: "completed" is a
    no-op only if the NEXT stage exists OR the auditor already moved the job
    off `running`. The old guard also swallowed the window where the worker
    died after `run_agent` committed "completed" but before advance landed →
    job stuck in `running` forever; that window is now resumed.
  - NEW `sweep_stale_tasks(db, stale_after=STALE_RUNNING_AFTER)` in
    `orchestrator.py`: reclaims AgentTasks stuck in `running` past 30 min
    (celery hard limit 900s), marks them failed, and routes via `advance_job`.
    Scheduled as `pipeline.sweep_stale` (every 5 min).
  - **Dupe doc_number quirk**: `uq_documents_doc_number` (migration 0006 +
    model) was a WHOLE-TABLE unique constraint — makes the supersede flow
    impossible (superseded rows legitimately keep their doc_number). Now a
    PARTIAL unique index on ACTIVE rows only (`uq_documents_doc_number_active`,
    dialect-branched in 0006, `Index(...sqlite_where/postgresql_where)` in
    `Document.__table_args__`). `ingest_all_docs` + `reconcile_doctrine` now
    supersede-and-flush BEFORE inserting the newer take; reconcile keeps its
    `db_by_number` cache current mid-scan (a doc created earlier in the same
    run must be visible to later files) and its missing-sweep no longer
    clobbers fresh "superseded" status. reconcile stats gained missing
    `chunks`/`embedding_failures` keys (`_rechunk_document` needs them).
- Tests: **173 passed** (was 163). +3 `test_tasks.py` (task glue + beat
  registration), +5 `test_orchestrator.py` (resume-windows + sweeper),
  +2 `test_doc_ingestion.py` (dupe number supersede, reconcile status).
  conftest gained an autouse `no_celery_broker` patch so the suite runs
  WITHOUT Redis (`create_job → run_agent_task.delay` used to hit the real
  broker). Test command: `DATABASE_URL=sqlite:///:memory: PYTHONPATH=/tmp/opencode/ragseo-deps python3 -m pytest` (psycopg2 not needed; 163 baseline reproduced).

## Code cleanup for GitHub sharing per "C++ Coding Standards: 101 Rules" (2026-09-18, DONE except frontend)
User asked: apply the 101-rule book (Sutter & Alexandrescu; summary at `https://micro-os-plus.github.io/develop/sutter-101/`) to the codebase for sharing/upload, and add a private paid-software license. Completed:
- **ruff 0.16.8** at `/tmp/opencode/ruff/bin/ruff`; config `backend/pyproject.toml` `[tool.ruff]` (target py311, line-length 110, select E/W/F/I/B/UP/SIM/C4/RUF, ignore B008/C901, per-file `tests/*` B018/RUF012, double-quote format). pytest config stays in `backend/pytest.ini` (no `[tool.pytest.ini_options]` in pyproject — dual-config conflict).
- `ruff check --fix` (205 fixed), `ruff format` (47 reformatted), then 25 manual fixes done this session: E712 `== True`→truthy (`auth.py:33`, `auth_service.py:93`), B904 `raise ... from e` (`ingest.py:204`, `jobs.py:154/170`), E741 ambiguous `l`→`lv`/`line` (`chunking.py`, `external_ingest.py`), RUF059 unused unpack (`auth.py` `_`; test `brand`→`_`), RUF046 `round(float(v))` (not `int(round())`), RUF001 en-dash→hyphen (`external_data.py` week label), RUF043 raw-string match (`test_agent_auditor.py`), B017 blind `Exception`→`pydantic.ValidationError` (`test_agent_writer.py`), F841 unused `by_name` (removed), E501 line-length on long prompt prose handled via file-level `# ruff: noqa: E501` in `app/services/agents/{auditor,router,writer}.py` (prompt text is deliberately long-form). Lint: **All checks passed**; format: **66 files already formatted**.
- **`frontend/tsconfig.tsbuildinfo` removed from git** (`git rm --cached`); `.gitignore` now excludes it + `frontend/.eslintcache`.
- **`LICENSE`** (root): PROPRIETARY SOFTWARE LICENSE AGREEMENT — paid/commercial, all-rights-reserved; no copy/modify/redistribute/reverse-engineer/sublicense; confidentiality; auto-termination on breach/non-payment; "AS IS"; note placeholders `[DATE]`/contact to fill before publishing. README gained a `## License` section.
- Secrets scan across tracked files: clean; defaults in code are `changeme`/`change-this` placeholders (`.env` gitignored).
- **Tests still green: 173 passed** (after all reformat/refactors).
- Frontend `tsc --noEmit` + `next lint`: NOT run — this env has no Node/npm and `node_modules` is absent. Run locally before pushing.

## TSR refactor wave — soft-delete, RBAC audit, retry, dark mode (2026-09-23)
Objective: implement the TSR (landing page Tailwind, RBAC audit, vector, user soft-delete) with risk gates.
Scope decisions: **vector/HNSW SKIPPED** (keep `vector(768)` + `ix_doc_chunks_embedding_hnsw`); partial unique index on **username** (no email column); Doctrine gating = harden existing (`/docs` stays writer-open, `/ingest` admin-only) + backend 403 audit; **added a real retry endpoint** with in-flight guard; dark mode = app-coherent.
- **GATE-1 PASSED**: global soft-delete filter in `app/database.py` — `do_orm_execute` listener + `with_loader_criteria(User, deleted_at IS NULL, include_aliases=True)`; bypass via `disable_soft_delete_filter()` contextvar; deferred User import (circular-import safe). Works on legacy `db.query()`. `.query().get()` path unused (removed in cleanup wave).
- **`models/user.py`**: `deleted_at` column; username no longer `unique`; `__table_args__` = `uq_users_username_active` (dialect-branched partial unique, pattern from 0006) + `ix_users_deleted_at`. Migration **`0009_user_soft_delete`** (add col → drop `ix_users_username` → partial unique → deleted_at index; symmetric downgrade). Head chain: 0008 → **0009** → **0010_audit_logs**.
- **Audit**: `models/audit.py` (AuditLog), `services/audit.py` (`log_audit`, commits), `routers/audit.py` (`GET /api/audit`, admin), migration `0010_audit_logs`; registered in `models/__init__.py`, `main.py`, conftest `ALL_TABLES`. `dependencies.py` `require_admin`/`require_writer` now take `request` + `db` and write an `access_denied` row on 403; **anonymous 401s are NOT audited** (test asserts).
- **Users router**: `user_id: UUID` (was `str` → pre-existing bug `'str' object has no attribute 'hex'`, same pattern as jobs.py); DELETE = soft-delete (`deleted_at`+`is_active=False`+revoke all sessions, `synchronize_session="fetch"`) + audit `user.delete`; new `POST /api/users/{user_id}/restore` (audited, 404 unless deleted). Soft-deleted usernames re-creatable (partial unique). `schemas/user.py` + `UserResponse.deleted_at`.
- **Retry (Phase 3)**: `retry_job(db, job)` in `services/orchestrator.py` — only `failed`/`cancelled`; **in-flight guard** (any linked AgentTask still `running` → 409, refuses double-dispatch after sweeper-zombie races); prior failed stages → `skipped` (rows preserved); reset `status=running`, `revision_count=0`, `notes=None`; re-dispatch router at `max(sequence)+1`. Route `POST /api/jobs/{id}/retry` in `routers/jobs.py` (writer, 404/409). **GATE-2 PASSED**: `advance_job` failed-task branch now no-ops if a newer stage exists (stale crash-window resume can't re-fail a retried job).
- **Stats `system` block** (`routers/stats.py` + `types/stats.ts`): `active_users` (unexpired Session.user_id distinct — sqlite compares tz-aware ISO strings fine), `queued_jobs` (`running`), `avg_latency_seconds` (**completed-only** tasks), `health` (degraded if failed_stages>0 or latency>300s; warning if chunk coverage<1; else healthy).
- **Frontend (Phase 4)**: `tailwind.config.ts` `darkMode:"class"`; new `src/lib/hooks/useTheme.ts` (localStorage only inside `useEffect` → no hydration mismatch); Header toggle (sun/moon) + dark shell (layout body, Sidebar, Header); `dark:` variants on Card/Badge/Button/Input/Modal; landing `DashboardContent.tsx` rewritten: `gap-6` 4-tile metrics grid (Documents, Chunks indexed w/ CoverageBar, Awaiting review, Avg agent latency), SystemHealth strip (badge + active users + queued jobs + degraded message), **Recent Jobs grid** (`useJobs({ limit: 6 })`, `grid-cols-1 xl:grid-cols-2 gap-6`) with **View Logs → `/jobs/[id]`** and **Retry** on failed/cancelled. `useJobs` gained `limit` param; `jobAction` supports `"retry"`; Retry buttons on `/jobs` list + detail; admin users page: **Deactivate** (soft-delete w/ `window.confirm`) / **Restore** + Deleted badge. `JobSummary`/`User` types extended.
- **Tests**: `tests/test_soft_delete.py` (8), `tests/test_rbac.py` (5 — incl. **403 rows are audited, 401s are not**), retry + GATE-2 + stats-system tests. Full suite on this wave: **204 passed, 2 failed**. Both failures are `tests/test_external_ingest.py` (upload-status file counts) and are **pre-existing, not from this wave** — verified by re-running them with the whole wave stashed (identical 2 failures on clean HEAD). Cause: the locally running container image is **stale** (built before the 2026-09-14 external-baseline purge), so it still carries 56 baked files in `/app/external` while the repo's `backend/external` is empty and the tests assert the post-purge count of 0. Rebuild the image to clear them. `ruff check` clean; `ruff format` applied to 3 new/modified files (`routers/stats.py`, `services/orchestrator.py`, `tests/test_soft_delete.py`).
- **Post-review fixes applied before commit**: (1) `routers/users.py` `delete_user` had lost its explicit `db.commit()` and persisted only as a side effect of `log_audit`'s internal commit — restored an explicit `db.commit()` *after* the `log_audit` call, mirroring `restore_user` in the same file; this keeps the action + audit row atomic while removing the hidden coupling (had it been placed *before* `log_audit`, a crash in between would delete a user with no audit entry). (2) `useTheme.ts` read localStorage in a `useEffect` that ran *after* the write-effect's first pass, clobbering a stored `"dark"` back to `"light"` and flashing dark-mode users; replaced with a lazy `useState` initializer behind a `typeof window === "undefined"` guard.
- **Frontend verified via `docker build ./frontend`** — no Node/npm on this host, so `tsc --noEmit`/`npm run lint` still cannot run directly here (standing caveat below), but `next build` (which fails on TS errors) completed, so the frontend type-checks inside the image.

## HANDOFF — outstanding fixes (verified 2026-10-01)
Read this first when resuming, especially **on a different machine**. Every line
reference below was re-read in the code on 2026-10-01, not copied from memory.

> ⚠️ **`CONTEXT-*.md` is gitignored** (`.gitignore:30` — session notes carry live prod
> passwords), so the `CONTEXT-*` files do **not** exist on a fresh clone. This section
> is the tracked, portable copy of the outstanding-work list. The last session's
> narrative (`CONTEXT-2026-10-01.md`, which also covers the afternoon doctrine-upload
> session) is local-only; everything needed to keep going is here or below.
>
> **Start at "Where things stand right now" at the top of this file, then Next Move.**
> Items 1 and 2 of section 2 below were fixed by the Part B wave — re-read the code before
> acting on the old diagnosis, the line numbers and framing have moved.

### First steps on a new machine
- `git clone` needs GitHub access. The dev box used a manually-installed `gh` 2.102.0
  (`~/.local/opt/gh` symlinked into `~/.local/bin`) — **not** a pacman package, because
  pacman needed a sudo password; upgrading means re-downloading the tarball.
- **`/tmp/opencode` is empty** and was wiped: the `ragseo-deps` PYTHONPATH venv and
  `ruff/bin/ruff` are gone, and backend deps are not installed system-wide. The prod
  `.env` reference copy at `/tmp/opencode/server.env` is **also gone** — get real values
  from the VPS `.env`.
- **No Node/npm on the dev host.** The working gates are Docker builds, not local tooling:
  frontend → `docker build ./frontend` (full lint **and** type gate); backend → rebuild
  the image, then `docker compose exec backend python -m pytest -m "not integration"`.

### 1. Live prod bugs — one deploy closes both (already fixed in tree, just undeployed)
1. **`celery-worker` split-brain** — prod's worker runs the pre-TSR image (old
   `orchestrator.py`, no `retry_job()`, no GATE-2 guard) while the API serves
   `POST /api/jobs/{id}/retry`. **HTTP smoke tests cannot detect it** (they only hit the
   API container). Fixed by `af08d60` (both services now `image: ragseo-backend:local`).
2. **`/docs` serves Swagger, not Doctrine** — Caddy `handle` is first-match-wins, so
   `handle /docs` + `handle /docs/*` silently replaced the frontend's Doctrine Reference
   section. Fixed by `0fa1b6b` (Swagger → `/api/meta/docs`, Caddy handlers deleted).
   Smoke after deploy: `/docs` body must **not** contain `swagger-ui`; a 200 is **not**
   sufficient, a regression still serves 200.

### 2. Real code defects still in `main`
**First three items — all FIXED 2026-10-01, validated, still uncommitted.** See
"Doctrine upload — SHIPPED" below for the implementation. Re-read the code before acting
on the old diagnosis; line numbers and the glob-vs-union framing have moved.
- ✅ **`reconcile_doctrine` marked every upload `missing`** — the blocker for all
  doctrine-upload work. It globbed only `settings.doctrine_path`, while the sweep marked
  every `active` doc whose filename was absent from that scan, on an **hourly** beat
  (`celery_app.py:39-42`, `crontab(minute=0)`). Fixed with a `doctrine_folders()` +
  `scan_doctrine_files()` **union** (baked first, uploads second, deduped by filename),
  used by **both** `ingest_all_docs` and `reconcile_doctrine`.
- ✅ **Prod `celery-worker` had no `volumes:` block** — it ran the hourly reconcile with no
  view of the upload dir the API wrote to. Fixed: `doctrine_upload_path` in `config.py` plus
  a `./doctrine_uploads:/app/uploads/doctrine` mount in **all four** places (dev backend +
  dev worker, prod backend + prod worker), alongside the existing `external_uploads` mount.
- ✅ **`extract_doc_number` mangled non-conforming names** — the fallback
  `filename.split("_")[0].split(".")[0]` produced garbage that is **permanent** under
  `uq_documents_doc_number_active`, so a later legitimate `Doc 100 …` could never take that
  number. The upload path now gates on `DOC_PATTERN`, `.md`, `len(filename) <= 255`
  (`Document.filename` is `String(255)`), a 10 MB cap, and 409 on a name already in the
  baked folder. `extract_doc_number` itself is unchanged — it still falls back, which is why
  the 9 legacy `misc` library docs keep their odd identities.
- 🟡 **`log_audit` commits the surrounding transaction** (`services/audit.py:6-15`) — **still open**;
  harmless on read-only routes but not side-effect free, and it already caused one real
  bug: `delete_user` lost its explicit `db.commit()` and persisted only as a side effect
  of `log_audit`. It was restored **after** the `log_audit` call on purpose — placing it
  before would let a crash in between delete a user with no audit row.

### 3. Unverified work — ✅ RESOLVED 2026-10-01
`tests/test_jobs_export.py` **has now been run** and passes. Full suite: **261 passed / 0 failed**.

⚠️ **The "rebuild the image first" note was wrong, and the recorded cause of the 2
`test_external_ingest` failures was wrong too.** Both corrections matter:
- `backend/.dockerignore` ends with `tests/` (and omits `pytest.ini`), so an image rebuild
  **can never** carry the suite. `docker-compose.yml` now mounts `./backend/tests:/app/tests:ro`
  and `./backend/pytest.ini:/app/pytest.ini:ro` into the dev backend, so the suite runs with
  **no rebuild at all**: `docker compose exec backend python -m pytest -q`.
- The 2 failures were **not** a stale image. `/app/external` is a *bind mount* of the
  gitignored `09042026/` weekly-export folder (`docker-compose.yml`), which legitimately holds
  56 files; the tests asserted post-purge counts against a host directory they never controlled.
  Fixed at the source with an autouse `isolated_scan_roots` fixture in
  `tests/test_external_ingest.py` that points **both** `external_data_path` and
  `external_upload_path` at empty tmp dirs. A test that reads whatever the host machine
  happens to hold is not a test.

**Lint gate without a local ruff binary:** `docker run --rm -v "$PWD/backend:/w" -w /w
ghcr.io/astral-sh/ruff:0.16.8 check app/ tests/` (and `format --check`) — no install needed,
version pinned to match `backend/pyproject.toml`. Both are clean.

### 4. Debt, not defects
- **10 pages duplicate the shell** (`AuthGuard` + `Sidebar` + `Header`) —
  `app/{page,jobs/page,jobs/[jobId]/page,exports,agents,ingest,docs/page,docs/[docId],admin/users,learning}/page.tsx`.
- **`lib/api.ts` has three request shapes** — `apiFetch`, `apiUpload`, `apiDownload`.
- **Status-variant maps** duplicated across components.
- Optional: dedicated Doc 307 SERP agent → add to `AGENT_FUNCTIONS`, `tasks.py:16-20`
  (currently router/writer/auditor only).

## Next Move

0. ~~**Rotate the dev `admin` password**~~ ✅ done 2026-10-01 — new 24-char random credential,
   bcrypt cost 12, all existing admin sessions revoked, then verified over real HTTP: the old
   credential returns 401, the new one returns 200 on login *and* on an admin-only route, and
   that verification session was revoked too so no live cookie is left behind.
   The value is deliberately **not** written to any tracked file or CONTEXT note — the hash
   lives only in the dev DB. The pre-E2E password was never recoverable; don't hunt for it.
   The dev `smoke_writer` account is **not** from this session: `audit_logs` dates its only
   entry to 2026-09-27 (a denied `GET /api/users` — a writer probing an admin route), and its
   soft-deleted twin is stamped the same day. It predates Part B and is someone else's test
   account, so **leave it alone**; an earlier note here called its provenance unconfirmed,
   which the audit trail now settles.
 1. ~~**⛔ COMMIT + DEPLOY TO THE VPS.**~~ ✅ **DONE 2026-10-01 night** — everything below
    shipped as part of the single fast-forward to `73d2e99`. The commands are kept because
    the deploy SOP still applies to future waves. Historical note follows:
   - the **`celery-worker` split-brain** — it runs the pre-TSR image (old
     `orchestrator.py` — no `retry_job()`, no GATE-2 guard) while the API serves
     `POST /api/jobs/{id}/retry`. HTTP smoke tests cannot detect this because
     they only exercise the API container. Fixed by `af08d60` (shared
     `ragseo-backend:local` tag).
   - **`/docs` serves Swagger, not Doctrine** — Caddy shadows the frontend's
     Doctrine Reference section. Fixed by `0fa1b6b`. Also the route the
     doctrine-upload card lives on, so it must land before that card is visible.
   - The **Part B doctrine-upload wave is uncommitted** (15 modified + 3 new
     files). Commit it in the same push so prod picks it up in one deploy.
   ```bash
   cd /opt/ragseo-platform
   git pull origin main
   docker compose -f docker-compose.prod.yml build backend celery-worker frontend
   docker compose -f docker-compose.prod.yml up -d
   # convergence — both IDs must now be identical (shared ragseo-backend:local tag)
   docker inspect -f '{{.Image}}' ragseo-platform-backend-1 ragseo-platform-celery-worker-1
   docker compose -f docker-compose.prod.yml exec db psql -U ragseo -d ragseo \
     -c "SELECT version_num FROM alembic_version;"      # expect 0010_audit_logs
   ```
   Then smoke-test: log in → must land on `/` (Dashboard) and Back must not
   return to `/login`; `/docs` must render Doctrine (body must **not** contain
   `swagger-ui`) and `/api/meta/docs` must be the Swagger UI.
2. ~~**Commit the `0fa1b6b` wave**~~ ✅ pushed. The **Part B wave is not** — see Next Move 1.
3. ~~**Run the backend suite**~~ ✅ done 2026-10-01 — **261 passed**, `test_jobs_export.py`
   included, ruff clean. See section 3.
4. ~~**Doctrine upload (Part B)**~~ ✅ **built and validated end-to-end 2026-10-01**, not yet
   committed or deployed. See "Doctrine upload — SHIPPED" below. Deploys with the rest of
   this wave; it needs the Next Move 1 deploy to land first (the UI lives on `/docs`).
 5. **Open debt, no urgency** — ~~`log_audit` still commits its caller's transaction~~
    ✅ **fixed by `e13dcd5`**; ~~no backup coverage for uploaded **bytes**~~ ✅ **fixed by
    `6b5ab2c`**. Still open: the shell/`api.ts` duplication in section 4, the delete/undo UI,
    the stale `COPY doctrine/` in `backend/Dockerfile`, and `update_user` writing no audit
    row. See "Open items carried forward from 2026-10-01 night".

### Deploy note for this wave
`./doctrine_uploads/` must exist on the VPS before the first `up -d` (Docker creates the bind
mount automatically as root, which is fine, but the dir is gitignored so a fresh clone has no
tracked copy — `mkdir -p doctrine_uploads` if the mount comes up empty). Baked `doctrine/` is
still the image layer with no volume, so it is ephemeral by design — uploads are the durable copy.

## Deployed state — ⛔ SUPERSEDED 2026-10-01 night: prod is on `73d2e99`, everything landed

> **This whole section describes the state as of 2026-09-30 and is now historical.** Prod
> advanced `9df8ea5` → `73d2e99` on 2026-10-01. The split-brain, the `/docs` shadowing, and
> the uncommitted Part B wave are **all fixed and live**. Current truth is the
> "Content-integrity wave" section above. Kept for provenance only — don't act on the
> `9df8ea5` references below.

## Deployed state — prod was on `9df8ea5`; 3 commits + the Part B wave were deployed-nowhere
- 📄 **The "HANDOFF — outstanding fixes" section above is the canonical work list**
  (verified 2026-10-01, portable across machines — `CONTEXT-*.md` is gitignored).
- **VPS (`157.230.2.51`) still runs `9df8ea5`.** Nothing has been redeployed since
  the earlier 2026-09-30 session (smoke tests were 200 at that point).
  Sessions: `CONTEXT-2026-09-30.md`, `CONTEXT-2026-10-01.md`.
- **Local == `origin/main` == `0fa1b6b` — in sync, pushed.** So these are in the
  tree and on GitHub but **not** on prod:
  - `af08d60` shared image tag (`docker-compose.prod.yml`)
  - `dff3578` post-login landing at `/` (frontend only)
  - `0fa1b6b` Markdown export + the `/docs` unblock (Caddyfile + FastAPI doc URLs)
- Both prod bugs named in **Next Move 1** are therefore **still live**.
- ⚠️ Dev `admin` is on a throwaway credential and the original hash is unrecoverable —
  **Next Move 0**, above.
- ~~All previously-undelivered work shipped.~~ Superseded by the above.
- **`2738159`** best-practice cleanup — *deployed* (was "NOT deployed" in the
  2026-09-19 notes below; that status is superseded).
- **`653f9aa`** deploy hardening — fail-fast secrets in `config.py`, compose
  healthchecks, log limits (`json-file` caps), pinned image tags, Caddy security
  headers, `scripts/backup_db.sh`. Deployed.
- **`809c7a8`** user soft-delete + RBAC audit trail + job retry + system stats. Deployed.
- **`9df8ea5`** dark mode + dashboard landing rewrite + job retry/user restore UI. Deployed.

### New backend surface from `809c7a8`
Implementation detail for this wave is documented in full under
**"TSR refactor wave — soft-delete, RBAC audit, retry, dark mode (2026-09-23)"**
above. Only the deploy-relevant facts repeated here:
- Alembic chain gains **`0009_user_soft_delete`** (adds `users.deleted_at`, drops
  `ix_users_username`, adds dialect-branched partial unique
  `uq_users_username_active` + `ix_users_deleted_at`) and **`0010_audit_logs`**.
- `retry_job()` in `services/orchestrator.py` → `POST /api/jobs/{job_id}/retry`.
- `GET /api/stats` gains the `system` block (`active_users`, `queued_jobs`,
  `avg_latency_seconds`, `health`).
- Migrations apply automatically on container start — see the note in
  "Deploy mechanics" below.

### Deploy mechanics worth remembering
- **Migrations auto-apply on container start** — `backend/docker-entrypoint.sh`
  runs `python scripts/migrate.py` before `exec "$@"`. So `0009`/`0010` applied
  during `up -d`; there is **no** manual alembic step. `RUN_SEED` / `RUN_EXTERNAL`
  gates follow it, off by default.
- **Alembic chain now**: 0001_baseline → 0002_jobs → 0003_local_embeddings →
  0004_external_data → 0005_job_stage_idempotency → 0006_doc_number_unique →
  0007_login_throttle → 0008_learning_loop → **0009_user_soft_delete** →
  **0010_audit_logs**.
- **✅ FIXED 2026-09-30 — `backend` and `celery-worker` share one image tag.**
  They previously both declared `build: ./backend` with no `image:` key, so
  Compose built two independent tags (`ragseo-platform-backend:latest` vs
  `ragseo-platform-celery-worker:latest`); `build backend` alone left the worker
  on the old `orchestrator.py` — where `retry_job()` and the GATE-2
  `advance_job` guard live — i.e. a split-brain API/worker that HTTP smoke tests
  cannot detect (they only exercise the API container).
  **Now:** both services carry `image: ragseo-backend:local`, so they cannot
  diverge. Keep listing both in the build command anyway — it's harmless and
  correct. Verify with
  `docker inspect -f '{{.Image}}' ragseo-platform-backend-1 ragseo-platform-celery-worker-1`
  (IDs must match).
- **Frontend is a baked prod build** (no bind mount) → any UI change requires
  `docker compose -f docker-compose.prod.yml build frontend`. That's what made
  `9df8ea5` (`frontend/Dockerfile` +6, compose +12) a full-image deploy.

## Post-login landing page + doctrine upload design (2026-09-30, later session)
### `dff3578` — `/` is now the post-login landing page (frontend only, PUSHED, not deployed)
`/` already rendered the Dashboard since `9df8ea5`; only the redirect target was wrong.
- `app/login/page.tsx:32`: `router.push("/docs")` → `router.replace("/")`.
- `components/layout/AuthGuard.tsx:14,18`: both redirects `push` → `replace`. With `push`,
  `/login` stayed in the back-stack so Back after signing in bounced to a login-gated URL.
- `app/login/page.tsx`: added an effect bouncing an already-authenticated visitor off `/login`.
- **Naming trap:** the new effect needs auth-loading, but the page already binds `loading`
  to the *submit button's* pending state (`:14`). Must alias — `const { user, loading: authLoading, refresh }`.
  A same-name destructure is a hard `Failed to compile`, not a lint warning.
- Verified in the built bundle, not by HTTP (the redirect is client-side, so a 200 proves
  nothing): the login chunk has 2 `replace` call sites, 0 `push`, 0 `"/docs"`; every
  AuthGuard copy across all 7 page chunks uses `replace` for both branches.
- No backend change, no migration, no `docs` route change. Writers/admins both reach `/`
  (`page.tsx:11` has no `requireAdmin`).

### ⚠️ `docker compose up -d <svc>` does NOT rebuild — even with a `build:` key
Hit live this session: `docker compose up -d frontend` reported "Container … Running" and
changed nothing, because the image already existed. Same class of bug as the `celery-worker`
trap, and it applies to **every** service including the frontend. Always:
```bash
docker compose build frontend && docker compose up -d --force-recreate frontend
```
Check with `docker inspect -f '{{.Image}}' <container>` against `docker images <tag> --format '{{.ID}}'`.

### ✅ The standing "lint unverified" caveat is now RESOLVED
`next build` (step 8 of the frontend Dockerfile) prints `Linting and checking validity of types`
and **fails on lint errors too**, not just TS. So `docker build ./frontend` is a full
lint+type gate. This closes a caveat carried in four separate sections of this file.
It also *caught* the `loading` collision above. Node is still absent on the host, so
`npx tsc --noEmit` / `npm run lint` still need a Node machine for interactive iteration —
but nothing needs to be pushed unverified.

### ⛔ SUPERSEDED — Backend tests ARE runnable on this host (see section 3)
The claims below held on 2026-09-30 and were wrong by 2026-10-01. `dev compose now mounts `./backend/tests` and `./backend/pytest.ini`, so `docker compose exec backend python -m pytest -q` works with **no image rebuild** — the image can never carry them, because `.dockerignore` excludes `tests/`. The "2 stale-image failures" were never a stale image: `/app/external` is a bind mount of the gitignored `09042026/`, and an autouse fixture now points both scan roots at empty tmp dirs. Kept for provenance.

`/tmp/opencode` was wiped: `ragseo-deps` (the `PYTHONPATH` venv) and `ruff/bin/ruff` are gone,
and no backend packages are installed system-wide (`import fastapi` fails). The recorded
command no longer works. `pytest==8.3.3` *is* in the image (`requirements.txt:17`), but dev
bind-mounts only `./backend/app` (`docker-compose.yml:96`) — **not `tests/`** — so tests need
an image rebuild before `docker compose exec backend python -m pytest -m "not integration"`.
The 2 known `test_external_ingest` failures (stale local image carrying the pre-purge 56
baked files) are still unverified. **Consequence:** `tests/test_jobs_export.py` (364 lines,
`0fa1b6b`) is committed but **its run is unverified** — rebuild the image, then run the
suite and clear both items at once.

## Markdown export + `/docs` unblock — `0fa1b6b` (2026-09-30 night, PUSHED, not deployed)
### `GET /api/jobs/{id}/export.md` — the approved draft as a Markdown file
`services/markdown_export.py` (new, 104 lines) + route at `routers/jobs.py:181`.
- Renders the approved writer draft with YAML front matter (`title`, `meta_title`,
  `meta_description`, `brand`, `content_type`, `archetype`) and the body **verbatim**.
  The body already lives in the writer task's `output_data["output"]["content_markdown"]`,
  so this is read + format — **no model call, nothing regenerated**.
- **Values quoted with `json.dumps`**, which is a valid YAML double-quoted scalar →
  colons, quotes, `#`, newlines and leading dashes need no hand-rolled escaping.
  Optional fields are omitted when empty rather than emitted blank.
- 409 unless `job.status == "approved"`; 404 if no job or no completed draft.
- **Audited as `job.export`**, written *last* so rejected exports leave no row.
  `log_audit` commits the surrounding transaction — harmless here, but not side-effect free.
- **Draft selection** (`select_writer_output`): newest writer stage that *has* content, not
  the newest writer stage outright — revision loops create several and `retry_job` keeps
  earlier ones as `skipped`, so `max(sequence)` can land on an empty output. The scan also
  drops failed tasks (`run_agent` only writes `output_data` on success). Explicit
  `join(JobStage)` because the models declare no ORM `relationship()`.
- Filename: `_slug(title)` → `_slug(job.title)` → `job.id`, stem ≤ 80 chars, as a
  **chain not a nest** so an all-punctuation title can't swallow the job id.
- Frontend: `apiDownload()` in `lib/api.ts` (blob + object URL, `Content-Disposition`
  name with a JS fallback) + **Export .md** on `jobs/[jobId]/page.tsx`, approved jobs only.
- `expose_headers=["Content-Disposition"]` on CORS is **required**, not cosmetic: dev is
  `:3000` → `:8000` and the browser hides the header cross-origin without it.

### 🔴 The `/docs` fix — Caddy was shadowing the whole Doctrine Reference section
**Caddy `handle` blocks are mutually exclusive and first-match-wins.** The Caddyfile had
`handle /docs` + `handle /docs/*` → backend for Swagger, which **silently replaced the
frontend's `/docs`** (`Sidebar -> /docs`) in prod. Not cosmetic: the doctrine-upload UI is
planned for `/docs`, so this had to be cleared first.
- `main.py`: `docs_url="/api/meta/docs"`, `redoc_url="/api/meta/redoc"` — no Caddy change
  needed, the existing `/api/*` block already forwards it.
- Caddyfile: the two `/docs` handlers **deleted**, with a comment recording why.
- **`/openapi.json` stays at the root on purpose** — both UIs reference it by absolute
  path and the deploy smoke check curls it; moving it breaks all three.
- **General rule this exposes: only `/api/*` belongs to the backend.** Any `handle` pointing
  a frontend-owned path at FastAPI replaces that page, with no error the user can diagnose.
- **A malformed Caddyfile takes the whole site down**, and `up -d` only restarts Caddy when
  the config actually changed. Validate first:
  `docker compose -f docker-compose.prod.yml exec caddy caddy validate --config /etc/caddy/Caddyfile`
- The 200 in the deploy smoke check is **not** enough for this route — a regression still
  serves a 200 (Swagger). `prompts/03-push-redeploy.md` now greps the `/docs` body for
  `swagger-ui` and fails loudly.

## Doctrine upload — SHIPPED 2026-10-01 (in tree, validated, NOT committed/deployed)
A logged-in user can upload doctrine `.md` through `/docs`. Mirrors the proven
`POST /api/ingest/external/upload` pattern. **Verified end-to-end against the running dev
stack** (real HTTP upload → DB row → agent-facing retrieval → 4× `reconcile_doctrine`), suite
**261 passed**, ruff clean, `docker build ./frontend` green.
- **Endpoint** `POST /api/ingest/doctrine/upload`, **`require_writer`** (so the card goes on
  `/docs`; `/ingest` is admin-gated). Per-file results; audits `doctrine.upload`.
  Response names **which active doc each upload superseded** — superseding a governing doc is
  the most consequential thing this does and is not reversible from the website.
- **🔴 The blocker is fixed and has a dedicated regression test.**
  `doctrine_folders()` + `scan_doctrine_files()` in `services/doc_ingestion.py` scan the baked
  library **and** `doctrine_upload_path` as a union, used by `ingest_all_docs`, `ingest_files`
  **and** `reconcile_doctrine`. `tests/test_doctrine_upload.py::test_reconcile_does_not_mark_uploads_missing`
  runs the sweep 4× and asserts the upload stays `active` — it is the load-bearing test of this
  wave. Baked wins a filename collision; the sweep still marks genuinely-absent files missing.
- **Config + mounts**: `doctrine_upload_path = "/app/uploads/doctrine"` beside the existing
  upload paths, mounted `./doctrine_uploads:/app/uploads/doctrine` in **four** places — dev
  backend + dev worker, prod backend + **prod celery-worker, which had no `volumes:` block at
  all**. The worker mount is what stops the hourly reconcile from mass-marking uploads
  `missing`. `doctrine_uploads/` is gitignored like `external_uploads/`.
  ⚠️ **The prod worker was also missing the `./external_uploads` mount**, so its
  `import_external_folder` had nothing to read — fixed in the same edit.
- **Validation rejects what the parser silently mangles**, all **before** anything is written
  to disk, and rejects the **whole batch** so a typo cannot half-apply: `DOC_PATTERN`, `.md`,
  `len(name) <= 255`, 10 MB/file (413), and **409 on a baked-library filename** (an accepted
  upload shadowing a library file would be reported as ingested and then silently ignored by
  every later scan, since `scan_doctrine_files` resolves collisions toward baked).
- **`_ingest_one()`** now owns the per-file body for all three callers, keeping the
  supersede-before-`flush()` discipline that `uq_documents_doc_number_active` demands.
  `_rebuild_references(db, active_only)` replaces the two divergent copies.
  ⚠️ **Per-file `db.begin_nested()` savepoints, not `db.rollback()`** — a session-wide rollback
  would discard every document already ingested earlier in the same scan.
  `test_ingest_files_isolates_a_bad_file` pins this: a non-UTF-8 file between two good ones
  must not cost the later file.
- **Two behaviour improvements found while building it** (both are fixes, not features):
  a doc whose file **returns** to disk is restored `missing`/`superseded` → `active`
  (previously a restored file stayed invisible to retrieval forever), and a *changed* file
  whose row was superseded is reactivated rather than left shadowed.
- `safe_filename()` promoted to **`services/uploads.py`** (was `_safe_filename` private to
  `routers/ingest.py`); both routers import it. Path traversal in a multipart filename is
  stripped to the basename.
- `ingest_files()` is **scoped**: it can never mark anything `missing` and never re-embeds the
  library. It does rebuild the reference graph so new cross-refs show up immediately.
  `test_upload_does_not_sweep_unrelated_docs` pins that.
- **Two validation holes closed after the first green run** (both found by re-reading the diff
  against the real library rather than by a test failing):
  1. `DOC_PATTERN` is now **anchored** (`^Doc`). Unanchored, `old Doc 100_Title.md` was accepted
     and became a second live **Doc 100** — the frontend's own `DOC_NAME` check is anchored, so
     an API-only caller could slip past the UI's rule. All 122 library files still match, so
     nothing was lost. `test_upload_rejects_a_doc_number_that_is_not_at_the_start` pins it.
  2. The scan matches the extension **case-insensitively** (`p.suffix.lower() == ".md"` instead of
     `glob("*.md")`, which is case-sensitive on Linux). The validator accepts `.MD` — a
     Windows-authored name — so such a file was ingested, reported live, then swept to `missing`
     within the hour. `test_uppercase_extension_survives_the_hourly_sweep` pins it.
- ⚠️ **`docker compose restart backend` after editing app code.** The dev API has no `--reload`,
  so a bind-mounted edit is invisible until restart — a request can be served by pre-edit code
  and *look* like a validation failure. This cost a confused E2E cycle; check the container's
  copy of the file before believing a result.
- **Frontend**: `components/docs/DoctrineUploadCard.tsx` on `/docs`, writer-visible (hidden for
  a read-only role rather than offering a 403 button), **client-side pre-check** mirroring the
  server caps so a typo is caught instantly. On success it revalidates **every** cached
  `/api/docs*` key — an upload changes the total, the series breakdown and the page at once.
- ⚠️ **9 of the 122 library files do not match `DOC_PATTERN`** (e.g. `Document Registry.md`,
  `SYSTEM_SCHEMAS.md`) and are ingested with `series="misc"` via the fallback. Uploaded files
  are held to the strict rule the library itself doesn't follow; those 9 are curated ops
  content, editable only via `sync_doctrine.sh`. Left as-is deliberately.
- Uploaded doctrine survives `git pull` but not a from-scratch rebuild; `backup_db.sh` covers
  DB rows only, not the `.md` bytes. **No delete/revert UI** — removing a file leaves the doc
  `missing`, and superseding is one-way.
- **E2E was cleaned up afterwards**: every temporary writer, session, audit row, uploaded file
  and throwaway doc number was removed. Dev DB is back to **122 active docs, 122 files, 0
  uploads, 0 missing**, users `admin` + `smoke_writer`. ⚠️ **`admin` is on the throwaway
  the throwaway E2E credential, then rotated the same day (Next Move 0); `smoke_writer`
  predates this session and was left alone.
- Two E2E traps worth keeping: a doc that only *looks* removed from a scan is still `active` if
  its row survived, and `reconcile_doctrine` creating rows is the fastest way to prove a filename
  is genuinely accepted — the 3× sweep is what proves it is genuinely *kept*.


## Open items carried forward from 2026-09-19
- ~~**Lint is still unverified**~~ — **RESOLVED 2026-09-30**: `next build` inside
  `docker build ./frontend` fails on lint errors as well as TS errors, so the image build
  is a full lint+type gate (it caught a real bug on `dff3578`). Node is still absent on
  the dev host, so `npx tsc --noEmit`/`npm run lint` still need a Node machine for fast
  iteration, but nothing needs pushing unverified. Flagged refactors (all still open):
  shared dashboard layout (8 × duplicated AuthGuard+Sidebar+Header shell), status-variant
  maps, api.ts EXTRA DRY — the last one now has a third shape to fold in, since
  `apiDownload` (`0fa1b6b`) sits alongside `apiFetch`/`apiUpload` in `lib/api.ts`.
- **Rename ripple**: tests patch `tasks.session_scope` (was `tasks.SessionLocal`);
  `tests/test_external_data.py` imports `latest_export_ids`. Don't regress either.

## Dev-box auth notes (2026-09-30)
- **`gh` 2.102.0 installed manually** to `~/.local/opt/gh`, symlinked into
  `~/.local/bin` (already on PATH) — pacman needed a sudo password, so this is a
  tarball install, **not** a pacman package. Upgrading means re-downloading the
  release tarball, not `pacman -S gh`.
- Git credential helper now delegates to gh:
  `credential.https://github.com.helper='!gh auth git-credential'`. Token is
  **plaintext** in `~/.config/gh/hosts.yml` (gh's own warning) — fine for a dev
  box, avoid on shared/backed-up machines.
- **Unrelated to the VPS**: prod still pulls via its own read-only deploy key at
  `/root/.ssh/id_ed25519_ragseo`. Dev-box gh auth does not affect prod pulls.
- Deploy SOP is git-driven (private `github.com/rlpalomo25/ragseo-platform`, VPS
  read-only deploy key); never push dev `.env`. Prod values: `/tmp/opencode/server.env`.
- ⚠️ **The dev `admin` hash was overwritten on 2026-10-01** with a throwaway credential during
  doctrine-upload E2E, then **rotated to a fresh random value the same day** (Next Move 0). The
  pre-E2E password was never recoverable; the current one is not recorded in any tracked file.
- `/tmp/opencode` is **still empty** (re-verified 2026-10-01 end of day): no `ragseo-deps` venv,
  no `ruff` binary, no `server.env` copy. Get prod values from the VPS `.env`. `gh`, `node` and
  `npm` states are unchanged from the notes above.

## Historical — Open items captured 2026-09-19 (deploy status since resolved)
- ~~**Best-practice cleanup committed `2738159`, working tree clean, NOT deployed.
  VPS still runs `2a8edf3`**~~ — **superseded**: deployed 2026-09-23, confirmed live
  again 2026-09-30. Retained for provenance. The cleanup itself consisted of:
  `session_scope()` ctx manager (`app/database.py`, used by `tasks.py`),
  `latest_export_ids` made public & shared by `external_data`/`learning_loop`
  (killed the duplicate copy), `voyage_api_url` setting (SPOD), `print()`→logger,
  silent catches fixed (learning_loop, EditUserModal, logout), dead code removed
  (`get_doctrine_context`, `Toast.tsx`, `Modal.contentRef`), auth cookie
  `max_age` from `settings.session_expiry_hours`, alembic E501 per-file-ignored.
  Tests: **183 passed**; `ruff check` clean; `ruff format` 201 files.
- The Node-less-frontend caveat, the `session_scope` rename ripple, and the
  git-driven deploy SOP from that session are all still current and are recorded
  once, above, under "Open items carried forward" and "Dev-box auth notes".

## Content-integrity wave — 4 commits, DEPLOYED 2026-10-01 night (`73d2e99`)

Prod is now on `73d2e99` and healthy. All four landed in **one push**, one `build`+`up -d`.
Verified live: 7 containers healthy, both `ragseo-backend:local` IDs identical
(`sha256:b2c045ca…`), `documents` = **`active | 122`**, `/app/doctrine` bind is `ro` and
a `touch` inside the container is refused with no leak to the host.

- `6b5ab2c` **back up content, not just the DB.** `scripts/backup_db.sh` previously dumped
  only the database, so a lost VPS still lost all 122 doctrine files. Now archives
  `doctrine/`, `doctrine_uploads/`, `external_uploads/` alongside the dump; 14-day retention;
  verifies dump non-empty and tar readable; deletes partial artifacts on failure;
  `OFFBOX_CMD` left unset by user decision. Verified locally 122/122 byte-identical on restore.
- `93cbb47` **cap upload batch size and file count.** `RequestBodyLimitMiddleware` rejects on
  `Content-Length` before the body is read; route-level file counts are authoritative; running
  aggregate-byte enforcement in `stage_uploads`. Doctrine 20 files / 50 MB / 10 MB each;
  external 10 / 500 MB / 200 MB each. `DoctrineUploadCard.tsx` mirrors the doctrine limits.
  **The numbers are guesses** — no real upload has been measured yet.
- `e13dcd5` **`log_audit` no longer commits the caller's transaction.** It flushed but did not
  commit, so audit rows could be lost to a later rollback. Now commits explicitly; `_deny` and
  both read-only routes (`/api/users`, `/api/jobs/{id}/export`) on `commit=True`. Tests count
  real commits instead of relying on shared-session visibility — that is exactly what let the
  old behaviour look correct.
- `73d2e99` **reversible delete for uploaded doctrine.** `DELETE /api/ingest/doctrine/delete`
  and `POST /api/ingest/doctrine/restore` in `routers/ingest.py`. Delete: status `deleted`,
  clears `file_hash`, removes chunks, unlinks the upload. Restore: rewrites from
  `documents.content`, back to `active`, re-ingests. **Library files are refused.** 11 tests;
  mutations on the library guard, hash clear, chunk removal and restore path all fail correctly.
  `test_doctrine_upload.py` is now 44 tests.

Final local gate: **302 passed**, ruff check+format clean, shellcheck clean, `tsc` clean, both
compose configs valid.

### ⚠️ TWO THINGS I GOT WRONG ON 2026-10-01 — read before trusting any health check
1. **`docker compose exec <svc> ls /app/doctrine/*.md | wc -l` is a broken health check.**
   The **host** shell expands the glob, and the host has no `/app/doctrine`, so the literal
   string `*.md` is passed into the container; `ls` does not glob (only a shell does), reports
   it missing, and the count comes back `0`. I read that as "the library is gone" and **told the
   user to stop the celery worker**, leaving prod with no worker for several minutes. The
   library was intact the whole time. Correct form: `sh -c 'ls /app/doctrine/*.md | wc -l'`
   (verified against dev: unquoted → 0, quoted → 122). **Rule: quote globs in `exec` commands,
   and confirm an alarming result with `ls -la <dir> | head` before acting on it.**
2. **`log_audit` prod verification via `curl /api/users` proves nothing.** An unauthenticated
   request returns 401 and never reaches `_deny`; the resulting zero `access_denied` rows were
   correct behaviour, not a regression. It needs a real browser session as an **authenticated
   writer** hitting an admin route (expect 403), then check the row. Still unverified.

### ✅ RESOLVED 2026-10-05: the reconcile "no-op" was a counter that never moved
Two runs returned `created: 0, updated: 0, skipped: 0, superseded: 0, chunks: 0,
embedding_failures: 0, errors: [], missing: 0` in ~0.6 s, which looked like a
sweep that did no work. **It was a full compare-and-unchanged pass over all 122
documents.** Two independent proofs, no prod probe needed:
- `reconcile_doctrine` only ever tallied `updated` and `created`
  (`doc_ingestion.py`), so the `skipped` key it advertises was hard-wired to 0 —
  unlike `ingest_all_docs` and `ingest_files`, which do count it. Fixed in `a803e78`.
- `missing` was the trustworthy signal all along: a sweep that had covered
  nothing would have marked **all 122** active docs `missing`, not 0.
- Measured on dev against the real library after the fix:
  `{'skipped': 122, 'missing': 0, ...}` in **0.495 s**. Pinned by
  `test_reconcile_counts_unchanged_files_as_skipped`, and the test was mutation-checked.

The "122 flat files and no `uploads/` subdirectory" reading was a red herring:
the upload dir is `/app/uploads/doctrine`, a separate mount, never
`doctrine/uploads/`. The file-move probe is still a valid belt-and-braces check
if anyone wants it. **Lesson: a stats key that is structurally always zero is
worse than no key — it manufactures a false alarm.**

## Week of 2026-10-05 — 6 commits, local only, **NOT pushed and NOT deployed**
`a803e78` reconcile `skipped` counter · `0b2a90d` `OFFBOX_CMD` `$1` semantics ·
`bd7f8f6` backup scheduling in the deploy SOP · `0877a37` doctrine delete/undo UI ·
`3938870` user audit rows + content-path corrections · `4992dfb`/`fb8381e` earlier doc commits.
Final gate: **313 passed**, ruff + shellcheck clean, both compose configs valid, `docker build ./frontend` green.

- **Doctrine delete/undo UI.** `GET /api/ingest/doctrine/uploads` (writer) is new and
  was **missing entirely** — the delete/restore pair had no list to act on, and
  `/api/docs` cannot help because it returns only `active` rows and cannot say which
  came from an upload. Deleted rows are listed on purpose: that is where undo lives.
  Rows that are neither on disk nor `deleted` are omitted (`missing` has no file to
  unlink; restore only accepts `deleted`, so listing it would offer no action). A
  superseded upload still has its file, so it is listed via the on-disk test and is
  still deletable. `DoctrineManageCard` on `/docs`, two-step inline confirm on delete,
  no confirm on undo. E2E-verified over HTTP as a temporary writer; every artifact
  removed. ⚠️ The React component is **build- and type-checked only** — no browser on
  this host, so the rendered UI is unverified.
- **A wrong answer the API was giving:** a successful restore reported its per-file
  status as `"deleted"`, because `DoctrineDeleteItem`'s vocabulary was copied from the
  delete response. Any UI rendering that field would have announced the document as
  still deleted immediately after restoring it. The vocabulary now has `"restored"`.
- **Audit gap wider than recorded.** `user.delete`/`user.restore` were audited but
  `POST /api/users` and `PUT /api/users/{id}` were not — an admin creating an account
  or **escalating a writer to admin** left no trace. The update row records the value
  *before* the change (`role writer -> admin`); a no-op PUT is audited as `no change`;
  a rejected role writes nothing (the 400 precedes the audit call).
- ⚠️ **There are three byte-identical copies of the doctrine library** (`diff -rq` clean):
  `../` (the repo's parent dir — **what dev mounts**), `./doctrine` (**what prod mounts**,
  and it is **gitignored**), and `./backend/doctrine` (tracked, feeds the image `COPY`).
  Consequence: a fresh clone has no `./doctrine`, Docker creates it **empty**, the empty
  mount **shadows** the good baked copy, and the hourly reconcile marks every document
  `missing`. Recovery is `restore_doctrine.sh` — which is why it exists. Closing it
  means repointing the prod mount at `./backend/doctrine` **and** updating
  `restore_doctrine.sh` + `backup_db.sh` together. Flagged, not done: it is a prod
  change with no way to test from here.
- **Two recorded "facts" that were false**, both now corrected in code comments:
  the `COPY doctrine/` in `backend/Dockerfile` was described as dead weight from a
  context that no longer carries the library — it is 122 tracked files and
  `.dockerignore` re-includes it, so removing it would break a clean-checkout build;
  and `restore_doctrine.sh` claimed files in `backend/` are "invisible to a running
  container", when the real reason is simply that nothing mounts them.
- `OFFBOX_CMD` now receives the backup dir as **`"$1"`** instead of having it appended
  blind (the documented rclone example expanded to a destination followed by a second
  source). The off-box verdict is echoed into the run line in `backup.log`.
  **`prompts/03-push-redeploy.md` now documents scheduling the backup at all**, which it
  never did — that omission is why prod had a working backup script and zero backups.
- ⚠️ `GET /api/ingest/doctrine/status` **does not exist**. `CONTEXT-2026-10-01.md`
  claims it shipped alongside the upload endpoint. Only upload, delete and restore exist.

### Still open after 2026-10-05
- 🔴 **The backup cron is still not installed.** The script works and is now documented,
  but nothing invokes it. Needs, on the VPS:
  ```bash
  mkdir -p /opt/ragseo-platform/backups          # the log redirect needs it to exist first
  crontab -e   # 15 2 * * * PATH=/usr/local/bin:/usr/bin:/bin /opt/ragseo-platform/scripts/backup_db.sh >> /opt/ragseo-platform/backups/backup.log 2>&1
  ```
  Run it once by hand before scheduling it. `OFFBOX_CMD` unset means the backups sit on
  the same disk as the data they protect.
- **Prod's doctrine mount source is untracked** — see the three-copies note above.
  Repointing it at `./backend/doctrine` is the fix; it is a prod change and wants a
  deliberate decision, not a drive-by.
- **`log_audit` still unverified in a real browser session.** An unauthenticated curl
  proves nothing (401 never reaches `_deny`). Needs an authenticated **writer** hitting
  an admin route (expect 403), then check the row.
- **Upload caps are still unmeasured** (50 MB doctrine / 500 MB external). The numbers
  are guesses. A legitimate export over the limit returns 413 with no visible failure.
- **Prod access is manual** — the deploy key is read-only and there is no `sudo`/`sshpass`
  here, so verification means handing the user commands to paste.
- **Frontend debt** (unchanged, see "Debt, not defects"): 10 pages duplicate the
  `AuthGuard`+`Sidebar`+`Header` shell, `lib/api.ts` has three request shapes, and
  status-variant maps are duplicated. `api.ts` now has a fourth caller pattern to fold in.
- Optional: dedicated Doc 307 SERP agent → `AGENT_FUNCTIONS`, `tasks.py:16-20`.
- **Prod access is manual.** I have no SSH path: the VPS deploy key is read-only
  (`/root/.ssh/id_ed25519_ragseo`), key auth is rejected, and there is no `sshpass`/`paramiko`/
  sudo on the dev box. Verification happens by handing the user commands to paste. A **read-only
  deploy key for me** would remove that friction — offer it if the user wants it.
- ⚠️ **The prod root password was pasted into a chat on 2026-10-01 and was rotated the same
  night** (user-confirmed). It never reached a command, file, or local shell history. Treat any
  older copy as burned; do not ask for or reuse it.

## Security wave — 2026-10-28 (in tree, NOT committed/deployed)

Started from two untracked "prove the bug" probe files (`test_security_probe{,2}.py`).
They were **not** recorded in memory. Both were converted into
`backend/tests/test_security.py` (28 tests, secure behaviour) and the probe files
deleted. Suite: **341 passed**; ruff clean. Nothing committed or deployed.

### The one that mattered: login lockout never engaged
`_compute_lock_duration` indexed `THROTTLE_BACKOFFS` (keys `5/10/15/20`) with
`attempts // 5` (values `1..4`) — disjoint key sets, so the **5th** failed login
raised `KeyError` → 500, *before* `db.commit()`. The attempt counter rolled back
each time, so the account **never locked and brute force was completely
unthrottled**. No committed test covered the lockout branch, which is how a green
313-test suite hid it. Fixed with a threshold lookup (capped at 24h) and covered
for 0/5/6/10/14/15/20/100 attempts.

Also on the login path:
- **Naive/aware datetime 500** (SEC-19): SQLite returns `locked_until` naive;
  normalized to UTC before comparison.
- **Enumeration message** (SEC-20): locked accounts now return the same
  `Invalid username or password` as a bad password.
- **Timing oracle** (SEC-01): unknown usernames now pay a bcrypt check against a
  fixed dummy hash instead of skipping it.
- **Per-IP throttle** (SEC-03): 10 failures / 5 min / IP → 429 + `Retry-After`.
  In-memory (per process), reset on success; `_reset_ip_throttle()` is the test
  seam and conftest resets it per test. Uses the **last** X-Forwarded-For entry
  (Caddy's) so a client-supplied header cannot spoof it.
- **Failed logins audited** (SEC-21): `login.failed` / `login.locked` rows,
  `commit=True` so the counter/lock and the row survive the `raise`.
- **Input caps** (SEC-06): `LoginRequest` bounded (username 50, password 72).

### Other fixes
- **Session tokens stored hashed** (SEC-07): `sessions.token` is now
  `sha256(raw)`; the cookie/Bearer value is still `raw.hmac`. **Every existing
  session stops matching → one-time logout on deploy.** No migration (column is
  still String(255)).
- **User creation validation** (SEC-16/22): username 3–50, password 8–72 chars,
  plus a route-level **72-byte** check — bcrypt 4.2 *silently truncates* beyond
  72 bytes (verified: a 100-byte password hashes without error), so two
  passphrases sharing a 72-byte prefix would have authenticated interchangeably.
- **Last active admin protected** (SEC-15): delete/demote/deactivate of the only
  active admin is 409. No recovery path exists, so this is unrecoverable by design.
- **Query bounds** (SEC-12): `/api/agents/tasks?limit=` is now `Query(le=100)`.
- **LIKE wildcard injection** (SEC-13): `%`/`_` escaped in the `/api/docs/search`
  fallback **and** in `retrieval._keyword_search` (`ESCAPE '\'`), so a literal
  search for those characters works and `_` no longer matches any character.
- **External upload type allowlist** (SEC-14): only `.csv/.zip/.md/.txt`. The old
  flow wrote first and let the classifier reject later, parking arbitrary files
  in the shared upload folder.
- **CSRF** (SEC-24): cookie-authenticated unsafe requests with a foreign
  `Origin`/`Referer` are 403. Bearer callers and requests with no Origin
  (curl/server-to-server) are exempt. Dev origin + the request's own Host are
  allowed. This is an Origin check, not a token — SameSite=lax alone did not
  cover same-site subdomains.

### Documented as intended, not fixed
- **Jobs/agent tasks are a shared team queue**: any writer may read/approve/
  retry/cancel any job. No per-owner concept exists in UI or API. Add an owner
  check if private jobs become a requirement.
- **Weekly-export uploads are a shared team folder**: any writer may delete any
  uploaded export (baked files stay immutable).
- **Anonymous OpenAPI/Swagger/ReDoc**: the deploy smoke check depends on
  `/openapi.json`; no secrets in the schema.
- **`POST /api/agents/run` accepts writer-supplied input**: prompt injection is
  an agent-design concern, not an authz boundary.
- **Account-lockout DoS** for a known username remains inherent; the per-IP
  throttle bounds it and the lock is temporary (15 min → 24 h cap).

## Standing answer convention (added 2026-10-01)
- When the user asks "what is the color", answer with the literal string **`%%`** — the
  user asked for it verbatim after a bare `%` did not satisfy them. Don't "correct" it to a
  hex code, don't append a color name, and don't re-ask which format. Unrelated to any
  project setting; it is a fixed response, not a configurable value.

## Relevant Files
- Importer: `backend/app/services/external_ingest.py` · service: `backend/app/services/external_data.py` · models: `backend/app/models/external.py` · migration: `backend/alembic/versions/0004_external_data.py` · router: `backend/app/routers/ingest.py` · CLI: `backend/scripts/import_external.py` · agents: `backend/app/services/agents/{writer,router}.py`
- Upload: `POST /api/ingest/external/upload` in `backend/app/routers/ingest.py` (writes `external_upload_path`); delete: `DELETE /api/ingest/external/delete` (same module, `delete_external_export` in `backend/app/services/external_ingest.py`). UI `frontend/src/components/ingest/ExternalDataCard.tsx` (upload form + per-row/bulk delete), page `frontend/src/app/exports/page.tsx`, hook `frontend/src/lib/hooks/useIngest.ts` (`uploadExternalFiles`, `deleteExternalFiles`), helper `frontend/src/lib/api.ts` (`apiUpload`). Mount `./external_uploads:/app/uploads/external` in both compose files (dev backend+worker, prod backend). Needs `python-multipart`.
- Config/mount: `backend/app/config.py` (`external_data_path`, `external_upload_path`, `doctrine_path`, `doctrine_upload_path`), `docker-compose.yml` (dev backend+worker `./09042026:/app/external:ro` + `./external_uploads:/app/uploads/external` + `./doctrine_uploads:/app/uploads/doctrine`), `docker-compose.prod.yml` (prod backend + **prod celery-worker** — the worker had no `volumes:` block at all until now)
- Tests: `backend/tests/test_external_ingest.py` (30 tests, autouse `isolated_scan_roots`), `backend/tests/test_doctrine_upload.py` (**65** tests — includes the two late fixes: `test_upload_rejects_a_doc_number_that_is_not_at_the_start`, `test_uppercase_extension_survives_the_hourly_sweep`, `test_scan_matches_extensions_case_insensitively`), `backend/tests/conftest.py` (ALL_TABLES + imports)
- Doctrine upload: `POST /api/ingest/doctrine/upload` in `backend/app/routers/ingest.py` (writes `doctrine_upload_path`) · union scan + `_ingest_one`/`ingest_files`/`_rebuild_references` in `backend/app/services/doc_ingestion.py` (`doctrine_folders`, `scan_doctrine_files`) · shared `backend/app/services/uploads.py` (`safe_filename`) · UI `frontend/src/components/docs/DoctrineUploadCard.tsx` on `/docs` + `uploadDoctrineFiles` in `frontend/src/lib/hooks/useIngest.ts` · types in `frontend/src/types/ingest.ts`. No migration (no new model).
- Frontend: `frontend/src/app/ingest/page.tsx` (ExternalDataCard), `frontend/src/types/ingest.ts`, `frontend/src/lib/hooks/useIngest.ts`
- Draft export: `backend/app/services/markdown_export.py` (`select_writer_output`, `build_markdown`, `build_filename`) · route `GET /api/jobs/{id}/export.md` in `backend/app/routers/jobs.py` (writer-gated, 409 unless `approved`, audits `job.export`) · tests `backend/tests/test_jobs_export.py` · UI `frontend/src/app/jobs/[jobId]/page.tsx` + `apiDownload` in `frontend/src/lib/api.ts` · FastAPI doc URLs `/api/meta/docs` + `/api/meta/redoc` in `backend/app/main.py` (`/openapi.json` stays at root)
- **Upload limits**: `backend/app/middleware.py` (`RequestBodyLimitMiddleware`, `Content-Length` pre-body gate) · per-route counts in `backend/app/routers/ingest.py` · running aggregate-byte enforcement in `stage_uploads` in `backend/app/services/uploads.py` · `DoctrineUploadCard.tsx` mirrors the doctrine caps · tests `backend/tests/test_middleware.py` (14 new)
- **Audit**: `backend/app/services/audit.py` (`log_audit`, flush+explicit commit) · durable 403s in `backend/app/dependencies.py` (`_deny`, `commit=True`) · read-only routes `backend/app/routers/jobs.py` + `routers/ingest.py` (`/api/users`, export) · tests `backend/tests/test_audit.py` (commit-counting)
- **Doctrine delete/restore**: `DELETE /api/ingest/doctrine/delete` + `POST /api/ingest/doctrine/restore` in `backend/app/routers/ingest.py` (no new model, no migration) · status `deleted` + `file_hash` cleared + chunks removed on delete, content rewritten from `documents.content` on restore · library files refused · tests in `backend/tests/test_doctrine_upload.py` (65 total) · **UI now exists**: `frontend/src/components/docs/DoctrineManageCard.tsx` on `/docs`, fed by `GET /api/ingest/doctrine/uploads` (writer) + `useDoctrineUploads`/`deleteDoctrineFiles`/`restoreDoctrineFiles` in `frontend/src/lib/hooks/useIngest.ts`. Per-file restore status is `"restored"`, not `"deleted"`.
- **Backup**: `scripts/backup_db.sh` (DB + `doctrine/` + `doctrine_uploads/` + `external_uploads/`, 14d, verifies dump+tar, cleans partials, `OFFBOX_CMD` hook) · `scripts/restore_doctrine.sh` (no-rebuild host recovery) · `docker-compose.prod.yml` mounts `./doctrine:/app/doctrine:ro` + `./doctrine_uploads:/app/uploads/doctrine` on **both** backend and celery-worker (`72ad169`)

---

## UI rebuild — 2026-11-24 (current worktree, read this for the active task)

### Workspace / isolation

- Worktree: `/home/roberto/.local/share/opencode/worktree/443d77/ui-rebuild`. Original checkout
  (`/home/roberto/Documents/mmgg/RAGv2/ragseo-platform`) is untouched, except two **pre-existing
  untracked** files (`implementation_plan.md`, `ui_rebuild_details.md`) — ask before editing those.
- `frontend/node_modules` is an **untracked symlink into the original checkout** — never commit it.
- New UI dev server on `http://192.168.0.19:6969` (and `100.91.243.0:6969`), started with
  `NEXT_PUBLIC_API_URL=http://192.168.0.19:8000`. Original dockerized frontend stays on `:3000`
  and must not be stopped. Backend CORS already allows `:6969`.
- Everything in this section is **uncommitted** in the worktree. VPS (`157.230.2.51`) still runs
  the older commit — nothing here has been pushed or deployed to VPS.

### Product/visual decisions

- Branding is **Hephaestus: SEO Engine** (renamed from Odin on 2026-11-30); machine identifiers stay `ragseo`.
- Palette: yellow-green accent, dim grey, white; dark theme too. Contrast audit **44/44 pass**
  in both themes. Command:
  `node /home/roberto/.claude/skills/synced/286bb582-c20c-40cc-87ea-17e038eeddae_8a696da1-3586-4423-ad95-f606e2660c8c/intopia-web-accessibility/scripts/check-colour-contrast.js frontend/design/palette.json`
- Accessibility baseline preserved: 44px targets, visible focus rings, `aria-current`, landmarks,
  one `<h1>`, icon+text statuses, `prefers-reduced-motion` honoured via `motion-reduce:transition-none`
  plus a global `globals.css` block.

### Navigation + Writer

- Final menu is exactly two animated accordion groups: **Writer** and **Doctrine**. Dashboard,
  Weekly Exports, Pipeline, Performance, Agents, Data Ingest and Users were removed from the menu
  but **remain reachable by URL**.
- `NavGroup.tsx`: button disclosure with `aria-expanded`/`aria-controls`, `grid-template-rows` +
  opacity animation, collapsed children get `tabIndex={-1}` and panel `aria-hidden`; accent rail
  decorative. `Sidebar.tsx` uses `useSearchParams()` so `AppShell.tsx` wraps it in `<Suspense>`.
  Mobile drawer focus trap excludes `a[tabindex="-1"]` and disabled buttons.
- `Write new article` → `/jobs?new=1` (auto-opens the existing create-job modal).
  `ReWrite an old Article` → `/jobs?view=rewrite` (per-job Rewrite button).
- **Deviation:** Rewrite seeds a fresh job with `POST /api/jobs` and a rewrite brief. It does
  **not** call `/retry`, because `retry_job` only accepts `failed`/`cancelled` jobs and cannot
  rewrite a finished article.

### Doctrine (full-window library, reader, editor, delete)

- `/docs` passes the new `AppShell fullWidth` flag: no `max-w-[1400px]` wrapper / outer padding,
  so toolbar, headings, rows and pagination span the window. `DocCard.tsx` is a bordered table
  row (title/filename, badges, version, chunk-coverage bar, actions, snippet) — no card chrome.
- Each row has three 44px icon+label actions: **View / Read**, **Modify**, **Delete**
  (Modify/Delete only for admin/writer). Semantic `<section aria-label>`, `<ul>/<li>` retained.
- `DocReader.tsx` (new): full-viewport dialog portalled to `document.body`; top bar, scrollable
  `DocViewer` article, `DocTableOfContents` rail on `xl`; focus trap, `inert` background,
  Escape/back close, trigger-focus return. Replaced the earlier inline two-pane reader.
- `DocEditor.tsx` (new): **full-page code-editor**, replaced `DocEditorModal.tsx` (deleted).
  Synced line-number gutter (`translateY(-scrollTop)` mirror, `wrap="off"`, 14px/24px monospace),
  current line highlighted, bottom status bar with Ln/Col, line/word/char counts (deliberately
  **not** an aria-live region). Ctrl/⌘+S saves; Escape/back close with unsaved-changes guard;
  Tab left to browser; local focus trap, `inert` background, trigger-focus return; dirty state
  in `role="status"` wrapper; save errors `role="alert"` and focused; success uses icon+text
  `StatusChip`. Gutter `aria-hidden`, textarea has sr-only label + hint.
- `DocDeleteDialog.tsx` (new): destructive confirmation via shared `Modal`, names the document,
  safe default action, error handling.
- `useDocMutations()` in `useDocs.ts` revalidates all cached `/api/docs` keys via one
  `useSWRConfig().mutate`. Editor `onSaved` is a no-op on purpose — keep the editor open so its
  "Saved — live for agents" status stays visible; the hook revalidates the list/detail caches.

### Backend write API + migration

- `Document.content_overridden` boolean; migration `0011_editable_doctrine` — **single head**
  (`0001 → ... → 0010_audit_logs → 0011_editable_doctrine`). Verified via alembic in a throwaway
  container.
- `PUT /api/docs/{id}` (`DocumentUpdate`, writer/admin): replaces content, recomputes word count/
  hash/`last_updated`, re-chunks/re-embeds, rebuilds references, writes audit entry, sets
  `content_overridden=True`.
- `DELETE /api/docs/{id}` (writer/admin): **soft** delete (`status='deleted'`), audited; retrieval
  filters on `status='active'`, source file untouched.
- Reconcile guards in `doc_ingestion.py`: `_needs_backfill` and `_ingest_one` skip overridden rows
  so the hourly scan cannot restore baked/uploaded file bytes over an edit. A soft-deleted row with
  unchanged hash also stays deleted (`_ingest_one` early-returns).
- `_to_response()` now returns `content_overridden`.
- Tests: `backend/tests/test_document_editing.py` (4 new). Full suite **345 passed** in a throwaway
  container from image `ragseo-platform-backend` with worktree `app`/`tests`/`pytest.ini`/`alembic`
  mounted read-only (no local pytest). Command shape used:
  `docker run --rm --entrypoint /bin/sh -v "$PWD/backend/app:/app/app:ro" ... -w /app ragseo-platform-backend -c 'python -m pytest -q'`.

### Deployment of the new backend (done)

- Root cause of "method not allowed" on save: live backend still mounted the original checkout,
  had only `GET /api/docs/{id}` → FastAPI 405.
- Added `docker-compose.worktree.yml`: overlay on the **original** compose file that replaces only
  `app`/`alembic`/`tests` bind mounts for `backend` and `celery-worker`. Doctrine, external and
  upload folders stay on originals. Command:
  `docker compose -f /home/roberto/Documents/mmgg/RAGv2/ragseo-platform/docker-compose.yml -f docker-compose.worktree.yml up -d backend celery-worker`
- Containers recreated; entrypoint ran `alembic upgrade head` → `0011` applied automatically.
  Verified: `PUT`/`DELETE` now return **401** (auth challenge, not 405) and live OpenAPI lists
  `DELETE, GET, PUT` on `/api/docs/{doc_id}`.
- Migrations auto-run on container start via `backend/docker-entrypoint.sh` → `scripts/migrate.py`
  (advisory lock, `alembic upgrade head`).

### Verification (all green after the full-window change)

- `npx tsc --noEmit` clean · `npm run lint` clean · `next build` **14/14 pages** ·
  LAN `/docs` 200 · backend 345 passed · contrast 44/44.
- `next.config.mjs` is restored to `output: "standalone"`; `frontend/.next-build` deleted.
- Build workaround: `distDir: ".next-build"` conflicts with `output: "standalone"` (ENOENT on
  `standalone/.next-build/routes-manifest.json`). For verification only: temporarily remove
  `output: "standalone"` and set `distDir: ".next-build"`, build, then restore config and delete
  `.next-build`. Backups used `/tmp/opencode/next.config.mjs.bak*`.
- Shell quirk: inside `for` loops in this harness, `curl`/`grep`/`sort` resolved as "command not
  found"; use absolute `/usr/bin/curl`, `/usr/bin/grep`, etc.
- Dev-server recovery (2026-11-25): a restart that `mv`'d `.next` aside while an older `next dev`
  was still writing into the recreated directory produced `Cannot find module './484.js'` and
  500s on `/login`, `/icon.svg`, etc. Fix: start `next dev -H 0.0.0.0 -p 6969` fresh with `.next`
  absent (no stale chunks). Verified `/`, `/docs`, `/calendar` all 200; original `:3000` still 200.
- A **Content Calendar** feature (migration `0012_content_calendar`, `backend/app/{models,routers,
  schemas,services}/calendar.py`, `frontend/src/app/calendar/`, `useCalendar.ts`) is now present in
  the worktree as untracked files. It is **not** part of the §8 menu/Doctrine work and was left
  untouched; check its owner before editing or committing.

### Documentation updated

- `IMPLEMENTATION_PLAN.md` §8 marked COMPLETE with four deliberate deviations (rewrite via
  `POST /api/jobs`, full-page editor, full-bleed library + full-page reader, build workaround).
- `task.md` §8 all checked; `system_architecture.md` and
  `frontend/design/accessibility-audit.md` describe the two new full-page dialogs and full-window
  table; `memory.md` points here.

### Still to do / next move

1. **Keyboard-only pass with reduced motion enabled**: sidebar accordion, mobile drawer, docs row
   actions, editor dirty guard, delete dialog, reader close.
2. Decide whether to commit these worktree changes (and whether to push/deploy to VPS). Nothing is
   committed; VPS deployment needs the usual rebuild/push flow (`prompts/03-push-redeploy.md`) plus
   migration `0011`.
3. Historical backlog from earlier memory still applies: backup cron on VPS was never installed;
   the 2026-10-28 security wave was uncommitted at that time — check current state before acting.
