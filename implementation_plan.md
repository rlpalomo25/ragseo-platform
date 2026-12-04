# Intel Pack Pipeline Implementation Plan

## Objective

Add a complete Intel Pack stage below Analysis:

```text
Analysis run
  → validated evidence and doctrine
  → exactly two Doc 300 Intel Packs
  → persisted batch and pack records
  → API retrieval
  → accessible frontend display
  → future Router handoff
```

The implementation must follow Doc 300 v14.2:

- Output exactly two Intel Pack objects in priority order.
- Use the batch wrapper fields: `batch_id`, `batch_priority`, `schema_version`, `created_date`, and `intel_packs`.
- Validate every required Intel Pack field and constraint.
- Preserve source and doctrine provenance.
- Never invent missing metrics; missing evidence remains explicit and triggers review.

## Files to change

### [NEW] `backend/alembic/versions/0025_intel_packs.py`

Create the database schema for:

- `intel_pack_batches`
  - UUID, analysis run reference, batch ID, priority, schema version, creation date
  - status (`generated`, `partial`, `rejected`, `approved`)
  - validation errors
  - source coverage snapshot
  - doctrine provenance snapshot
  - raw validated JSON wrapper
  - timestamps
- `intel_packs`
  - UUID, batch reference, unique Intel Pack ID
  - all Doc 300 Intel Pack fields
  - source evidence snapshot
  - doctrine provenance snapshot
  - priority position
  - validation/review state

Add uniqueness constraints for batch IDs and Intel Pack IDs and a foreign key from each batch to its analysis run.

### [MODIFY] `backend/app/models/analysis.py`

Add SQLAlchemy models and relationships for Intel Pack batches and Intel Packs. Keep the existing analysis signal models unchanged except for relationships needed to identify the source run.

### [MODIFY] `backend/app/models/__init__.py`

Export the new models.

### [NEW] `backend/app/schemas/intel_pack.py`

Add Pydantic schemas implementing the Doc 300 contract:

- `IntelPack`
- `IntelPackBatch`
- `IntelPackBatchResponse`
- validation error and provenance structures

Enforce:

- exactly two items
- required enums
- ID formats
- lowercase trimmed keywords
- date formats
- sentence-length constraints
- `search_volume` format
- review rule for low-confidence/high-revenue or unclear signals

### [NEW] `backend/app/services/analysis/intel_pack.py`

Implement the generator and validator:

1. Load the completed analysis run and its keyword signals.
2. Select the two highest-priority eligible keywords using Doc 300 evidence rules.
3. Build the evidence packet without attributing domain-level GA4 data to keywords.
4. Load doctrine provenance for Docs 300, 111, 210, 150, and 306.
5. Call the Analyst LLM for the two official Intel Packs.
6. Parse and validate the batch wrapper.
7. Retry invalid output with validation feedback.
8. Use a deterministic fallback only when the LLM is unavailable, marking the batch `partial` and requiring review.
9. Store only validated output.
10. Preserve the raw validated wrapper, evidence snapshot, and provenance.

The service must reject the batch rather than invent values when the run has no eligible keyword evidence.

### [MODIFY] `backend/app/services/analysis/overseer.py`

After keyword signals and the executive summary are stored:

- invoke the Intel Pack generator
- attach the resulting batch status to the analysis run
- keep analysis completion independent from Intel Pack failure
- record clear failure/retry/fallback information in the run summary

### [MODIFY] `backend/app/routers/analysis.py`

Add authenticated endpoints:

- `GET /analysis/runs/{run_id}/intel-pack`
- `GET /analysis/runs/{run_id}/intel-pack/validation`

Return batch metadata, status, provenance, validation messages, and the two ordered packs. Do not expose raw credentials or unrestricted source payloads.

### [MODIFY] `frontend/src/types/analysis.ts`

Add TypeScript types matching the Intel Pack API contract, including batch status, validation errors, provenance, and all Doc 300 fields.

### [MODIFY] `frontend/src/lib/hooks/useAnalysis.ts`

Add `useIntelPack(runId)` with non-focus revalidation behavior consistent with the Analyst report hook.

### [NEW] `frontend/src/components/analysis/AnalysisIntelPack.tsx`

Add an accessible Intel Pack section directly below the Analyst report:

- heading: `Intel Pack`
- status badge: complete, partial, rejected, or unavailable
- batch priority and schema version
- doctrine/source provenance summary
- two ordered pack panels
- readable evidence, win vector, pillar alignment, competitive gap, revenue justification, and brand deployment recommendation
- explicit human-review warning
- clear explanation when fewer than two validated packs are available

Use semantic headings, lists, definition lists, visible labels, keyboard-safe controls, and no colour-only status communication.

### [MODIFY] `frontend/src/components/analysis/AnalysisReport.tsx`

Render `AnalysisIntelPack` immediately below `AnalystSummaryPanel` on the Overview tab.

### [NEW] `backend/tests/test_intel_pack.py`

Test:

- valid two-pack batch acceptance
- rejection of one-pack and three-pack batches
- enum, ID, date, sentence, and search-volume validation
- review flag enforcement
- deterministic fallback behavior
- missing evidence handling
- provenance preservation
- API response shape

### [MODIFY] `system_architecture.md`

Document the Intel Pack stage, storage contract, validation boundary, fallback behavior, and future Router handoff.

## Verification plan

1. Apply migration with the backend entrypoint.
2. Run backend Intel Pack tests.
3. Run the existing analysis test suite.
4. Run frontend TypeScript and lint checks.
5. Rebuild the backend and frontend containers.
6. Run an analysis against the latest completed run.
7. Verify exactly two stored packs or an explicit rejected/partial state.
8. Verify the Overview page renders the Intel Pack section below the Analyst report.
9. Confirm the API exposes doctrine provenance and no secrets.

## Explicit non-goals for this implementation

- Do not implement the Router handoff yet.
- Do not implement the Strategist or Execution Plan stages yet.
- Do not attribute GA4 domain totals to individual keywords.
- Do not fabricate Ubersuggest, CTM, lead, or call data.
- Do not silently convert fallback output into a complete AI-generated Intel Pack.

## Doc 304 Strategist implementation (next approved phase)

### Scope

Implement the Strategist handoff after the latest validated Doc 306 Router Decision batch.
The stage will create exactly one persisted Strategic Directive per routed keyword, preserve
source/doctrine provenance, and visibly expose partial/fallback/review-required states inside
the selected Analysis Run. It will not yet create executable content plans or call Writer.

### Files

- **[NEW]** `backend/app/schemas/strategic_directive.py`
  - Strict Doc 304 output schema for directive batches and individual directives.
  - Validate router identity, keyword normalization, directive type, priority, objectives,
    evidence constraints, handoff, confidence, and human-review flags.
- **[MODIFY]** `backend/app/models/analysis.py`
  - Add `StrategicDirectiveBatch` and `StrategicDirective` persistence models linked to the
    Router Decision batch/decisions and Analysis Run.
- **[MODIFY]** `backend/app/models/__init__.py`
  - Export the new analysis models.
- **[NEW]** `backend/alembic/versions/0027_strategic_directives.py`
  - Add the two directive tables and foreign keys; preserve a single Alembic head.
- **[NEW]** `backend/app/services/analysis/strategist.py`
  - Load Docs 304/306/300/111, build a grounded handoff from Router Decisions, call the LLM
    when available, validate its JSON, and persist provenance/source snapshots.
  - Provide deterministic fallback directives that never invent metrics, Page Map matches,
    competitors, or approvals; fallback output remains `partial` and review-required.
- **[MODIFY]** `backend/app/services/analysis/overseer.py`
  - Invoke Strategist only after a validated Router Decision batch and include its status in
    the run summary without turning unavailable stages into success.
- **MODIFY** `backend/app/routers/analysis.py`
  - Add `GET /runs/{run_id}/strategic-directives` with batch status, directives, validation
    errors, and provenance.
- **[NEW]** `backend/tests/test_strategist.py`
  - Cover valid handoff, fallback/no-key behavior, validation failure, provenance,
    router/directive linkage, and no fabricated evidence.
- **[MODIFY]** `frontend/src/types/analysis.ts`
  - Add the Strategic Directive response types.
- **[MODIFY]** `frontend/src/lib/hooks/useAnalysis.ts`
  - Add the Strategist fetch hook.
- **[NEW]** `frontend/src/components/analysis/AnalysisStrategicDirectives.tsx`
  - Render Doc 304 status, directives, evidence boundaries, handoff, confidence, and
    review warnings with semantic headings and accessible status text.
- **[MODIFY]** `frontend/src/components/analysis/AnalysisReport.tsx`
  - Render the Strategist section after Router Decision within the selected run.
- **[MODIFY]** `frontend/src/components/layout/Sidebar.tsx`
  - Point the existing Strategist navigation entry to the in-run anchor if present.
- **[MODIFY]** `system_architecture.md`
  - Document the Doc 304 storage contract, fallback boundary, provenance, and handoff.
- **[NEW]** `frontend/design/strategist-palette.json` (only if new colours are introduced)
  - Contrast-test any new colour pairs; reuse semantic tokens whenever possible.

### Verification

1. Run the targeted Strategist and existing analysis backend tests.
2. Apply/verify migration `0027` and confirm Alembic has one head.
3. Run frontend type-check, lint, and production build.
4. Run the Intopia contrast script if the UI adds colours.
5. Verify a run with unavailable Anthropic output persists visible partial directives with
   review flags and provenance, and never assigns unsupported evidence.
