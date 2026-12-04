# Next-window handoff — RAGSEO platform

## Current state

- All work remains intentionally **uncommitted**.
- Latest analysis run: `4f6eb194-e70f-4698-be4f-e7a241b60719`.
- Page Map, canonical validation, execution-plan skeleton gating, Intel Packs, Router Decision, Strategic Directive, and Execution Plan Phase 1 are implemented.
- MMGG GSC export was ingested successfully: 3,361 rows and 34 Page Map pages.

## Completed in the current window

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

- Backend: `499 passed, 1 warning`
- Frontend: `npx tsc --noEmit` passed
- Frontend: `npm run lint` passed
- Frontend: `npm run build` passed
- Docker backend/frontend rebuilt and restarted successfully.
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
3. Implement Doc 153 Phase 2 full-plan generation from `skeleton_approved` plans only.
4. Implement Writer/Auditor orchestration consuming only approved full plans.
5. Restore Anthropic reliability and rerun affected partial/fallback stages.
6. Fill unavailable evidence sources where possible: Ubersuggest, keyword-level CTM/leads, Ahrefs, and remaining AI-visibility evidence.
7. Review all uncommitted changes before committing.

## Important constraints

- Never invent missing metrics.
- Keep GA4 as domain-level evidence; do not attribute it to keywords.
- Preserve partial, fallback, and human-review states.
- Fallback brand routing must use `assigned-brand-review`, never a competitor name.
- Canonical proposals and unresolved Page Map matches require human approval.
- Keep all changes uncommitted unless explicitly instructed otherwise.

## Useful files

- Visby mapping: `backend/app/services/visby_modules.py`
- Visby tests: `backend/tests/test_visby_modules.py`
- Visby report UI: `frontend/src/components/reporting/visby/VisbyReport.tsx`
- Page Map service: `backend/app/services/analysis/page_map.py`
- Execution planner: `backend/app/services/analysis/execution_planner.py`
- Analysis API: `backend/app/routers/analysis.py`
- Checklist: `task.md`
- Architecture notes: `system_architecture.md`
