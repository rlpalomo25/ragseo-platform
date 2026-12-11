# Intel Pack Implementation Checklist

- [x] Add database migration and SQLAlchemy models
- [x] Add Doc 300 Intel Pack schemas and validation
- [x] Add Intel Pack generator, retries, fallback, and provenance
- [x] Connect Intel Pack generation to the analysis overseer
- [x] Add Intel Pack API endpoints
- [x] Add frontend types, hook, and accessible display
- [x] Add backend tests
- [x] Update architecture notes
- [x] Run backend and frontend verification

## Reporting / Visby follow-up

- [x] Trace prompt visibility, competitor, and citation reporting reads
- [x] Map official MCP snapshot evidence into the three previously empty modules
- [x] Support current `insights` and legacy `data.insights` payload shapes
- [x] Preserve partial evidence and null unavailable metrics
- [x] Add regression tests and visible partial-snapshot UI state
- [x] Run full backend and frontend verification

## Next-window action items

- [ ] Curate the 35 remaining Page Map `review_required` cases for run `4f6eb194-e70f-4698-be4f-e7a241b60719`
- [ ] Grant MMGG live GSC property/credential access and re-run Page Map sync
- [x] Implement Writer/Auditor orchestration from approved full plans
- [x] Add the conversational agent chat (router/writer/auditor profiles)
- [x] Verify chat live against Anthropic
- [ ] Verify the writer action live once an approved plan exists, then add per-user rate limiting
- [ ] Restore Anthropic reliability and rerun partial/fallback stages
- [ ] Fill unavailable Ubersuggest, keyword CTM/leads, Ahrefs, and AI-visibility evidence
- [x] Replace active ATP integration with approval-gated Serper.dev query intelligence
- [ ] Review and commit all accumulated uncommitted changes

See `HANDOFF_NEXT_WINDOW.md` for the complete continuation context.

## Writer/Auditor orchestration from approved full plans

- [x] Add `agent_jobs.source_plan_id` and migration `0031_job_source_plan`
- [x] Add `services/analysis/handoff.py` as the single approval gate and plan→agent translator
- [x] Add `POST …/execution-plans/{plan_id}/create-job` (writer role)
- [x] Skip the router for plan-origin jobs; write directly from the approved plan
- [x] Pass the approved plan to the writer and auditor on creation, revision, and retry
- [x] Enforce locked H1/meta title from the approved skeleton after writer generation
- [x] Re-check approval + payload equality at the writer boundary (direct agent runs too)
- [x] Refuse a second job while one is running or awaiting approval
- [x] Add "Start writer draft" UI on approved plans with a link to the job
- [x] Add backend tests for the gate, orchestration, revision/retry, and API
- [x] Update architecture notes and run backend/frontend verification

## Agent chat from the agents page

- [x] Add `chat_threads` / `chat_messages` and migration `0032_chat`
- [x] Add one chat service with router/writer/auditor profiles
- [x] Pass real conversation history and scope retrieval by brand
- [x] Enforce evidence-only answers with deterministic abstention and `[Doc N]` citations
- [x] Expose `context_status` so missing market/plan data is visible
- [x] Stream answers over SSE with a dedicated request session and Caddy flush
- [x] Let the writer propose a job from an approved plan, never execute it
- [x] Confirm actions through the existing `create_job_from_plan` gate and audit the result
- [x] Add backend tests for history, abstention, scoping, streaming, and actions
- [x] Add the accessible chat UI to `/agents`
- [x] Run backend and frontend verification

## Doc 153 Phase 2 — Full Execution Plan

- [x] Add Phase 2 full-plan schemas and openapi validation
- [x] Add `full_plan_validation_errors`, `full_plan_doctrine_provenance`, and `full_plan_generated_at`
- [x] Add migration `0030_full_execution_plan`
- [x] Add full-plan generator gated on `skeleton_approved` with no templated fallback
- [x] Verify locked skeleton fields, Payoff Law, FAQ sourcing, and consecutive narrative roles in Python
- [x] Strip unverifiable Docs 430-434 / Doc 113 references and record `doctrine_gaps`
- [x] Recompute the image budget deterministically and land successful plans in `pending_sot`
- [x] Add generate-full-plan and approve-full APIs
- [x] Add full-plan frontend types, hooks, detail rendering, and approve/reject actions
- [x] Add backend tests for validation, gate, generation, and approval
- [x] Update architecture notes
- [x] Run backend and frontend verification

## Router Decision follow-up

- [x] Add Router Decision migration and models
- [x] Add Doc 306 validation schema
- [x] Add Router Decision generator and fallback
- [x] Add Router Decision API
- [x] Move Intel Pack into a dedicated Analysis tab
- [x] Render Router Decision below Intel Pack
- [x] Add Router Decision tests

## Doc 304 Strategist

- [x] Add Strategic Directive schemas and validation
- [x] Add Strategic Directive models and migration
- [x] Add Strategist generator, fallback, provenance, and persistence
- [x] Connect Strategist generation to the analysis overseer
- [x] Add Strategic Directive API
- [x] Add frontend types, hook, and accessible display
- [x] Add Strategist tests
- [x] Update architecture notes
- [x] Run backend and frontend verification

## Doc 153 Execution Plan

- [x] Add Execution Plan schemas and validation
- [x] Add Execution Plan models and migration
- [x] Add Execution Planner generator, fallback, provenance, and persistence
- [x] Connect Execution Planner to the analysis overseer
- [x] Add Execution Plan API (GET + skeleton approval POST)
- [x] Add frontend types, hook, and accessible display
- [x] Add Execution Plan tests
- [x] Update architecture notes
- [x] Run backend and frontend verification

## Doc 153 Step 0 / Step 0B — Page Map and canonical URLs

- [x] Add `PageMapEntry` model, export, and migration `0029_page_map`
- [x] Add `canonical_url`, `page_map_status`, `page_map_match`, and `page_map_confirmed` to execution plans
- [x] Sync the Page Map from the real GSC page dimension (`search_console_dims`, `dim_type=page`)
- [x] Normalise and de-duplicate URLs; merge GSC metrics across exports
- [x] Match directive keywords to Page Map entries with `matched`, `new_page`, `cannibalization_risk`, and `review_required`
- [x] Validate canonical URLs (internal path, no host/query/fragment/whitespace, not root)
- [x] Inject Page Map matches into the Execution Planner prompt, fallback, and source snapshot
- [x] Validate router canonical URLs against the Page Map and mark cannibalization/review
- [x] Gate skeleton approval on Page Map confirmation for unresolved matches
- [x] Overlay live approval/Page Map state in the Execution Plan GET response
- [x] Add Page Map list/sync/create/patch APIs and run-level match API
- [x] Add backend tests for sync, matching, canonical validation, fallback, and approval gate
- [x] Add frontend Page Map status, canonical URL, and confirmation-before-approval UI
- [x] Ingest the real MMGG GSC export so `micromeshgutterguards.com` has page evidence (34 pages)
- [x] Treat curated `folds_in` topics as page ownership in the matcher
- [x] Resolve multi-domain keywords when exactly one domain's Page Map owns the topic
- [x] Curate brands, home anchors, page types, parent pillars, and folds-in on the live Page Map
- [x] Update architecture notes
- [x] Run backend and frontend verification
