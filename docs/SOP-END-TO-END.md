# SOP — End-to-End Operation (Hephaestus: SEO Engine)

**Date:** 2026-12-11  
**Repository:** `/home/roberto/Documents/mmgg/RAGv2/ragseo-platform`  
**Commit described:** `24a59c04b876bceda9b870bae424917da33f9ffc` (`.git/refs/heads/main`)  
**Scope:** operator procedure only (no code changes). Verified against source in this repo.

---

## 1) Purpose and mental model

**What it is.** Hephaestus: SEO Engine is a content-production platform. It ingests a doctrine library (Markdown docs in `backend/doctrine` plus uploaded doctrine files), then runs an analysis pipeline that turns measured source data into planning artifacts, then turns an approved plan into a content job (writer draft → auditor review → human approval → export).

**Stack (from `docker-compose.yml` / `README.md`):** Next.js 14 frontend, FastAPI backend, PostgreSQL 16 + pgvector (`pgvector/pgvector:pg16`), Redis 7, Celery worker + Celery beat + a dedicated `celery-analysis-worker` (analysis queue), Ollama (`nomic-embed-text`) for embeddings, Anthropic Claude for LLM agents.

**Core mental model (doctrine → analysis → plan → content):**
- **Doctrine** = source-of-truth Markdown documents. They are scanned/ingested into the DB as chunks/embeddings and retrieved by agents.
- **Analysis run** (`AnalysisRun`) = one collected/fused evidence pass. It stores keyword signals and can produce: Analyst report/insights, Intel Pack batch (Doc 300), Router Decision batch (Doc 306), Strategic Directive batch, Execution Plan batch (Doc 153 skeletons). Runs are started by an admin and processed by the `analysis.build` Celery task.
- **Execution plan** (`ExecutionPlanItem`, inside a batch) = the planning object for one keyword/page. Lifecycle is skeleton → human skeleton approval → full-plan generation (Phase 2) → human full-plan approval. Only an **approved full plan** can be handed to the writer.
- **Content job** (`AgentJob`) = production pipeline for one deliverable. A job can be created from a free-text request (router → writer → auditor) or from an approved plan (writer → auditor; router is skipped because the plan is already approved). Final human action is approve/cancel; approved jobs can be exported as Markdown.

**Important distinction:** an *analysis run* is evidence + planning artifacts; an *execution plan* is the per-keyword plan that may become writer-ready; a *content job* is the actual draft/audit/approval workflow.

## 2) Prerequisites

**Runtime/tools**
- Docker + Docker Compose (repo uses `docker compose ...`).
- Ports exposed by dev compose: frontend `6969` (container 3000), backend `8000`, Postgres `5432`, Redis `6379`, Ollama `11434`.
- Disk/network access to pull images and (first boot) pull the Ollama embedding model.

**Required/important env vars (exact names used in `docker-compose.yml` / `.env.example`)**
- Core: `DB_PASSWORD`, `DATABASE_URL` (local non-docker usage), `REDIS_URL`, `SECRET_KEY`, `ENVIRONMENT` (`development`|`production`), `CORS_ORIGINS`.
- LLM: `ANTHROPIC_API_KEY`, `LLM_MODEL` (default `claude-sonnet-5-5`), optional `LLM_EFFORT`, `CHAT_MODEL`, `CHAT_EFFORT`, `LLM_MAX_TOKENS`, `LLM_PLAN_MAX_TOKENS`, `LLM_THINKING_HEADROOM_TOKENS`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, `AGENT_DOC_MAX_CHARS`.
- Embeddings: `EMBEDDING_PROVIDER` (`ollama`|`voyage`|`none`), `OLLAMA_BASE_URL`, `VOYAGE_API_KEY`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`, `EMBEDDING_CONTEXT_LENGTH`, `EMBEDDING_CHARS_PER_TOKEN`.
- Admin seed: `DEFAULT_ADMIN_USERNAME`, `DEFAULT_ADMIN_PASSWORD` (default `changeme`; production seeding is blocked unless changed).
- Frontend build/runtime: `NEXT_PUBLIC_API_URL`.

**Source kill switches / approval flags (all default off).** A source must be enabled (and some also approved/configured) before use. Exact names:
- Global/master: `SEO_SOURCES_ENABLED`.
- Google creds: `GOOGLE_APPLICATION_CREDENTIALS`, `GOOGLE_OAUTH_TOKEN_FILE`.
- GSC: `GSC_ENABLED`, `GSC_CREDENTIALS_FILE`, `GSC_PROPERTIES`, `GSC_RATE_LIMIT_PER_MINUTE`, `GSC_ROW_LIMIT`, `GSC_MAX_PAGES`.
- GA4: `GA4_ENABLED`, `GA4_CREDENTIALS_FILE`, `GA4_PROPERTY_IDS`, `GA4_DOMAIN_MAP`, `GA4_MAX_CONCURRENCY`, `GA4_ROW_LIMIT`.
- Ahrefs (paid): `AHREFS_ENABLED`, `AHREFS_API_KEY`, `AHREFS_DOMAINS`, `AHREFS_MONTHLY_UNIT_CAP`, `AHREFS_PAYG_ENABLED`, `AHREFS_MIRROR_APPROVED` (written approval gate for mirror/report use), `AHREFS_RATE_LIMIT_PER_MINUTE`, `AHREFS_COUNTRY`, `AHREFS_MAX_KEYWORDS`, `AHREFS_SERP_TOP_POSITIONS`, `AHREFS_REPORT_TTL_SECONDS`, `AHREFS_INCLUDE_DRIVE_KEYWORDS`, `AHREFS_REPORT_KEYWORDS`.
- Serper (paid): `SERPER_ENABLED`, `SERPER_API_KEY`, `SERPER_STORAGE_APPROVED`, `SERPER_LANGUAGE`, `SERPER_REGION`, `SERPER_RESULT_COUNT`, `SERPER_TIMEOUT_SECONDS`, `SERPER_RATE_LIMIT_PER_MINUTE`.
- AlsoAsked: `ALSOASKED_ENABLED`, `ALSOASKED_API_KEY`, `ALSOASKED_STORAGE_APPROVED`, `ALSOASKED_LANGUAGE`, `ALSOASKED_REGION`, `ALSOASKED_DEPTH`, `ALSOASKED_RATE_LIMIT_PER_MINUTE`.
- DataForSEO (pay-as-you-go): `DATAFORSEO_ENABLED`, `DATAFORSEO_LOGIN`, `DATAFORSEO_PASSWORD`, `DATAFORSEO_DOMAINS`, `DATAFORSEO_KEYWORDS`, `DATAFORSEO_LOCATION_CODE`, `DATAFORSEO_LANGUAGE_CODE`, `DATAFORSEO_RANKED_LIMIT`, `DATAFORSEO_MAX_COST_PER_REFRESH`.
- Ubersuggest: `UBERSUGGEST_ENABLED`, `UBERSUGGEST_MCP_URL`, `UBERSUGGEST_DAILY_SEARCHES`, `UBERSUGGEST_MONTHLY_CREDITS`, `UBERSUGGEST_TERMS_APPROVED`, `UBERSUGGEST_DOMAINS`, `UBERSUGGEST_RATE_LIMIT_PER_MINUTE`.
- Visby: `VISBY_ENABLED`, `VISBY_MCP_URL`, `VISBY_OAUTH_TOKEN_FILE`, `VISBY_STORAGE_APPROVED`, `VISBY_DOMAINS`, `VISBY_VISIBILITY_ENGINES`, `VISBY_RATE_LIMIT_PER_MINUTE`.
- SERP (Drive exports, read-only): `SERP_ENABLED`, `SERP_CREDENTIALS_FILE`, `SERP_DRIVE_FOLDER_ID`, `SERP_DRIVE_FOLDER_URL`, `SERP_WEBHOOK_URL`.
- Retained but not active in UI/scheduler: `ATP_*` (kept for historical rows/tests only).

**Credentials/files:** place vendor credentials in `./secrets` (mounted read-only to `/app/secrets`). Google OAuth token helper: `backend/scripts/google_oauth_token.py`. Visby OAuth helper: `backend/scripts/visby_oauth.py`. Weekly export folder is mounted from `./09042026` to `/app/external:ro` in dev compose.

## 3) First-time setup

1. **Create env file.**
   ```bash
   cp .env.example .env
   ```
   Set at minimum `ANTHROPIC_API_KEY` (for LLM agents) and review `DB_PASSWORD`/`SECRET_KEY`. Leave source switches off unless credentials + approvals are ready.

2. **Start the stack (builds images; migrations run on backend start per README).**
   ```bash
   docker compose up --build -d
   ```

3. **Confirm health.**
   ```bash
   curl -s http://localhost:8000/api/health
   # expect: {"status":"ok"}
   docker compose ps
   ```
   UI: `http://localhost:6969` (dev compose). API: `http://localhost:8000`.

4. **Run migrations (explicit/safe).**
   ```bash
   docker compose exec backend alembic upgrade head
   ```

5. **Seed admin + ingest doctrine.**
   ```bash
   docker compose exec backend python scripts/seed.py
   ```
   `seed.py` creates extension/tables as needed, creates default admin (only when missing; production blocks default password), then runs doctrine ingestion.

6. **(Optional) Manual doctrine re-ingest.**
   ```bash
   docker compose exec backend python scripts/ingest_docs.py
   # or admin API:
   curl -X POST http://localhost:8000/api/ingest/reingest -b "session_token=..."
   ```

7. **Verify retrieval/embeddings.**
   - In UI: open **`/ingest`** (Ingest Ops) and check doctrine totals/embedding coverage; or **`/docs`** for doctrine list/search.
   - API: `GET /api/ingest/status` (admin) shows `totals.chunks`, `totals.embedded`, `embedding_coverage`.
   - If embeddings are missing after provider/model change: set correct embedding env vars, restart, run `POST /api/ingest/reingest` (admin). `EMBEDDING_PROVIDER=none` means keyword-only retrieval is expected.

8. **Default login (dev).** Username `admin`, password `changeme` (from settings defaults). Change/default-password seeding is blocked in production unless `DEFAULT_ADMIN_PASSWORD` is changed.

## 4) Roles / accounts

**Exact role strings (code):** `admin`, `writer`, `viewer` (`User.role` default is `writer`; auth schema allows `admin|writer|viewer`).

| Capability | admin | writer | viewer |
|---|---:|---:|---:|
| Sign in / own session (`/api/auth/login`, `/api/auth/me`, logout) | Yes | Yes | Yes |
| Read signed-in reporting/data endpoints that use `get_current_user` (e.g. GSC/GA4 report read, SERP report/files, Serper/AlsoAsked search lists) | Yes | Yes | Yes |
| Writer actions (`require_writer`: admin or writer): jobs/exports, chat/agents task endpoints, calendar/learning writes listed as writer, doc upload, external upload/delete, etc. | Yes | Yes | No (403) |
| Admin-only (`require_admin`): analysis run trigger, source config/sync/refresh controls, ingest reingest/status, settings, users, audit, plan approve/generate/full-approve, SERP refresh/collect, Ahrefs/Ubersuggest/Visby admin controls | Yes | No (403) | No (403) |

**Account/admin routes:** `/admin/users` UI (admin). API: `GET/POST/PATCH/DELETE /api/users...` (admin), audit at `/api/audit` (admin). Auth endpoints: `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`.

## 5) Daily operation (end to end)

### A. Connect / verify data sources
1. **Set env flags/credentials** in `.env` (see section 2), put credential files in `./secrets/`, restart affected services: `docker compose up -d`.
2. **Check source status in UI**: open **`/settings/sources`** (admin) for source/config state. Reporting pages under **`/reporting/*`** show per-source status/read views.
3. **GSC** (admin): seed properties `POST /api/gsc/properties/seed` (UI source/settings flow); queue sync `POST /api/gsc/sync` with `{"site_url","day","provisional","search_type"}`. Status/coverage: `GET /api/gsc/properties`, `GET /api/gsc/runs`, `GET /api/gsc/report?site_url=...&range=30d` (reader-visible). UI: **`/reporting/google-search-console`**.
4. **GA4** (admin): seed `POST /api/ga4/connections/seed`; queue sync `POST /api/ga4/sync` (`property_id`, `day`, `provisional`) or realtime `POST /api/ga4/realtime`. Status: `GET /api/ga4/connections`, `GET /api/ga4/runs`, report `GET /api/ga4/report?property_id=...&range=30d&data_state=final|provisional`. UI: **`/reporting/google-analytics`**.
5. **SERP (Drive folder exports, read-only)**: set `SERP_ENABLED=true` and credentials/folder. View status/files/report: `GET /api/serp/status`, `GET /api/serp/files`, `GET /api/serp/report`, `GET /api/serp/runs/{run_id}`. Admin refresh: `POST /api/serp/refresh`. Admin dispatch collection webhook: `POST /api/serp/collect` with `{"keywords":["..."]}`. UI: **`/reporting/serp`**.
6. **Ahrefs** (paid; kill switch + `AHREFS_MIRROR_APPROVED`): status `GET /api/ahrefs/status|report/status`; admin queue `POST /api/ahrefs/rank`, `POST /api/ahrefs/refdomains`, `POST /api/ahrefs/usage`; report refresh `POST /api/ahrefs/report/refresh`. UI: **`/reporting/ahrefs`**.
7. **Visby**: status `GET /api/visby/status`; admin MCP summary queue `POST /api/visby/summary`; CSV upload `POST /api/visby/csv`. Token state may show `reauth_required`/expired/missing. UI: **`/reporting/visby`**.
8. **AlsoAsked**: status `GET /api/alsoasked/status`; admin account check/search queue `POST /api/alsoasked/search` (`terms` or `keyword`). View `GET /api/alsoasked/searches`, `GET /api/alsoasked/searches/{search_id}`. UI: **`/reporting/also-asked`**.
9. **Serper**: status `GET /api/serper/status`; admin queue `POST /api/serper/search`; view `GET /api/serper/searches`, `GET /api/serper/searches/{search_id}`. UI: **`/reporting/serper`**.
10. **Ubersuggest**: status `GET /api/ubersuggest/status`; admin queue MCP report `POST /api/ubersuggest/report` or upload CSV `POST /api/ubersuggest/csv`. UI: **`/reporting/ubersuggest`**.
11. **DataForSEO** (paid pull): status `GET /api/dataforseo/report/status`; read latest `GET /api/dataforseo/report`; admin refresh (spends money) `POST /api/dataforseo/report/refresh`. UI: **`/reporting/dataforseo`**.
12. **External file uploads** (GSC/GA4/Ubersuggest/lead exports): UI **`/exports`**. API: `POST /api/ingest/external/upload` (multipart files), delete `POST /api/ingest/external/delete` (writer/admin as routed). Allowed extensions: `.csv,.zip,.md,.txt`.

### B. Trigger an analysis run
1. Open **`/analysis`** (Analysis Dashboard). Click **Start Analysis** (admin only).
2. API equivalent:
   ```bash
   curl -X POST http://localhost:8000/api/analysis/runs -b "session_token=..."
   # -> {"task_id":"...","status":"queued","message":"Analysis run queued for processing"}
   ```
3. **What runs (overseer):** collect source data per domain (`mastershield.com`, `kleangutter.com`, `micromeshgutterguards.com`) → fuse keyword signals → Analyst LLM batch review (or deterministic fallback) → store signals → generate run summary → generate Intel Pack batch (Doc 300) → Router Decision (Doc 306) → Strategic Directives → Execution Plan skeletons (Doc 153). Task: `analysis.build` on the `analysis` Celery queue.
4. **Expected duration:** variable (minutes). Analyst batches are 25 keywords with up to 2 retries; full pipeline includes multiple LLM stages. Worker task limits: `soft_time_limit=3600`, `time_limit=3900` seconds for analysis tasks.
5. **Watch progress:** refresh **`/analysis`** or poll `GET /api/analysis/runs` / `GET /api/analysis/runs/{run_id}`. Run `status` values: `queued`/`running`/`completed`/`failed` (model default `queued`; overseer sets `running`/`completed`/`failed`).

### C. Review keyword signals (664-scale table)
1. On **`/analysis`**, open a run and review the keyword table (from `GET /api/analysis/runs/{run_id}/keywords`).
2. **Meaning (from code/models):**
   - `revenue_signal`: `high|medium|low|conflicting` (Doc 300 decision logic; deterministic fallback reason stored in `revenue_signal_reason`).
   - `data_confidence`: `high|medium|low`.
   - `requires_review`: true when evidence is insufficient/conflicting or human review is required.
   - `flags`: comma-separated (e.g. `near_page_1`, `has_volume`, `has_ai_visibility`, `no_impressions`).
3. **Filter/sort (API query params):** `domain`, `revenue_signal`, `data_confidence`, `requires_review`, `flag`, `sort` (`rank_score|gsc_clicks|gsc_impressions|gsc_position`), `order`, `limit`, `offset`. The UI provides table filters; use API for exact filtering.
4. **Also review:** stats panel `GET /api/analysis/runs/{run_id}/stats` (top opportunities, source coverage/periods, domain measurements).

### D. Review/approve intel pack, router decision, directive, and execution-plan skeleton
1. In the run detail on **`/analysis`**, inspect:
   - Analyst report: `GET /api/analysis/runs/{run_id}/analyst-report`.
   - Intel Pack (Doc 300): `GET /api/analysis/runs/{run_id}/intel-pack` (batch may be `validated` or `rejected`; may be unavailable).
   - Router decision (Doc 306): `GET /api/analysis/runs/{run_id}/router-decision`.
   - Strategic directives: `GET /api/analysis/runs/{run_id}/strategic-directives`.
   - Execution plans: `GET /api/analysis/runs/{run_id}/execution-plans`.
2. **Approve/reject skeleton** (admin): `POST /api/analysis/runs/{run_id}/execution-plans/{plan_id}/approve-skeleton` body `{"action":"approve"}` or `{"action":"reject","reasons":[...]}`.
   - Approve sets `human_approval_status=approved`, `plan_status=skeleton_approved`, `page_map_confirmed=true`.
   - **Blocked unless confirmed:** if `page_map_status` is `review_required` or `cannibalization_risk`, or canonical URL is invalid, approval is refused unless body includes `"page_map_confirmed": true`.
3. **Generate full plan** (admin, only after skeleton approval): `POST /api/analysis/runs/{run_id}/execution-plans/{plan_id}/generate-full-plan`.
   - Preconditions (code): `plan_status == "skeleton_approved"`, brand not `assigned-brand-review`, skeleton exists and is not a deterministic fallback placeholder.
   - This queues `analysis.full_plan` and returns `outcome:"queued"` + `task_id`. Poll `GET /api/analysis/runs/{run_id}/execution-plans/{plan_id}/full-plan-task/{task_id}`.
4. **Approve/reject full plan** (admin): `POST /api/analysis/runs/{run_id}/execution-plans/{plan_id}/approve-full` with `{"action":"approve"|"reject"}`.
   - Only valid when `plan_status == "pending_sot"`.
   - Approve sets `human_approval_status=approved`, `plan_status=approved` (this is the writer-handoff gate).
   - Reject sets `human_approval_status=rejected`, `plan_status=skeleton_approved` (can regenerate Phase 2).

### E. Create a content job, review, approve, export
1. **From approved plan (preferred):** `POST /api/analysis/runs/{run_id}/execution-plans/{plan_id}/create-job` (writer/admin). Plan must pass handoff gate (`plan_status=approved`, `human_approval_status=approved`, resolved brand not blank/`assigned-brand-review`, valid full plan payload). One active job per plan is enforced (`running`/`awaiting_approval` conflict).
2. **From free-text request:** UI **`/jobs`** → create job, or API `POST /api/jobs` with `{"request":"... (min 10 chars)","title?","brand?","content_type?"}`.
3. **Plan-to-job API (exact):** `POST /api/analysis/runs/{run_id}/execution-plans/{plan_id}/create-job` (writer/admin). Returns `job_id`, `status`, `source_plan_id`.
4. **What happens:**
   - Free-text job: dispatches `router` stage, then writer, then auditor.
   - Plan job: skips router; dispatches `writer` with approved plan payload, then auditor.
4. **Audit/revision loop:** auditor verdict `pass` or `pass_with_notes` => job becomes `awaiting_approval`. Verdict `fail` => writer revision with feedback, up to `max_revisions` (default 2). When revisions are exhausted, job fails with escalation note.
5. **Statuses:** job `running|awaiting_approval|approved|failed|cancelled`; stage `pending|running|completed|failed|skipped`.
6. **Operator actions:** open **`/jobs/{jobId}`**. Approve: `POST /api/jobs/{job_id}/approve` (only when `awaiting_approval`). Retry failed: `POST /api/jobs/{job_id}/retry`. Cancel: `POST /api/jobs/{job_id}/cancel`. Export approved Markdown: `GET /api/jobs/{job_id}/export.md` (only when `approved`).

### F. Reporting pages and exports
- **UI reporting routes (actual):** `/reporting/google-search-console`, `/reporting/google-analytics`, `/reporting/ahrefs`, `/reporting/visby`, `/reporting/dataforseo`, `/reporting/serp`, `/reporting/also-asked`, `/reporting/serper`, `/reporting/ubersuggest`, `/reporting/answer-the-public` (page exists; verify data availability in your deployment).
- **Backend reporting/router prefixes:** `/api/gsc/*`, `/api/ga4/*`, `/api/ahrefs/*`, `/api/visby/*`, `/api/dataforseo/*`, `/api/serp/*`, `/api/alsoasked/*`, `/api/serper/*`, `/api/ubersuggest/*`, plus exports upload/delete under `/api/ingest/external/*` and stats `/api/stats`.
- **Exports:** approved content download is job-level (`GET /api/jobs/{job_id}/export.md`). Data/export uploads are managed via **`/exports`** + `/api/ingest/external/*`.

## 6) Reading the outputs

**Execution plan skeleton vs full plan**
- Skeleton (Phase 1 / Doc 153 Step 0C): stored on `ExecutionPlanItem.skeleton` with `plan_status="skeleton"`, `human_approval_status="pending"`. Contains direction (H1, win_vector, content_angle, intent/archetype, ordered H2s, key takeaways, FAQs, etc.). Must be human-approved before Phase 2.
- Full plan (Phase 2): generated only for `skeleton_approved` plans; stored in `full_plan_payload` and moves to `pending_sot` on successful generation. Human full approval moves to `plan_status="approved"`. Full plan is the binding writer input (structure/order/targets/citations/constraints); writer handoff rejects anything not approved.

**Writer/auditor verdict**
- Auditor returns structured verdict (`pass`, `pass_with_notes`, or `fail`) with findings. Orchestrator treats `pass` and `pass_with_notes` as approved-for-human-gate (`awaiting_approval`); `fail` routes back to writer with feedback.
- Findings are grouped by audit category/area in the auditor output (see job stage output in `/jobs/{jobId}` / job detail API). Use the stage `output_data` to read verdict, summary, and findings.

## 7) Operating limits / known behaviors (verify before acting)

- **Intel Pack is exactly 2 packs per run.** `generate_intel_pack()` selects top 2 keyword signals (`limit(2)`) and the prompt/rules require exactly two Intel Pack objects. A large keyword set therefore needs multiple analysis runs/batches over time; do not expect one run to produce packs for every keyword.
- **Analyst LLM batching is 25 keywords** (`BATCH_SIZE = 25`) with up to 2 retries (`MAX_RETRIES = 2`); on LLM failure it falls back to deterministic rules.
- **Analysis stages can be partial without failing the run.** Overseer marks run `completed` even when Intel Pack / Router Decision / Strategist / Execution Plan are `unavailable` or rejected (summary includes those statuses). Analyst coverage can also be partial (some keywords enriched, others fallback) — check `analyst-report` status/coverage.
- **Fallback/placeholder plans cannot generate full plans.** Full-plan gate rejects: not `skeleton_approved`, brand `assigned-brand-review`, missing skeleton, or fallback skeleton placeholder (single “Overview” section). Re-run analysis when LLM is available and approve a real skeleton.
- **Doctrine reconcile runs hourly** (Celery beat: `doctrine-reconcile-hourly`, `crontab(minute=0)`) and may take long on first full ingest (task time limit 3900s). It reconciles doctrine DB with filesystem; uploads are scanned from writable doctrine upload folder.
- **Ollama is CPU-bound in dev.** First startup pulls `nomic-embed-text`; backend/worker wait for Ollama healthy/model present. Slow embeddings/ingest are expected on CPU-only hosts.
- **Other scheduled tasks:** session prune every 6h, task sweeper every 5 min, GSC/GA4/Ahrefs/Ubersuggest/Visby scheduled jobs exist but source tasks no-op unless enabled/approved.

## 8) Troubleshooting

| Symptom | Likely cause | Check (exact command) | Fix |
|---|---|---|---|
| UI/API not responding | Containers down / port conflict | `docker compose ps` ; `curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/api/health` | `docker compose up -d`; inspect logs `docker compose logs --tail=200 backend frontend` |
| Backend unhealthy | DB/Redis/Ollama not ready, bad env | `docker compose logs --tail=200 backend` ; `docker compose exec backend alembic current` | Fix `.env`, ensure db/redis/ollama healthy, then `docker compose up -d --build backend` |
| Migrations missing | Schema drift / fresh DB | `docker compose exec backend alembic upgrade head` ; `docker compose exec backend alembic current` | Run upgrade; rerun seed only if needed |
| Empty/partial source data | Source disabled/unapproved/no credentials/no sync | `curl -s http://localhost:8000/api/gsc/properties -b "session_token=..."` (admin) or source status endpoints; check `.env` flags | Enable required `*_ENABLED`/approval flags, add creds in `./secrets`, run seed/sync endpoint, refresh report |
| Source blocked/reauth (esp. Visby/Google) | OAuth token expired/missing or auth rejected | `curl -s http://localhost:8000/api/visby/status -b "session_token=..."` ; `docker compose logs --tail=200 backend` | Re-run OAuth helper (`backend/scripts/google_oauth_token.py` or `backend/scripts/visby_oauth.py`), update token/secret files, restart |
| 0 embeddings / slow ingest | Ollama not ready, provider mis-set, model pull slow | `docker compose logs --tail=200 ollama` ; `curl -s http://localhost:11434/api/tags` ; `curl -s http://localhost:8000/api/ingest/status -b "session_token=..."` | Wait for model pull (CPU-bound), confirm `EMBEDDING_PROVIDER/OLLAMA_BASE_URL`, then `POST /api/ingest/reingest` |
| Analysis run stuck/no progress | Worker/beat/analysis-worker down or queue issue | `docker compose ps` ; `docker compose logs --tail=200 celery-worker celery-analysis-worker celery-beat` | Restart workers: `docker compose up -d celery-worker celery-analysis-worker celery-beat`; confirm Redis healthy |
| Analysis stage partial / “unavailable” | Upstream stage failed validation or LLM unavailable | `GET /api/analysis/runs/{id}` and `/intel-pack`, `/router-decision`, `/strategic-directives`, `/execution-plans` | Review validation errors; fix API key/model/credits; rerun analysis. Partial can still be `completed`. |
| Plan generation refused (409) | Plan not eligible (not `skeleton_approved`, brand `assigned-brand-review`, fallback skeleton, missing skeleton) | `GET /api/analysis/runs/{run_id}/execution-plans` (check `plan_status`, `brand`, skeleton) | Approve real skeleton, resolve brand/page-map issues, re-run analysis if skeleton is fallback |
| Full plan cannot be approved/sent to writer | Full plan not in `pending_sot` / not approved | `GET /api/analysis/runs/{run_id}/execution-plans` ; check `plan_status` | Generate full plan, then `approve-full`; only `approved` plans can create jobs |
| Content job failed | Stage task error, audit exhausted revisions, stale task reclaimed | `GET /api/jobs/{job_id}` (stage error/output) ; `docker compose logs --tail=200 celery-worker` | Fix root cause (LLM/validation), then `POST /api/jobs/{job_id}/retry` or create new job |
| Worker/beat down | Container crash/config | `docker compose ps` ; `docker compose logs --tail=200 celery-worker celery-beat celery-analysis-worker` | `docker compose up -d celery-worker celery-beat celery-analysis-worker` |
| Celery task stuck | Worker lost/revoked mid-task; stale running task | `docker compose logs --tail=200 celery-worker celery-analysis-worker` ; check job/task updated times | Wait for sweeper (`pipeline.sweep_stale` every 5 min) or restart workers; retry failed job |

## 9) Maintenance

- **Doctrine sync/upload:** upload `.md` via UI **`/docs`** or `POST /api/ingest/doctrine/upload` (writer/admin). Naming rules enforced (must start with `Doc`, match `Doc <number>_<Title>.md`/`:`, `.md`, max 255 chars, 10 MB; batch limits apply). Baked doctrine is read-only; library changes are ops (see runbook/redeploy flow).
- **Re-ingest/backfill:** `POST /api/ingest/reingest` (admin) or `docker compose exec backend python scripts/ingest_docs.py`. Re-ingest backfills missing vectors.
- **Backups (DB volume):** Postgres data is in Docker volume `pgdata`. For deploy-grade backup/restore, follow `docs/RUNBOOK.md` and `scripts/backup_db.sh` / `scripts/restore_doctrine.sh` referenced there.
- **Logs:** `docker compose logs -f backend celery-worker celery-analysis-worker celery-beat frontend`.
- **Updating/redeploying:** use git pull + rebuild per `prompts/03-push-redeploy.md` (includes required smoke checks and Caddy note). Operational recovery/restore details live in `docs/RUNBOOK.md` (do not duplicate; follow those runbooks).

## 10) Quick reference

**Key URLs (dev compose)**
- Frontend: `http://localhost:6969/`
- Login: `/login`
- Analysis: `/analysis`
- Jobs: `/jobs`, `/jobs/{jobId}`
- Doctrine: `/docs`, `/docs/{docId}`
- Ingest Ops: `/ingest`
- Exports/uploads: `/exports`
- Reporting: `/reporting/google-search-console`, `/reporting/google-analytics`, `/reporting/serp`, `/reporting/ahrefs`, `/reporting/visby`, `/reporting/also-asked`, `/reporting/serper`, `/reporting/ubersuggest`, `/reporting/dataforseo`, `/reporting/answer-the-public`
- Settings/Admin: `/settings/*`, `/admin/users`
- API health: `http://localhost:8000/api/health`
- API docs (FastAPI): `http://localhost:8000/api/meta/docs`

**Main commands**
```bash
cp .env.example .env
docker compose up --build -d
docker compose exec backend alembic upgrade head
docker compose exec backend python scripts/seed.py
docker compose exec backend python scripts/ingest_docs.py
curl -s http://localhost:8000/api/health
docker compose logs --tail=200 backend celery-worker celery-analysis-worker celery-beat
```

**Main env vars (minimum):** `DB_PASSWORD`, `SECRET_KEY`, `ENVIRONMENT`, `ANTHROPIC_API_KEY`, `LLM_MODEL`, `EMBEDDING_PROVIDER`, `OLLAMA_BASE_URL`, `DEFAULT_ADMIN_USERNAME`, `DEFAULT_ADMIN_PASSWORD`, `SEO_SOURCES_ENABLED` + per-source `*_ENABLED`/approval flags.

**Role names:** `admin`, `writer`, `viewer`.

**Key status names**
- Analysis run: `queued`, `running`, `completed`, `failed`.
- Execution plan: `skeleton`, `skeleton_approved`, `pending_sot`, `approved`, `rejected` (+ `human_approval_status`: `pending`/`approved`/`rejected`).
- Content job: `running`, `awaiting_approval`, `approved`, `failed`, `cancelled`.
- Job stage: `pending`, `running`, `completed`, `failed`, `skipped`.
- Source/coverage states seen in code: `ok`, `empty`, `disabled`, `blocked`, `error`.

## What good looks like (daily)

- [ ] `GET /api/health` returns `{"status":"ok"}` and all compose services are up (including `celery-worker`, `celery-analysis-worker`, `celery-beat`, `ollama`).
- [ ] Admin can sign in; non-admin roles see only permitted actions.
- [ ] Required data sources show enabled/approved/configured as intended and latest sync/report dates are visible.
- [ ] Doctrine ingest status shows expected docs/chunks and non-zero embedding coverage (unless `EMBEDDING_PROVIDER=none`).
- [ ] New analysis run completes (`completed`) and keyword signals/stats populate; partial stage statuses are understood and recorded.
- [ ] Intel Pack / Router / Strategic Directive / Execution Plan artifacts are present for the run (or explicitly unavailable/rejected with errors reviewed).
- [ ] Skeleton approved only after page-map/canonical issues are resolved or explicitly confirmed; full plan generated and then approved (`plan_status=approved`).
- [ ] Content job from approved plan reaches `awaiting_approval`, human approves it, and Markdown export downloads successfully.
