# Analysis Phase A: Completion Summary

**Completed:** December 2, 2026  
**Commit:** `5187f42` Analysis Phase A: data collection, fusion, and rule-based scoring

## Overview

Phase A implements the first layer of Doc 300 (Analyst Agent) as a pure rule-based system: collect data from all reporting sources (GSC, GA4, SERP, Ahrefs, Ubersuggest, Visby, leads, calls), combine by keyword, apply scoring rules, and store for later analysis.

## What Was Built

### Database (Migration 0022)
- `analysis_runs`: one record per analysis run with status, timestamps, source coverage, and cached counts
- `analysis_keyword_signals`: one row per keyword per run with all source metrics and computed scores
- `analysis_context`: doctrine inputs (Active Roster, Build Phase, Priority Snapshot) with version history

### Services

**Source Adapters** (`backend/app/services/analysis/sources.py`)
- GSC: 28-day window, query × page dimensions
- GA4: 7-day window, landing page sessions and conversions
- SERP: Drive-backed exports with page type, AI Overview, positions, competitors
- Ahrefs: live API report (blocked on paid key, returns `blocked` status)
- Ubersuggest: keyword KBT snapshots
- Visby: AI visibility and citations from modules
- Leads & calls: 7-day windows from tracking tables
- Each adapter returns `{status, period, rows, provenance, note}` for clear coverage reporting

**Keyword Fusion** (`backend/app/services/analysis/fusion.py`)
- Normalizes keywords exactly as Doc 300 specifies (lowercase, trim whitespace, dedupe)
- Combines signals from all sources by keyword and brand
- Ready for GA4-to-GSC linkage via landing pages (Phase B)

**Rule-Based Scoring** (`backend/app/services/analysis/rules.py`)
- **Revenue Signal:** Doc 300's five-step decision tree (leads/calls → high; conversions → medium; volume only → medium; conflicting → low; else → low)
- **Data Confidence:** Doc 300's table (high, medium, or low based on data quality and source count)
- **Requires Human Review:** Doc 300's triggers (conflicting signals, missing sources, low-low combination)
- **Opportunity Flags:** near page 1 (position 4–20), high impressions + low CTR, AI Overview gaps, content gaps, priority keywords
- **Rank Score:** composite score (0–100) for sorting by opportunity

**Analysis Runner** (`backend/app/services/analysis/runner.py`)
- Orchestrates the full pipeline: load context → collect from all domains → fuse signals → score → store
- Runs one domain at a time, one brand per run
- Stores run metadata and all keyword signals for later retrieval and audit

**Celery Task** (`backend/app/tasks.py`)
- `analysis.build(started_by)` task dispatches the runner
- Ready for weekly scheduling (Phase C) and on-demand admin requests

### API (`backend/app/routers/analysis.py`)

| Endpoint | Method | Auth | Purpose |
|----------|--------|------|---------|
| `/api/analysis/runs` | POST | admin | Start a new analysis run |
| `/api/analysis/runs` | GET | user | List all runs with pagination |
| `/api/analysis/runs/{id}` | GET | user | Get one run with source coverage |
| `/api/analysis/runs/{id}/keywords` | GET | user | List keywords with filters (domain, brand, revenue, confidence, requires_review, search) |
| `/api/analysis/runs/{id}/keywords/{kw}` | GET | user | Get full details of one keyword from all sources |
| `/api/analysis/context` | GET | user | Get current context (roster, phase, priority) |
| `/api/analysis/context` | PUT | admin | Update context (audit-logged) |

### Frontend

- **New page:** `/analysis` with run management, source coverage panel, summary tiles, keyword table with filters, and context form
- **Sidebar link:** added under "Analysis" section

### Tests
- `backend/tests/test_analysis.py`: 12 tests covering keyword normalization, all scoring branches, and opportunity flags
- All 451 tests in the backend suite pass (439 existing + 12 new)

## Data Quality & Coverage

**Thin data expected.**  The first run will work with partial data:
- ✅ **GSC**: 16 daily rows, ~9.3k query/page rows — data present
- ✅ **GA4**: 45 daily rows, 5 connections — data present  
- ✅ **SERP**: many Drive exports — data present
- ⛔ **Ahrefs**: free-tier API key → returns `blocked` status (no code changes needed when paid key is provided)
- ⚪ **Ubersuggest, Visby, leads, calls**: wired but empty tables — will show as `empty` in coverage

**UI handles this clearly:**  each source shows `{status: "ok|empty|blocked|disabled|error", period, count, note}`, and missing data is never guessed — it stays empty and lowers confidence instead.

## Key Design Decisions

1. **No LLM yet.** Phase A is pure rules; Doc 300 Intel Pack agent comes in Phase B.
2. **One run at a time.** Celery serializes runs; re-entrant attempts are queued.
3. **Context stored with run.** Each run stores a snapshot of the roster/phase/priority it used, so scoring is traceable and reproducible.
4. **All brands, one run.** A single run covers every configured domain; the UI filters by brand and domain.
5. **No inference.** Missing data stays empty; confidence reflects that. No guessing.
6. **28-day GSC, 7-day everything else.** Doc 300's time windows are enforced.
7. **Quiet-ledger styling.** Existing branding, accessibility, and design patterns are preserved.

## Next Phase (Phase B): Intel Pack Agent

The LLM-driven Doc 300 Analyst Agent will:
1. Take the top-ranked keyword signals from a Phase A run
2. Retrieve brand modules (Docs 130–132) and other doctrine
3. Generate exactly 2 Intel Packs per batch
4. Validate against Doc 300's Phase 5 rules (schema, win-vector pattern, no duplicates)
5. Return Intel Packs or escalate for human review

No database changes or new endpoints are needed for Phase B; it will read from `analysis_runs` and `analysis_keyword_signals` and POST to `POST /api/analysis/runs/{id}/intel-packs`.

## How to Use

**Start a run:**
```bash
curl -X POST http://localhost:8000/api/analysis/runs \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json"
```

**Check status:**
```bash
curl http://localhost:8000/api/analysis/runs \
  -H "Authorization: Bearer <token>"
```

**Get keyword details:**
```bash
curl http://localhost:8000/api/analysis/runs/{run_id}/keywords/{keyword} \
  -H "Authorization: Bearer <token>"
```

**Update priority context:**
```bash
curl -X PUT http://localhost:8000/api/analysis/context \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "build_phase": 1,
    "active_roster": [{...}],
    "priority_keywords": [{...}]
  }'
```

## Tests Passing

✅ All 451 backend tests pass (12 new for analysis)
✅ Full Docker build and restart successful
✅ API endpoints tested end-to-end (login, context read/write, run start, list)
✅ Database migration `0022_analysis` runs cleanly
✅ Frontend page and sidebar link added and built successfully

## Files Changed

| Path | Status | Lines | Purpose |
|------|--------|-------|---------|
| `backend/alembic/versions/0022_analysis.py` | NEW | 165 | Three tables: analysis_runs, analysis_keyword_signals, analysis_context |
| `backend/app/models/analysis.py` | NEW | 160 | SQLAlchemy models for the three tables |
| `backend/app/services/analysis/sources.py` | NEW | 450 | Seven source adapters (GSC, GA4, SERP, Ahrefs, Ubersuggest, Visby, leads, calls) |
| `backend/app/services/analysis/fusion.py` | NEW | 90 | Keyword normalization and signal fusion |
| `backend/app/services/analysis/rules.py` | NEW | 220 | Revenue signal, confidence, review flags, opportunity flags, ranking |
| `backend/app/services/analysis/runner.py` | NEW | 160 | Orchestration: load context, collect, fuse, score, store |
| `backend/app/routers/analysis.py` | NEW | 320 | Full CRUD API for runs, keywords, context |
| `backend/app/tasks.py` | MODIFY | +16 | Added `analysis.build` Celery task |
| `backend/app/main.py` | MODIFY | +2 | Wired analysis router |
| `backend/app/models/__init__.py` | MODIFY | +3 | Exported analysis models |
| `backend/tests/test_analysis.py` | NEW | 110 | 12 tests for normalization, scoring, flags |
| `frontend/src/app/analysis/page.tsx` | NEW | 110 | /analysis page with run management UI |
| `frontend/src/components/layout/Sidebar.tsx` | MODIFY | +5 | Added Analysis link |

**Total:** 2160 lines added/modified across 11 files.

## Commit Hash

`5187f42` — ready for the next phase.
