# Next-window handoff — RAGSEO platform

## Current state

- All work remains intentionally **uncommitted**.
- Latest analysis run: `4f6eb194-e70f-4698-be4f-e7a241b60719`.
- Page Map, canonical validation, execution-plan skeleton gating, Intel Packs, Router Decision, Strategic Directive, Doc 153 Phase 1 skeleton, Doc 153 Phase 2 full plan, writer/auditor handoff from approved full plans, and the conversational agent chat are implemented.
- MMGG GSC export was ingested successfully: 3,361 rows and 34 Page Map pages.

## Completed in the current window

### Conversational agent chat (router / writer / auditor)

- Added `chat_threads` / `chat_messages` and migration `0032_chat` (applied live).
- Added `services/agents/chat.py`: one shared service with three profiles. Chat is
  read-only advisory; it never approves plans or mutates data.
- Every turn retrieves doctrine fresh, passes real history, and uses the last three user
  turns as the retrieval query. Brand-scoped threads exclude other brands' playbooks and
  structure docs.
- Answers are evidence-only: zero retrieved/loaded doctrine returns a deterministic
  abstention without calling the LLM; otherwise the prompt requires `[Doc N]` citations.
  `context_status` exposes missing market/learning/plan data to the UI.
- The writer may **propose** a job from an approved plan via a stripped
  `===RAGSEO_ACTION===` block. `POST …/confirm-action` validates the stored proposal and
  calls the existing `create_job_from_plan` gate; the plan id never comes from the client.
  The created job is linked on the message and audited (`chat.create_writer_job`).
- Added SSE streaming (`token`, `done`, `error`) with a dedicated session, and
  `flush_interval -1` in the Caddy `/api/*` proxy so answers stream correctly.
- Fixed a `celery-beat` crash-loop: its entrypoint runs `alembic upgrade head` but the
  container did not mount `backend/alembic`, so it could not find `0032_chat`. Beat now
  mounts the live migrations directory like the worker does.
- Added the accessible chat panel to `/agents` (agent/brand selectors, saved chats,
  citations, source/context status, action confirmation card, `aria-live` status).
- Added `tests/test_chat.py` (16 tests) covering history, abstention, brand scoping,
  streaming, proposal/confirm, tamper resistance, duplicates, and the API.

### Writer/Auditor orchestration from approved full plans

- Added `agent_jobs.source_plan_id` and migration `0031_job_source_plan` (applied live).
- Added `services/analysis/handoff.py`: the single gate requiring both
  `plan_status == "approved"` and `human_approval_status == "approved"`, plus
  `full_plan_payload` re-validation on every handoff.
- Added `POST /runs/{run_id}/execution-plans/{plan_id}/create-job` (writer/admin).
- Plan-origin jobs start at the writer and skip the router; the approved plan fixes brand,
  page type, keyword, and structure, so re-routing could override human approval.
- The writer receives the binding plan JSON plus skeleton locked H1/meta title; after
  generation it overwrites `title`/`meta_title` from those locked fields.
- The writer also re-checks the plan at the agent boundary, so the direct
  `POST /api/agents/run` route cannot bypass approval or submit a forged payload.
- The auditor receives the same plan and audits H1/H2 order, meta, canonical URL, CTAs,
  narrative roles, prohibited moves, honesty constraints, execution targets, entities,
  internal links, and FAQ questions against it.
- Audit-failure revisions and `retry_job` keep the plan; retry validates eligibility
  before changing job state.
- Added the approved-plan "Start writer draft" UI with a link to `/jobs/{id}`.
- Added `tests/test_plan_handoff.py` (13 tests) covering the gate, orchestration,
  revision/retry, writer locked fields, forged payloads, and the API.

### Doc 153 Phase 2 — full execution plan

- Added `backend/app/services/analysis/full_plan.py`: per-plan generation only from
  `skeleton_approved`, locked-field verification in Python, no templated fallback.
- Added migration `0030_full_execution_plan` (applied to the live database) and the
  full-plan validation/provenance/generated-at tracking columns.
- Added `POST …/generate-full-plan` and `POST …/approve-full` APIs. Successful plans land
  in `pending_sot`; rejection returns them to `skeleton_approved` for regeneration.
- Unverifiable Docs 430-434 / Doc 113 references are stripped and recorded in
  `doctrine_gaps`; image budget is recomputed deterministically.
- Added full-plan frontend types, hooks, detail rendering, and generate/approve/reject UI.
- Added 26 backend tests covering schema validation, gate rules, drift checks, generation,
  and the approval cycle.


### Reporting / Visby fix

The reporting issue was traced to `backend/app/services/visby_modules.py`:

- Prompt visibility, competitors, and citations only read normalized CSV tables.
- The database already contained official Visby MCP snapshot exports, but those modules ignored snapshot evidence.
- Snapshot payloads existed in both `raw_payload["insights"]` and legacy `raw_payload["data"]["insights"]` shapes.

Implemented:

- Derive partial prompt-visibility rows from `CITATION_CONTENT_GAP.gaps[].affectedPrompts`.
- Derive competitor rows from unique `citedDomain` values in citation gaps.
- Derive citation rows from citation-gap URLs and `UNLIST_REASONS_ANALYSIS.citations`.
- Preserve provenance as `source_kind=mcp_summary_insights`.
- Preserve missing CSV-only metrics as `NULL`; never invent zeroes.
- Add a visible “Partial snapshot” notice in the Visby UI.
- Add regression coverage for all three modules and legacy payload shape.
- Update `system_architecture.md`.

## Verification completed

- Backend: `554 passed, 1 warning` (includes 16 chat tests).
- Frontend: `npx tsc --noEmit` passed
- Frontend: `npm run lint` passed
- Frontend: `npm run build` passed
- Migrations `0031_job_source_plan` and `0032_chat` applied to the live database.
- Chat live smoke test: a real Anthropic stream produced a `[Doc 100]` answer with
  citations `100`, `130`, `316`, persisted the assistant message
  (`claude-sonnet-4-6`), and streamed 74 SSE frames. The test thread was deleted.
- The live database has **0 approved plans**, so the writer action path is verified by
  tests only until a plan reaches `approved` / `approved`.
- Docker backend/frontend rebuilt and restarted successfully.
- `celery-beat` fixed (alembic mount) and confirmed running.
- Live database now returns non-empty prompt visibility, competitors, and citations for:
  - `mastershield.com`
  - `micromeshgutterguards.com`
- `kleangutter.com` has no current Visby snapshot evidence.

## Remaining action items

1. Human-curate the remaining Page Map review cases for the latest run:
   - 3 multi-owner conflicts: `aegis 5x`, `gutter cleaning`, `gutter guard installation`.
   - 32 no-owner-across-domains cases.
2. Grant MMGG live GSC credential/property access:
   - Add `https://micromeshgutterguards.com/` to `GSC_PROPERTIES`.
   - Create/enable its `GscProperty`.
   - Until then, continue weekly export ingest and Page Map sync.
3. Restore Anthropic reliability and rerun affected partial/fallback stages.
4. Fill unavailable evidence sources where possible: Ubersuggest, keyword-level CTM/leads, Ahrefs, and remaining AI-visibility evidence.
5. Implement Doc 354/SOT so `faq_section` can carry QA'd answers instead of question + direction.
6. Chat is verified live against Anthropic. Once an approved plan exists, exercise the
   writer action end to end, then add per-user rate limiting.
7. Review all uncommitted changes before committing.

## Important constraints

- Never invent missing metrics.
- Keep GA4 as domain-level evidence; do not attribute it to keywords.
- Preserve partial, fallback, and human-review states.
- Fallback brand routing must use `assigned-brand-review`, never a competitor name.
- Canonical proposals and unresolved Page Map matches require human approval.
- Only an `approved` full plan may start a writer job; never re-route a plan-origin job.
- A plan may have only one running/awaiting job; a new job may start after approve/fail/cancel.
- Chat is read-only. The writer may only *propose* a job from an approved plan; the
  user must confirm, and the confirm route re-reads the plan id from the stored proposal.
- Keep all changes uncommitted unless explicitly instructed otherwise.

## Useful files

- Visby mapping: `backend/app/services/visby_modules.py`
- Visby tests: `backend/tests/test_visby_modules.py`
- Visby report UI: `frontend/src/components/reporting/visby/VisbyReport.tsx`
- Page Map service: `backend/app/services/analysis/page_map.py`
- Execution planner: `backend/app/services/analysis/execution_planner.py`
- Full-plan generator: `backend/app/services/analysis/full_plan.py`
- Full-plan tests: `backend/tests/test_full_execution_plan.py`
- Writer handoff gate: `backend/app/services/analysis/handoff.py`
- Handoff tests: `backend/tests/test_plan_handoff.py`
- Analysis API: `backend/app/routers/analysis.py`
- Chat service: `backend/app/services/agents/chat.py`
- Chat router: `backend/app/routers/chat.py`
- Chat models: `backend/app/models/chat.py`
- Chat tests: `backend/tests/test_chat.py`
- Chat UI: `frontend/src/components/chat/ChatPanel.tsx`
- Checklist: `task.md`
- Architecture notes: `system_architecture.md`
