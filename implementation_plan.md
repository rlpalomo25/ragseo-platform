# Replace ATP with Serper.dev

## Scope

Replace the AnswerThePublic integration with Serper.dev for Google SERP,
People Also Ask, related-search, and answer-source retrieval. The Serper API
key will be supplied through an untracked environment variable and will never
be committed or exposed to the frontend.

Existing ATP database tables and historical rows will remain for migration
safety, but ATP runtime routes, tasks, settings, UI, and scheduled work will be
removed or replaced. No destructive migration will drop historical tables.

## Files

### [NEW]

- `backend/app/services/serper_client.py` — authenticated Serper HTTP client,
  typed error handling, timeout, and response normalization.
- `backend/app/services/serper_sync.py` — dedupe, source-run/provenance writes,
  quota/lock handling, and normalized query-intelligence persistence.
- `backend/app/routers/serper.py` — admin status, queue/search, and report
  retrieval endpoints.
- `backend/alembic/versions/0035_serper_query_intelligence.py` — normalized
  Serper query/question/source snapshot tables and migration.
- `backend/tests/test_serper.py` — client, normalization, approval gate,
  dedupe, error, and API tests.
- `frontend/src/components/ingest/SourceSerperCard.tsx` — accessible Serper
  configuration/status and search queue controls.
- `frontend/src/components/reporting/serper/SerperReport.tsx` — accessible
  query-intelligence report with provider, locale, timestamp, question,
  answer excerpt, and source URL provenance.
- `frontend/src/lib/hooks/useSerper.ts` — status, queue, list, and detail API
  hooks.
- `frontend/src/types/serper.ts` — frontend response types.

### [MODIFY]

- `backend/app/config.py` — add `serper_enabled`, `serper_api_key`,
  `serper_storage_approved`, endpoint, timeout, rate, and budget settings;
  remove active ATP settings.
- `backend/app/main.py` — replace ATP router registration with Serper.
- `backend/app/celery_app.py` — replace ATP scheduled task with Serper task.
- `backend/app/tasks.py` — replace ATP task functions with Serper jobs.
- `backend/app/services/settings_service.py` — replace ATP labels and approval
  flags with Serper.
- `docker-compose.yml` — pass `SERPER_*` environment variables without
  embedding the key.
- `frontend/src/app/ingest/page.tsx` — replace ATP ingest card with Serper.
- `frontend/src/app/reporting/serper/page.tsx` — add Serper reporting route.
- `frontend/src/components/layout/Sidebar.tsx` — replace ATP/legacy labels with
  Serper.
- `frontend/src/lib/hooks/useVendorSources.ts` — add or replace source hooks.
- `frontend/src/types/ingest.ts` — add normalized Serper types.
- `system_architecture.md` — document Serper boundaries, provenance, pricing
  semantics, and the retained legacy ATP data.
- `.env.example` and `.env.production.example` — document variable names only,
  never the supplied secret.

### [DELETE or retire]

- `backend/app/routers/atp.py`
- `backend/app/services/atp_client.py`
- `backend/app/services/atp_sync.py`
- `frontend/src/components/ingest/SourceAtpCard.tsx`
- ATP-only scheduled task definitions
- ATP frontend routes and labels

The ATP ORM models, migration `0017_atp_api`, and historical database tables
will be retained but marked legacy unless tests show they are unused and a
separate cleanup migration is explicitly approved.

## Security

- Put the supplied key in local/VPS environment configuration as
  `SERPER_API_KEY`; do not write it to a tracked file, source code, tests, or
  frontend bundle.
- Rotate the key after initial deployment because it was shared in chat.
- Enforce enabled + written approval gates before any paid request.
- Keep raw vendor payloads backend-only and access-controlled.

## Verification

- Backend targeted Serper tests and full pytest suite.
- Ruff check/format.
- Frontend TypeScript, lint, build.
- Accessibility review for new form/table/report components.
- Local smoke test with a mocked Serper response.
- Production smoke test only after explicit deployment approval.
