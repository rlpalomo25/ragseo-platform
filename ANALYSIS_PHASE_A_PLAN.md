# Analysis Phase A: Implementation Plan

**Scope:** Collect data from all reporting sources, combine by keyword, apply rule-based scoring (Doc 300).

**Files to Touch:**

## [NEW] Database Migration (0022_analysis)
- `backend/alembic/versions/0022_analysis.py`
  - Three tables: `analysis_runs`, `analysis_keyword_signals`, `analysis_context`
  - Tracks run metadata, source coverage, keyword signals, and doctrine context

## [NEW] Models
- `backend/app/models/analysis.py`
  - `AnalysisRun`, `AnalysisKeywordSignal`, `AnalysisContext`
  - Enum for `SourceStatus` and `RevenueSignal`

## [NEW] Source Adapters
- `backend/app/services/analysis/__init__.py` (package marker)
- `backend/app/services/analysis/sources.py` (seven adapters: GSC, GA4, SERP, Ahrefs, Ubersuggest, Visby, leads/calls)
  - Each returns `{status, period, rows, provenance, note}`
  - Reuses existing report services

## [NEW] Keyword Fusion
- `backend/app/services/analysis/fusion.py`
  - Normalise keywords
  - Combine signals by brand and keyword
  - Link GA4 conversions to GSC queries via landing pages

## [NEW] Rule-based Scoring
- `backend/app/services/analysis/rules.py`
  - Revenue signal decision tree (Doc 300)
  - Data confidence table (Doc 300)
  - Opportunity flags
  - Requires human review checks
  - Keyword ranking

## [NEW] Analysis Runner
- `backend/app/services/analysis/runner.py`
  - Orchestrates: collect → combine → score
  - Stores run with all keyword signals

## [NEW] Celery Task
- `backend/app/tasks.py` [MODIFY]
  - Add `analysis.build` task (or extend existing)

## [NEW] API Router
- `backend/app/routers/analysis.py`
  - `POST /api/analysis/runs` (admin)
  - `GET /api/analysis/runs`
  - `GET /api/analysis/runs/{id}`
  - `GET /api/analysis/runs/{id}/keywords` (filterable)
  - `GET /api/analysis/runs/{id}/keywords/{kw}`
  - `GET /api/analysis/context`, `PUT /api/analysis/context` (admin)

## [MODIFY] Main Router Wiring
- `backend/app/main.py`
  - Add `routers.analysis` to app

## [NEW] Tests
- `backend/tests/test_analysis_*.py` (8 files for each subsystem)

## [NEW] Frontend Page
- `frontend/src/app/analysis/page.tsx`
  - Layout, data fetching, error boundary

## [NEW] Frontend Components
- `frontend/src/components/analysis/`
  - `AnalysisRunHeader.tsx` (run picker, status, Run button)
  - `SourceCoveragePanel.tsx` (each source status chip)
  - `SummaryTiles.tsx` (keyword counts, high-revenue, near-page-1, review flags)
  - `KeywordTable.tsx` (filterable, sortable, searchable)
  - `KeywordDetailPanel.tsx` (per-source evidence)
  - `ContextForm.tsx` (admin: roster, phase, priority)

## [NEW] Frontend Hooks & Types
- `frontend/src/lib/hooks/useAnalysis.ts`
- `frontend/src/lib/hooks/useAnalysisContext.ts`
- `frontend/src/types/analysis.ts`

## [NEW] Routes
- Sidebar: add `/analysis` link to Reporting section

## Execution Order

1. Create migration `0022_analysis`
2. Create models in `analysis.py`
3. Create source adapters in `sources.py` (one at a time, test each)
4. Create fusion logic in `fusion.py`
5. Create scoring rules in `rules.py`
6. Create runner orchestration
7. Create Celery task
8. Create API router and wire `main.py`
9. Create all tests (run suite to ensure Phase A passes)
10. Create frontend: page, components, hooks, types
11. Add Sidebar link
12. Rebuild both images, verify end-to-end, commit

---

## Key Decisions

- **Data windows:** GSC 28 days, everything else 7 days (Doc 300).
- **Keyword normalization:** lowercase, trim, dedupe exactly as Doc 300 specifies.
- **No guessing:** missing data stays empty; confidence reflects that.
- **Roster exclusion:** keywords already on Active Roster (from Doc 111) are skipped.
- **One run at a time:** Celery serializes runs; re-entrant attempts are queued.
- **Thin data expected:** UI shows coverage clearly (GSC ✅, GA4 ✅, SERP ✅, Ahrefs ⛔ blocked, rest ⚪ empty).
- **No LLM in Phase A:** scoring is pure rules; Intel Packs come in Phase B.
