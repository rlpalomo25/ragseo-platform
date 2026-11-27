# Implementation plan — external SEO source connectors

Research basis: `/home/roberto/Documents/mmgg/RAGv2/ragseo-platform/reports/SEO source integration research.md`
(notes in `research_notes/SEO source integration research/`). No code changes are included in this plan.

Rule for every phase: vendor credentials stay in the backend; every imported row is an append-only
observation with provenance; vendor estimates are never mixed with measured GSC/GA4 KPIs; each
adapter has a kill switch. Do not run `npm run build` while the `:6969` dev server is live —
use `npx tsc --noEmit` + `npm run lint`, and build only after stopping the dev server.

## Phase 0 — foundation (blocks everything)

Files (paths relative to this worktree unless noted):

- **[MODIFY] `/home/roberto/Documents/mmgg/RAGv2/ragseo-platform/docker-compose.yml`** and
  **[MODIFY] `/home/roberto/Documents/mmgg/RAGv2/ragseo-platform/docker-compose.prod.yml`**
  Add a `celery-beat` service running `celery -A app.celery_app beat`; today only `celery-worker`
  runs, so the existing `beat_schedule` never fires.
- **[MODIFY] `backend/requirements.txt`** — add pinned Google client libs, and any MCP/browser
  dependency only in the phase that needs it. Keep the existing `kombu==5.4.2` pin.
- **[MODIFY] `backend/app/config.py`** — typed fields with empty defaults for all source
  credentials, plan caps and feature kill switches; no ad-hoc `os.getenv` in adapters.
- **[MODIFY] `backend/app/models/external.py`** — add `source`, `import_method`, `capture_method`,
  `request_fingerprint`, `data_as_of`, `is_estimate`, `signal_family`, `raw_payload` to the
  provenance base; add `api_sync_runs`, `source_connections`, `source_quota_ledger`,
  `metric_observations` and DB views separating measured from estimated metrics.
- **[NEW] `backend/alembic/versions/0013_source_foundations.py`** — after
  `0012_content_calendar`.
- **[NEW] `backend/app/services/source_runs.py`** — run ledger + idempotency helpers.
- **[NEW] `backend/app/services/source_limits.py`** — Redis token bucket / locks shared by workers.
- **[MODIFY] `backend/tests/conftest.py`** — register new tables in `ALL_TABLES`.
- **[NEW] `backend/tests/test_source_foundations.py`** — provenance, dedupe, rate-limit tests.

Verification: `pytest -m "not integration"`, `alembic upgrade head`, confirm beat process is up.

## Phase 1 — Google Search Console (first real connector)

- **[NEW] `backend/app/services/gsc_client.py`** — Search Console API v1 client; explicit `type`,
  `rowLimit=25000`, `startRow`, `dataState`; totals separate from detail rows.
- **[NEW] `backend/app/models/gsc.py`** + **[NEW] `backend/alembic/versions/0014_gsc_api.py`** —
  `gsc_property` registry; extend `search_console_daily` / `search_console_dims` with property,
  search type, data state, fingerprint and ordered JSON keys; keep `ai_overview_impressions` for
  manual GenAI CSV only.
- **[NEW] `backend/app/routers/gsc.py`** — admin sync + read endpoints (finalized vs provisional).
- **[MODIFY] `backend/app/main.py`** — register router.
- **[MODIFY] `backend/app/tasks.py`** / **[MODIFY] `backend/app/celery_app.py`** — named backfill
  and daily finalization tasks with D-3 final / D-2-D-1 provisional refreshes.
- **[NEW] `frontend/src/components/ingest/SourceGscCard.tsx`** + read view (provisional badge,
  no summing detail rows into headline KPIs); mounted from the admin Data Ingest page.
- **[NEW] `backend/tests/test_gsc.py`** — pagination, PT dates, idempotency, provisional→final.

## Phase 2 — GA4 Data API

- **[NEW] `backend/app/services/ga4_client.py`** — `runReport`/`getMetadata`/`runRealtimeReport`,
  quota return, ≤5 concurrency per property.
- **[NEW] `backend/app/models/ga4.py`** + **[NEW] `backend/alembic/versions/0015_ga4_api.py`** —
  `ga4_connections`, `ga4_daily_metrics`, `ga4_realtime_snapshots`; leave legacy `GA4Event` intact.
- **[NEW] `backend/app/routers/ga4.py`**, **[MODIFY] `backend/app/main.py`**,
  **[MODIFY] `backend/app/tasks.py`**, **[MODIFY] `backend/app/celery_app.py`** — nightly D-3..D-1
  aggregate templates, quality flags, alerting on stale `last_success`.
- **[NEW] `frontend/src/components/ingest/SourceGa4Card.tsx`** — sampled/thresholded badges.
- **[NEW] `backend/tests/test_ga4.py`** — quota, 403, `(other)`, rerun idempotency.

## Phase 3 — Ahrefs API v3 (requires paid tier + cost approval)

- **[NEW] `backend/app/services/ahrefs_client.py`** — bearer REST, endpoint/`select` allowlists,
  official SDK retries only, keyset pagination, unit headers parsed.
- **[NEW] `backend/app/models/ahrefs.py`** + **[NEW] `backend/alembic/versions/0016_ahrefs_api.py`** —
  `ahrefs_api_usage`, `ahrefs_rank_snapshots`, `ahrefs_refdomains`; extend
  `backlinks` / `top_pages` / `domain_metrics` / `keyword_estimates` with source, country,
  snapshot date and authority columns; no numeric `spam_score`.
- **[NEW] `backend/app/routers/ahrefs.py`**, **[MODIFY] `backend/app/main.py`**,
  **[MODIFY] `backend/app/tasks.py`**, **[MODIFY] `backend/app/celery_app.py`** — bounded daily
  batch analysis, weekly incremental backlinks, free Rank Tracker snapshots, fail-closed budget.
- **[NEW] `frontend/src/components/ingest/SourceAhrefsCard.tsx`** — "Data by Ahrefs" attribution.
- **[NEW] `backend/tests/test_ahrefs.py`** — 50-unit floor, cost math, cache accounting, pagination.

## Phase 4 — Answer the Public API beta (requires paid plan + PAT + written storage approval)

- **[NEW] `backend/app/services/atp_client.py`** — `httpx`, scoped PAT, async search→poll→report,
  tolerant parsing, no browser exposure.
- **[NEW] `backend/app/models/atp.py`** + **[NEW] `backend/alembic/versions/0017_atp_api.py`** —
  `atp_workspace`, `atp_parent_search`, `atp_provider_search`, `atp_report_snapshot`,
  `keyword_idea`, `keyword_idea_observation`.
- **[NEW] `backend/app/routers/atp.py`**, **[MODIFY] `backend/app/main.py`**,
  **[MODIFY] `backend/app/tasks.py`**, **[MODIFY] `backend/app/celery_app.py`** — chain with
  bounded polling, 24h dedupe, quota governor, kill switch.
- **[NEW] `frontend/src/components/ingest/SourceAtpCard.tsx`** — withheld-results warning.
- **[NEW] `backend/tests/test_atp.py`** — dedupe, rate limits, null volume, beta shape drift.

## Phase 5 — Ubersuggest MCP + CSV (requires owned account + written permission)

- **[NEW] `backend/app/services/mcp_client.py`** — generic OAuth DCR / Streamable HTTP JSON-RPC
  client over `httpx` (also reused by Visby).
- **[NEW] `backend/app/services/ubersuggest.py`** — live tool manifest snapshot, tool adapters,
  estimate labeling, CSV fallback parser.
- **[NEW] `backend/alembic/versions/0018_ubersuggest.py`** — provenance columns,
  `ingestion_jobs`, estimate-vs-measured views; backfill `metric_kind`.
- **[MODIFY] `backend/app/routers/ingest.py`** — admin CSV imports with existing SHA-256 dedupe.
- **[MODIFY] `backend/app/tasks.py`**, **[MODIFY] `backend/app/celery_app.py`** — one task per
  tool call, concurrency 1–2, quota ledger, fallback MCP→CSV→"stale".
- **[NEW] `frontend/src/components/ingest/SourceUbersuggestCard.tsx`** — estimates never as KPIs.
- **[NEW] `backend/tests/test_ubersuggest.py`** — tool errors, truncation, locale isolation.

## Phase 6 — Visby CSV + MCP + fusion (requires paid plan + written permission)

- **[NEW] `backend/app/services/visby_ingest.py`** — Prompt Visibility CSV parser, MCP snapshot
  normalizer, engine-role validation, prompt-set versioning.
- **[NEW] `backend/app/models/visby.py`** + **[NEW] `backend/alembic/versions/0019_visby.py`** —
  append-only project/prompt/observation/citation/benchmark/traffic tables; `visibility_fusion_daily`
  read-only view. Never write into `ai_overview_impressions`.
- **[MODIFY] `backend/app/routers/ingest.py`** — CSV + MCP snapshot upload endpoints.
- **[MODIFY] `backend/app/tasks.py`**, **[MODIFY] `backend/app/celery_app.py`** — weekly sync,
  permission gate, no 2FA/CAPTCHA bypass; optional browser downloader only after written consent.
- **[NEW] `frontend/src/components/ingest/SourceVisbyCard.tsx`** — source badges and sample sizes.
- **[NEW] `backend/tests/test_visby.py`** — hash idempotency, unknown engine, null-vs-zero,
  Perplexity as traffic-only.

## Approval gates before execution

1. Approve the beat service and the shared provenance foundation (Phase 0).
2. Supply/confirm GCP project, service account storage, exact GSC property strings and GA4 IDs.
3. Choose Ahrefs tier, unit caps and PAYG setting; confirm local mirroring is permitted.
4. Purchase ATP plan, create scoped PAT, obtain written storage/confirmation.
5. Nominate the Ubersuggest account and obtain written NP Digital permission.
6. Choose Visby plan/engines and obtain written Visby permission; approve or reject the browser phase.

Phases 1–2 can start as soon as gates 1–2 are cleared; remaining phases stay behind their gates.
