"""Analysis phase API: runs, keywords, and context management."""

import csv
import io
import logging
from collections import Counter
from datetime import datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session as DBSession

from app.database import get_db
from app.dependencies import get_current_user, require_admin, require_writer
from app.models import (
    AnalysisContext,
    AnalysisKeywordSignal,
    AnalysisRun,
    ExecutionPlanBatch,
    ExecutionPlanItem,
    IntelPackBatch,
    PageMapEntry,
    RouterDecisionBatch,
    StrategicDirectiveBatch,
)
from app.models.user import User
from app.schemas.page_map import (
    PageMapEntryCreate,
    PageMapEntryOut,
    PageMapEntryPatch,
    PageMapListResponse,
    PageMapMatchResponse,
    PageMapSyncResult,
)
from app.services.analysis.full_plan import FullPlanGateError, check_full_plan_gate
from app.services.analysis.handoff import PlanHandoffError
from app.services.analysis.metrics import coverage_period, source_periods, weighted_avg_position
from app.services.analysis.page_map import (
    match_keywords,
    sync_page_map,
    update_entry,
    upsert_entry,
)
from app.services.analysis.page_map import (
    normalise_keyword as normalise_page_map_keyword,
)
from app.services.orchestrator import create_job_from_plan
from app.tasks import analysis_build, full_plan_generate

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analysis", tags=["analysis"])


# ===== Runs =====


@router.post("/runs")
def create_analysis_run(
    db: DBSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Start a new analysis run (admin only).

    Dispatches the analysis.build Celery task.
    """
    from app.services.analysis.overseer import active_run

    running = active_run(db)
    if running is not None:
        raise HTTPException(
            status_code=409,
            detail=f"An analysis run is already in progress (started {running.started_at.isoformat()}).",
        )
    logger.info(f"Analysis run requested by admin {admin.username}")

    # Dispatch the Celery task
    task = analysis_build.delay(started_by=admin.username)

    return {
        "task_id": task.id,
        "status": "queued",
        "message": "Analysis run queued for processing",
    }


@router.get("/runs")
def list_analysis_runs(
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> dict:
    """List analysis runs (signed-in users)."""
    runs = db.query(AnalysisRun).order_by(desc(AnalysisRun.started_at)).limit(limit).offset(offset).all()
    total = db.query(AnalysisRun).count()

    return {
        "runs": [
            {
                "id": str(run.id),
                "status": run.status,
                "started_at": run.started_at.isoformat() if run.started_at else None,
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
                "started_by": run.started_by,
                "summary": run.summary,
                "keyword_count": run.keyword_count,
                "high_revenue_count": run.high_revenue_count,
                "near_page1_count": run.near_page1_count,
                "requires_review_count": run.requires_review_count,
            }
            for run in runs
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/runs/{run_id}")
def get_analysis_run(
    run_id: UUID,
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Get details of one analysis run (signed-in users)."""
    run = db.query(AnalysisRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    return {
        "id": str(run.id),
        "status": run.status,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "started_by": run.started_by,
        "summary": run.summary,
        "error_message": run.error_message,
        "source_coverage": run.source_coverage,
        "context_snapshot_id": str(run.context_snapshot_id) if run.context_snapshot_id else None,
        "keyword_count": run.keyword_count,
        "high_revenue_count": run.high_revenue_count,
        "near_page1_count": run.near_page1_count,
        "requires_review_count": run.requires_review_count,
        "analyst_summary": run.analyst_summary,
        "analyst_top_actions": run.analyst_top_actions,
    }


# ===== Stats =====


@router.get("/runs/{run_id}/stats")
def get_run_stats(
    run_id: UUID,
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Aggregate statistics for a run, used by dashboard charts."""
    run = db.query(AnalysisRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    keywords = db.query(AnalysisKeywordSignal).filter_by(run_id=run_id).all()

    # Revenue distribution
    revenue_distribution: dict[str, int] = Counter()
    confidence_distribution: dict[str, int] = Counter()
    flag_counts: dict[str, int] = Counter()
    domain_map: dict[str, dict] = {}

    total_impressions = 0
    total_clicks = 0

    source_checks = {
        "gsc": False,
        "ga4": False,
        "serp": False,
        "ahrefs": False,
        "ubersuggest": False,
        "dataforseo": False,
        "visby": False,
        "leads": False,
        "calls": False,
    }
    source_statuses: dict[str, str] = {}
    domain_measurements: list[dict] = []
    for coverage_key, coverage in (run.source_coverage or {}).items():
        source_name = coverage_key.split(":", 1)[0]
        domain = coverage_key.split(":", 1)[1] if ":" in coverage_key else ""
        status = coverage.get("status", "empty")
        current_status = source_statuses.get(source_name)
        if current_status == "ok" or status == "ok":
            source_statuses[source_name] = "ok"
        elif current_status is None or status == "blocked":
            source_statuses[source_name] = status
        if source_name == "ga4" and coverage.get("totals"):
            domain_measurements.append({
                "domain": domain,
                "period": coverage.get("period"),
                **coverage["totals"],
            })

    for kw in keywords:
        if kw.revenue_signal:
            revenue_distribution[kw.revenue_signal] += 1
        if kw.data_confidence:
            confidence_distribution[kw.data_confidence] += 1

        if kw.flags:
            for f in kw.flags.split(","):
                f = f.strip()
                if f:
                    flag_counts[f] += 1

        # Domain breakdown
        key = (kw.domain, kw.brand)
        if key not in domain_map:
            domain_map[key] = {
                "domain": kw.domain, "brand": kw.brand,
                "count": 0, "high_revenue": 0, "near_page1": 0,
            }
        domain_map[key]["count"] += 1
        if kw.revenue_signal == "high":
            domain_map[key]["high_revenue"] += 1
        if kw.flags and "near_page_1" in kw.flags:
            domain_map[key]["near_page1"] += 1

        # Aggregates
        if kw.gsc_impressions is not None:
            total_impressions += kw.gsc_impressions
        if kw.gsc_clicks is not None:
            total_clicks += kw.gsc_clicks

        # Source presence
        if not source_checks["gsc"] and (kw.gsc_impressions is not None or kw.gsc_clicks is not None):
            source_checks["gsc"] = True
        if not source_checks["ga4"] and (kw.ga4_sessions is not None or kw.ga4_conversions is not None):
            source_checks["ga4"] = True
        if not source_checks["serp"] and (kw.serp_page_type is not None or kw.serp_our_position is not None):
            source_checks["serp"] = True
        if not source_checks["ahrefs"] and (kw.ahrefs_volume is not None or kw.ahrefs_difficulty is not None):
            source_checks["ahrefs"] = True
        if not source_checks["ubersuggest"] and (
            kw.ubersuggest_volume is not None or kw.ubersuggest_difficulty is not None
        ):
            source_checks["ubersuggest"] = True
        if not source_checks["dataforseo"] and (
            kw.dataforseo_volume is not None or kw.dataforseo_difficulty is not None
        ):
            source_checks["dataforseo"] = True
        if not source_checks["visby"] and (
            kw.visby_ai_visibility is not None or kw.visby_citation_count is not None
        ):
            source_checks["visby"] = True
        if not source_checks["leads"] and kw.leads_count is not None:
            source_checks["leads"] = True
        if not source_checks["calls"] and kw.calls_count is not None:
            source_checks["calls"] = True

    avg_position, avg_position_keyword_count = weighted_avg_position(keywords)

    # Top opportunities
    top_opps = sorted(keywords, key=lambda k: k.rank_score or 0, reverse=True)[:10]

    return {
        "revenue_distribution": dict(revenue_distribution),
        "confidence_distribution": dict(confidence_distribution),
        "flag_counts": dict(flag_counts),
        "domain_breakdown": list(domain_map.values()),
        "top_opportunities": [
            {
                "id": str(kw.id),
                "keyword": kw.keyword,
                "domain": kw.domain,
                "brand": kw.brand,
                "rank_score": kw.rank_score,
                "revenue_signal": kw.revenue_signal,
                "data_confidence": kw.data_confidence,
                "flags": kw.flags.split(",") if kw.flags else [],
            }
            for kw in top_opps
        ],
        # Impressions-weighted, like GSC, but only across this run's tracked
        # keywords. It is not the property-wide GSC average position.
        "avg_position": avg_position,
        "avg_position_method": "impressions_weighted_tracked_keywords",
        "avg_position_keyword_count": avg_position_keyword_count,
        "total_impressions": total_impressions,
        "total_clicks": total_clicks,
        # Keyword-level evidence excludes domain-level GA4 data by design.
        "sources_present": [src for src, present in source_checks.items() if present],
        "sources_with_data": [
            src for src, status in source_statuses.items() if status == "ok"
        ],
        "source_statuses": source_statuses,
        "domain_measurements": domain_measurements,
        # Each source keeps its own collection window; never assume they match.
        "source_periods": source_periods(run.source_coverage),
    }


@router.get("/runs/{run_id}/analyst-report")
def get_analyst_report(
    run_id: UUID,
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Return a readable Analyst report assembled from validated run output."""
    run = db.query(AnalysisRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    signals = (
        db.query(AnalysisKeywordSignal)
        .filter(
            AnalysisKeywordSignal.run_id == run_id,
            AnalysisKeywordSignal.analyst_insight.isnot(None),
        )
        .order_by(desc(AnalysisKeywordSignal.rank_score))
        .all()
    )
    total = db.query(AnalysisKeywordSignal).filter_by(run_id=run_id).count()
    coverage = len(signals)

    lines = [
        "RAGSEO Analyst report",
        "Doctrine basis: Doc 300 revenue-signal and evidence-confidence rules.",
        f"Analyst coverage: {coverage} of {total} keywords.",
    ]
    if run.analyst_summary:
        lines.extend(["", "Executive summary:", run.analyst_summary])
    elif coverage < total:
        lines.extend([
            "",
            "Executive summary unavailable: the Analyst API credit balance "
            "was exhausted during this run.",
            "Unenriched keywords use the deterministic fallback and are marked "
            "for review where evidence is insufficient.",
        ])

    if run.analyst_top_actions:
        lines.extend(["", "Top actions:", *(
            f"{index}. {action}"
            for index, action in enumerate(run.analyst_top_actions, 1)
        )])

    if signals:
        lines.append("")
        lines.append("Priority analyst findings:")
        for index, signal in enumerate(signals[:10], 1):
            lines.append(
                f"{index}. {signal.keyword} ({signal.domain}) — "
                f"{signal.revenue_signal} revenue, {signal.data_confidence} confidence. "
                f"{signal.analyst_insight or ''} "
                f"Recommendation: {signal.analyst_recommendation or 'Manual review.'}"
            )

    return {
        "run_id": str(run.id),
        "status": "complete" if coverage == total else "partial",
        "analyst_keywords": coverage,
        "total_keywords": total,
        "text": "\n".join(lines),
    }


@router.get("/runs/{run_id}/intel-pack")
def get_intel_pack(
    run_id: UUID,
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Return the latest validated Doc 300 Intel Pack batch for a run."""
    run = db.query(AnalysisRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    batch = (
        db.query(IntelPackBatch)
        .filter_by(run_id=run_id)
        .order_by(desc(IntelPackBatch.created_at))
        .first()
    )
    if not batch:
        return {
            "run_id": str(run_id),
            "status": "unavailable",
            "batch": None,
            "validation_errors": [],
            "doctrine_provenance": [],
            "source_snapshot": {},
        }

    return {
        "run_id": str(run_id),
        "status": batch.status,
        "batch": batch.payload,
        "validation_errors": batch.validation_errors or [],
        "doctrine_provenance": batch.doctrine_provenance or [],
        "source_snapshot": batch.source_snapshot or {},
    }


@router.get("/runs/{run_id}/intel-pack/validation")
def get_intel_pack_validation(
    run_id: UUID,
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Return the validation state without exposing the full evidence payload."""
    batch = (
        db.query(IntelPackBatch)
        .filter_by(run_id=run_id)
        .order_by(desc(IntelPackBatch.created_at))
        .first()
    )
    if not batch:
        raise HTTPException(status_code=404, detail="Intel Pack not found")
    return {
        "run_id": str(run_id),
        "status": batch.status,
        "batch_id": batch.batch_id,
        "pack_count": len((batch.payload or {}).get("intel_packs", [])),
        "validation_errors": batch.validation_errors or [],
    }


@router.get("/runs/{run_id}/router-decision")
def get_router_decision(
    run_id: UUID,
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Return the latest Doc 306 Router Decision batch for a run."""
    run = db.query(AnalysisRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    batch = (
        db.query(RouterDecisionBatch)
        .filter_by(run_id=run_id)
        .order_by(desc(RouterDecisionBatch.created_at))
        .first()
    )
    if not batch:
        return {
            "run_id": str(run_id),
            "status": "unavailable",
            "batch": None,
            "validation_errors": [],
            "doctrine_provenance": [],
        }
    return {
        "run_id": str(run_id),
        "status": batch.status,
        "batch": batch.payload,
        "validation_errors": batch.validation_errors or [],
        "doctrine_provenance": batch.doctrine_provenance or [],
    }


@router.get("/runs/{run_id}/strategic-directives")
def get_strategic_directives(
    run_id: UUID,
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Return the latest Doc 304 Strategic Directive batch for a run."""
    run = db.query(AnalysisRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    batch = (
        db.query(StrategicDirectiveBatch)
        .filter_by(run_id=run_id)
        .order_by(desc(StrategicDirectiveBatch.created_at))
        .first()
    )
    if not batch:
        return {
            "run_id": str(run_id),
            "status": "unavailable",
            "batch": None,
            "validation_errors": [],
            "doctrine_provenance": [],
            "source_snapshot": {},
        }
    return {
        "run_id": str(run_id),
        "status": batch.status,
        "batch": batch.payload,
        "validation_errors": batch.validation_errors or [],
        "doctrine_provenance": batch.doctrine_provenance or [],
        "source_snapshot": batch.source_snapshot or {},
    }


@router.get("/runs/{run_id}/execution-plans")
def get_execution_plans(
    run_id: UUID,
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Return the latest Doc 153 Execution Plan batch for a run."""
    run = db.query(AnalysisRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    batch = (
        db.query(ExecutionPlanBatch)
        .filter_by(run_id=run_id)
        .order_by(desc(ExecutionPlanBatch.created_at))
        .first()
    )
    if not batch:
        return {
            "run_id": str(run_id),
            "status": "unavailable",
            "batch": None,
            "validation_errors": [],
            "doctrine_provenance": [],
            "source_snapshot": {},
        }

    # ``batch.payload`` is the frozen validated LLM/fallback output. Human
    # approval and Page Map confirmation are stored on the item rows, so overlay
    # the live state before returning or the UI would show stale approvals.
    payload = dict(batch.payload or {})
    items = {item.execution_plan_id: item for item in batch.plans}
    if payload.get("plans"):
        overlay = []
        for entry in payload["plans"]:
            item = items.get(entry.get("execution_plan_id"))
            if item is None:
                overlay.append(entry)
                continue
            overlay.append(
                {
                    **entry,
                    "plan_status": item.plan_status,
                    "human_approval_status": item.human_approval_status,
                    "canonical_url": item.canonical_url,
                    "page_map_status": item.page_map_status,
                    "page_map_match": item.page_map_match,
                    "page_map_confirmed": item.page_map_confirmed,
                    # Doc 153 Phase 2 (full plan) lives only on the item row —
                    # the frozen batch.payload was written at the skeleton
                    # stage and never carries it.
                    "full_plan_payload": item.full_plan_payload,
                    "full_plan_validation_errors": item.full_plan_validation_errors,
                    "full_plan_doctrine_provenance": item.full_plan_doctrine_provenance,
                    "full_plan_generated_at": item.full_plan_generated_at,
                }
            )
        payload["plans"] = overlay

    return {
        "run_id": str(run_id),
        "status": batch.status,
        "batch": payload,
        "validation_errors": batch.validation_errors or [],
        "doctrine_provenance": batch.doctrine_provenance or [],
        "source_snapshot": batch.source_snapshot or {},
    }


@router.post("/runs/{run_id}/execution-plans/{plan_id}/approve-skeleton")
def approve_execution_plan_skeleton(
    run_id: UUID,
    plan_id: str,
    body: dict,
    db: DBSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Approve or reject an execution plan skeleton (admin only)."""
    plan = (
        db.query(ExecutionPlanItem)
        .filter_by(execution_plan_id=plan_id)
        .first()
    )
    if not plan:
        raise HTTPException(status_code=404, detail="Execution plan not found")

    action = body.get("action", "").lower()
    if action not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="Action must be 'approve' or 'reject'")

    if action == "approve":
        match = plan.page_map_match or {}
        canonical_invalid = match.get("canonical_url_valid") is False
        unresolved = plan.page_map_status in ("review_required", "cannibalization_risk")
        if (unresolved or canonical_invalid) and not body.get("page_map_confirmed"):
            problems: list[str] = []
            if unresolved:
                problems.append(f"Page Map status is '{plan.page_map_status}'")
            if canonical_invalid:
                issues = match.get("canonical_url_issues") or []
                detail = "; ".join(str(issue) for issue in issues) or "unknown issue"
                problems.append(f"canonical URL is invalid ({detail})")
            raise HTTPException(
                status_code=409,
                detail=(
                    "Cannot approve skeleton: "
                    + "; ".join(problems)
                    + ". Confirm the Page Map resolution (page_map_confirmed=true) "
                    "before approving the skeleton."
                ),
            )
        plan.human_approval_status = "approved"
        plan.plan_status = "skeleton_approved"
        plan.page_map_confirmed = True
        logger.info("Execution plan %s skeleton approved by %s", plan_id, admin.username)
    else:
        plan.human_approval_status = "rejected"
        plan.plan_status = "rejected"
        reasons = body.get("reasons", [])
        if reasons:
            plan.rejection_reasons = list(set(plan.rejection_reasons + reasons))
        logger.info("Execution plan %s skeleton rejected by %s", plan_id, admin.username)

    db.commit()
    return {
        "plan_id": plan_id,
        "action": action,
        "plan_status": plan.plan_status,
        "human_approval_status": plan.human_approval_status,
        "page_map_status": plan.page_map_status,
        "canonical_url": plan.canonical_url,
        "page_map_confirmed": plan.page_map_confirmed,
    }


@router.post("/runs/{run_id}/execution-plans/{plan_id}/generate-full-plan")
def generate_execution_plan_full(
    run_id: UUID,
    plan_id: str,
    db: DBSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Doc 153 Phase 2: generate the full structured plan for an approved skeleton (admin only).

    Only runs for a plan whose ``plan_status == "skeleton_approved"`` — see
    ``app.services.analysis.full_plan`` for the full gate and why a rejected
    or unavailable attempt never writes a templated fallback.
    """
    plan = (
        db.query(ExecutionPlanItem)
        .join(ExecutionPlanBatch, ExecutionPlanItem.batch_id == ExecutionPlanBatch.id)
        .filter(ExecutionPlanItem.execution_plan_id == plan_id, ExecutionPlanBatch.run_id == run_id)
        .first()
    )
    if not plan:
        raise HTTPException(status_code=404, detail="Execution plan not found")

    try:
        check_full_plan_gate(plan)
    except FullPlanGateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    # Phase 2 is one long LLM call (plus a repair retry): run it on the
    # analysis worker instead of holding this request open for minutes.
    task = full_plan_generate.delay(str(run_id), plan_id)
    logger.info(
        "Execution plan %s full-plan generation queued as %s (by %s)",
        plan_id,
        task.id,
        admin.username,
    )
    return {
        "plan_id": plan_id,
        "outcome": "queued",
        "task_id": task.id,
        "plan_status": plan.plan_status,
        "human_approval_status": plan.human_approval_status,
        "errors": [],
        "full_plan_generated_at": plan.full_plan_generated_at,
    }


@router.get("/runs/{run_id}/execution-plans/{plan_id}/full-plan-task/{task_id}")
def full_plan_task_status(
    run_id: UUID,
    plan_id: str,
    task_id: str,
    admin: User = Depends(require_admin),
) -> dict:
    """Poll a queued full-plan generation (admin only)."""
    result = full_plan_generate.AsyncResult(task_id)
    state = result.state
    if state == "SUCCESS":
        payload = result.result if isinstance(result.result, dict) else {}
        return {"state": "done", **payload}
    if state in ("FAILURE", "REVOKED"):
        return {
            "state": "done",
            "plan_id": plan_id,
            "outcome": "unavailable",
            "errors": [{"message": f"Full plan task {state.lower()}: {result.result}"}],
        }
    return {"state": "running", "plan_id": plan_id}


@router.post("/runs/{run_id}/execution-plans/{plan_id}/approve-full")
def approve_execution_plan_full(
    run_id: UUID,
    plan_id: str,
    body: dict,
    db: DBSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Approve or reject a Doc 153 Phase 2 full plan (admin only).

    Approval is the writer-handoff gate: ``plan_status`` only ever reaches
    ``"approved"`` through this endpoint. Rejecting sends the plan back to
    ``skeleton_approved`` so Phase 2 can be regenerated.
    """
    plan = (
        db.query(ExecutionPlanItem)
        .join(ExecutionPlanBatch, ExecutionPlanItem.batch_id == ExecutionPlanBatch.id)
        .filter(ExecutionPlanItem.execution_plan_id == plan_id, ExecutionPlanBatch.run_id == run_id)
        .first()
    )
    if not plan:
        raise HTTPException(status_code=404, detail="Execution plan not found")

    if plan.plan_status != "pending_sot":
        raise HTTPException(
            status_code=409,
            detail=(
                f"Execution plan is '{plan.plan_status}', not 'pending_sot'. "
                "Generate the full plan (Phase 2) before approving it."
            ),
        )

    action = body.get("action", "").lower()
    if action not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="Action must be 'approve' or 'reject'")

    if action == "approve":
        plan.human_approval_status = "approved"
        plan.plan_status = "approved"
        logger.info("Execution plan %s full plan approved by %s", plan_id, admin.username)
    else:
        plan.human_approval_status = "rejected"
        plan.plan_status = "skeleton_approved"
        reasons = body.get("reasons", [])
        if reasons:
            plan.rejection_reasons = list(set(plan.rejection_reasons + reasons))
        logger.info("Execution plan %s full plan rejected by %s", plan_id, admin.username)

    db.commit()
    return {
        "plan_id": plan_id,
        "action": action,
        "plan_status": plan.plan_status,
        "human_approval_status": plan.human_approval_status,
    }


@router.post(
    "/runs/{run_id}/execution-plans/{plan_id}/create-job",
    status_code=201,
)
def create_execution_plan_job(
    run_id: UUID,
    plan_id: str,
    db: DBSession = Depends(get_db),
    user: User = Depends(require_writer),
) -> dict:
    """Start the writer/auditor pipeline from an approved full plan.

    Only ``plan_status == "approved"`` with human approval is eligible. The
    router stage is skipped because the approved plan already fixes the brand,
    page type, keyword, and structure.
    """
    plan = (
        db.query(ExecutionPlanItem)
        .join(ExecutionPlanBatch, ExecutionPlanItem.batch_id == ExecutionPlanBatch.id)
        .filter(ExecutionPlanItem.execution_plan_id == plan_id, ExecutionPlanBatch.run_id == run_id)
        .first()
    )
    if not plan:
        raise HTTPException(status_code=404, detail="Execution plan not found")

    try:
        job = create_job_from_plan(db, created_by=user.id, plan=plan)
    except PlanHandoffError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    logger.info(
        "Execution plan %s created writer job %s (by %s)",
        plan_id,
        job.id,
        user.username,
    )
    return {
        "job_id": str(job.id),
        "title": job.title,
        "status": job.status,
        "source_plan_id": str(job.source_plan_id) if job.source_plan_id else None,
        "plan_status": plan.plan_status,
    }


# ===== Page Map =====


def _page_map_entry_out(entry: PageMapEntry) -> PageMapEntryOut:
    return PageMapEntryOut(
        id=str(entry.id),
        domain=entry.domain,
        brand=entry.brand,
        url=entry.url,
        title=entry.title,
        anchor_keyword=entry.anchor_keyword,
        page_type=entry.page_type,
        parent_pillar=entry.parent_pillar,
        status=entry.status,
        folds_in=entry.folds_in or [],
        source=entry.source,
        provenance=entry.provenance,
        normalized_url=entry.normalized_url,
        url_path=entry.url_path,
        normalized_keyword=entry.normalized_keyword,
        clicks=entry.clicks,
        impressions=entry.impressions,
        position=entry.position,
        last_seen_at=entry.last_seen_at,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


@router.get("/page-map")
def list_page_map(
    domain: str = Query(..., min_length=1),
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> PageMapListResponse:
    """List a client's Page Map entries (Doc 153 Step 0)."""
    normalized_domain = domain.strip().lower()
    query = db.query(PageMapEntry).filter(PageMapEntry.domain == normalized_domain)
    if status:
        query = query.filter(PageMapEntry.status == status)
    total = query.count()
    entries = (
        query.order_by(desc(PageMapEntry.impressions), PageMapEntry.url_path)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return PageMapListResponse(
        domain=normalized_domain,
        total=total,
        limit=limit,
        offset=offset,
        entries=[_page_map_entry_out(entry) for entry in entries],
    )


@router.post("/page-map/sync")
def sync_page_map_endpoint(
    body: dict,
    db: DBSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> PageMapSyncResult:
    """Sync the Page Map from the stored GSC page dimension (admin only)."""
    domain = str(body.get("domain", "")).strip().lower()
    if not domain:
        raise HTTPException(status_code=400, detail="domain is required")
    brand = body.get("brand")
    result = sync_page_map(db, domain, brand=brand)
    db.commit()
    logger.info(
        "Page Map synced for %s: %s created, %s updated",
        domain,
        result.created,
        result.updated,
    )
    return result


@router.post("/page-map")
def create_page_map_entry(
    body: PageMapEntryCreate,
    db: DBSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> PageMapEntryOut:
    """Create or update one curated Page Map entry (admin only)."""
    entry = upsert_entry(db, body)
    db.commit()
    return _page_map_entry_out(entry)


@router.patch("/page-map/{entry_id}")
def patch_page_map_entry(
    entry_id: UUID,
    body: PageMapEntryPatch,
    db: DBSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> PageMapEntryOut:
    """Curate one Page Map entry (admin only)."""
    entry = db.query(PageMapEntry).filter_by(id=entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Page Map entry not found")
    update_entry(db, entry, body)
    db.commit()
    return _page_map_entry_out(entry)


@router.get("/runs/{run_id}/page-map")
def get_run_page_map(
    run_id: UUID,
    limit: int = Query(default=100, ge=1, le=500),
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> PageMapMatchResponse:
    """Match this run's keywords against the real Page Map (Doc 153 Step 0B)."""
    run = db.query(AnalysisRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    batch = (
        db.query(ExecutionPlanBatch)
        .filter_by(run_id=run_id)
        .order_by(desc(ExecutionPlanBatch.created_at))
        .first()
    )
    if batch and batch.plans:
        keywords = [plan.keyword for plan in batch.plans]
    else:
        rows = (
            db.query(AnalysisKeywordSignal.keyword)
            .filter(AnalysisKeywordSignal.run_id == run_id)
            .distinct()
            .limit(limit)
            .all()
        )
        keywords = [row[0] for row in rows]

    normalised = {normalise_page_map_keyword(keyword) for keyword in keywords}
    domains_by_keyword: dict[str, set[str]] = {key: set() for key in normalised}
    if normalised:
        signals = (
            db.query(AnalysisKeywordSignal)
            .filter(
                AnalysisKeywordSignal.run_id == run_id,
                AnalysisKeywordSignal.keyword.in_(normalised),
            )
            .all()
        )
        for signal in signals:
            key = normalise_page_map_keyword(signal.keyword)
            if key in domains_by_keyword and signal.domain:
                domains_by_keyword[key].add(signal.domain.strip().lower())

    matches = match_keywords(
        db,
        keywords,
        {key: sorted(values) for key, values in domains_by_keyword.items()},
    )
    status_counts: dict[str, int] = {}
    domain_summary: dict[str, int] = {}
    for match in matches.values():
        status_counts[match.status] = status_counts.get(match.status, 0) + 1
        if match.domain:
            domain_summary[match.domain] = match.page_map_entry_count
    return PageMapMatchResponse(
        run_id=str(run_id),
        domain_summary=domain_summary,
        matches=list(matches.values()),
        status_counts=status_counts,
    )


# ===== Keywords =====


@router.get("/runs/{run_id}/keywords")
def list_keywords(
    run_id: UUID,
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
    domain: str | None = Query(None),
    brand: str | None = Query(None),
    revenue_signal: str | None = Query(None),
    data_confidence: str | None = Query(None),
    requires_review: bool | None = Query(None),
    flag: str | None = Query(None),
    search: str | None = Query(None),
    sort_by: str = Query(
        "rank_score",
        pattern=r"^(rank_score|revenue_signal|data_confidence"
                r"|keyword|gsc_impressions|gsc_position"
                r"|gsc_clicks|ahrefs_volume)$",
    ),
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> dict:
    """List keywords from a run with filtering and search (signed-in users)."""
    # Verify run exists
    run = db.query(AnalysisRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    # Build query
    q = db.query(AnalysisKeywordSignal).filter_by(run_id=run_id)

    if domain:
        q = q.filter_by(domain=domain)
    if brand:
        q = q.filter_by(brand=brand)
    if revenue_signal:
        q = q.filter_by(revenue_signal=revenue_signal)
    if data_confidence:
        q = q.filter_by(data_confidence=data_confidence)
    if requires_review is not None:
        q = q.filter_by(requires_human_review=requires_review)
    if search:
        q = q.filter(AnalysisKeywordSignal.keyword.ilike(f"%{search}%"))
    if flag:
        q = q.filter(AnalysisKeywordSignal.flags.contains(flag))

    # Sorting
    if sort_by == "rank_score":
        q = q.order_by(desc(AnalysisKeywordSignal.rank_score))
    elif sort_by == "revenue_signal":
        q = q.order_by(AnalysisKeywordSignal.revenue_signal)
    elif sort_by == "data_confidence":
        q = q.order_by(AnalysisKeywordSignal.data_confidence)
    elif sort_by == "keyword":
        q = q.order_by(AnalysisKeywordSignal.keyword)
    elif sort_by == "gsc_impressions":
        q = q.order_by(desc(AnalysisKeywordSignal.gsc_impressions).nullslast())
    elif sort_by == "gsc_position":
        q = q.order_by(AnalysisKeywordSignal.gsc_position.asc().nullslast())
    elif sort_by == "gsc_clicks":
        q = q.order_by(desc(AnalysisKeywordSignal.gsc_clicks).nullslast())
    elif sort_by == "ahrefs_volume":
        q = q.order_by(desc(AnalysisKeywordSignal.ahrefs_volume).nullslast())

    total = q.count()
    keywords = q.limit(limit).offset(offset).all()

    return {
        "keywords": [
            {
                "id": str(kw.id),
                "keyword": kw.keyword,
                "domain": kw.domain,
                "brand": kw.brand,
                "revenue_signal": kw.revenue_signal,
                "data_confidence": kw.data_confidence,
                "requires_human_review": kw.requires_human_review,
                "flags": kw.flags.split(",") if kw.flags else [],
                "rank_score": kw.rank_score,
                "gsc_impressions": kw.gsc_impressions,
                "gsc_clicks": kw.gsc_clicks,
                "gsc_ctr": kw.gsc_ctr,
                "gsc_position": kw.gsc_position,
                "ga4_conversions": kw.ga4_conversions,
                "serp_our_position": kw.serp_our_position,
                "ahrefs_volume": kw.ahrefs_volume,
            }
            for kw in keywords
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/runs/{run_id}/keywords/{keyword}")
def get_keyword_detail(
    run_id: UUID,
    keyword: str,
    domain: str | None = None,
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Get full details of one keyword from a run (signed-in users).

    The same keyword can be analysed for several domains, so callers pass the
    domain to disambiguate. Without it, the first match is returned.
    """
    query = db.query(AnalysisKeywordSignal).filter(
        AnalysisKeywordSignal.run_id == run_id,
        AnalysisKeywordSignal.keyword == keyword.lower().strip(),
    )
    if domain:
        query = query.filter(AnalysisKeywordSignal.domain == domain)
    kw = query.first()

    if not kw:
        raise HTTPException(status_code=404, detail="Keyword not found in this run")

    run = db.query(AnalysisRun).filter_by(id=run_id).first()
    coverage = (run.source_coverage if run else None) or {}

    def period(source: str) -> dict | None:
        return coverage_period(coverage.get(f"{source}:{kw.domain}"))

    return {
        "id": str(kw.id),
        "keyword": kw.keyword,
        "domain": kw.domain,
        "brand": kw.brand,
        "gsc": {
            "clicks": kw.gsc_clicks,
            "impressions": kw.gsc_impressions,
            "ctr": kw.gsc_ctr,
            "position": kw.gsc_position,
            "pages": kw.gsc_pages,
            "provenance": kw.gsc_provenance,
            "period": period("gsc"),
        } if kw.gsc_impressions is not None or kw.gsc_clicks is not None else None,
        "ga4": {
            "sessions": kw.ga4_sessions,
            "conversions": kw.ga4_conversions,
            "conversion_rate": kw.ga4_conversion_rate,
            "landing_pages": kw.ga4_landing_pages,
            "provenance": kw.ga4_provenance,
            "period": period("ga4"),
        } if kw.ga4_sessions is not None or kw.ga4_conversions is not None else None,
        "serp": {
            "page_type": kw.serp_page_type,
            "ai_overview": kw.serp_ai_overview,
            "our_position": kw.serp_our_position,
            "top_competitor": kw.serp_top_competitor,
            "content_gaps": kw.serp_content_gaps,
            "question_count": kw.serp_question_count,
            "provenance": kw.serp_provenance,
            "period": period("serp"),
        } if kw.serp_page_type is not None or kw.serp_our_position is not None else None,
        "ahrefs": {
            "volume": kw.ahrefs_volume,
            "difficulty": kw.ahrefs_difficulty,
            "traffic_potential": kw.ahrefs_traffic_potential,
            "trend": kw.ahrefs_trend,
            "provenance": kw.ahrefs_provenance,
            "period": period("ahrefs"),
        } if kw.ahrefs_volume is not None or kw.ahrefs_difficulty is not None else None,
        "ubersuggest": {
            "volume": kw.ubersuggest_volume,
            "difficulty": kw.ubersuggest_difficulty,
            "trend": kw.ubersuggest_trend,
            "provenance": kw.ubersuggest_provenance,
            "period": period("ubersuggest"),
        } if kw.ubersuggest_volume is not None or kw.ubersuggest_difficulty is not None else None,
        "dataforseo": {
            "volume": kw.dataforseo_volume,
            "difficulty": kw.dataforseo_difficulty,
            "cpc": kw.dataforseo_cpc,
            "trend": kw.dataforseo_trend,
            "provenance": kw.dataforseo_provenance,
            "period": period("dataforseo"),
        } if kw.dataforseo_volume is not None or kw.dataforseo_difficulty is not None else None,
        "visby": {
            "ai_visibility": kw.visby_ai_visibility,
            "citation_count": kw.visby_citation_count,
            "provenance": kw.visby_provenance,
            "period": period("visby"),
        } if kw.visby_ai_visibility is not None or kw.visby_citation_count is not None else None,
        "leads": {
            "count": kw.leads_count,
            "provenance": kw.leads_provenance,
            "period": period("leads"),
        } if kw.leads_count is not None else None,
        "calls": {
            "count": kw.calls_count,
            "provenance": kw.calls_provenance,
            "period": period("calls"),
        } if kw.calls_count is not None else None,
        "revenue_signal": kw.revenue_signal,
        "revenue_signal_reason": kw.revenue_signal_reason,
        "data_confidence": kw.data_confidence,
        "requires_human_review": kw.requires_human_review,
        "flags": kw.flags.split(",") if kw.flags else [],
        "rank_score": kw.rank_score,
        "already_on_roster": kw.already_on_roster,
        "analyst_recommendation": kw.analyst_recommendation,
        "analyst_insight": kw.analyst_insight,
    }


# ===== Export =====


_EXPORT_COLUMNS = [
    "keyword", "domain", "brand", "revenue_signal", "data_confidence",
    "requires_human_review", "flags", "rank_score",
    "gsc_clicks", "gsc_impressions", "gsc_ctr", "gsc_position",
    "serp_page_type", "serp_our_position", "serp_ai_overview", "serp_question_count",
    "ahrefs_volume", "ahrefs_difficulty",
    "ubersuggest_volume", "ubersuggest_difficulty",
    "dataforseo_volume", "dataforseo_difficulty", "dataforseo_cpc",
    "visby_ai_visibility", "visby_citation_count",
    "leads_count", "calls_count", "revenue_signal_reason",
]


@router.get("/runs/{run_id}/export")
def export_keywords_csv(
    run_id: UUID,
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Export all keywords from a run as CSV."""
    run = db.query(AnalysisRun).filter_by(id=run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    keywords = db.query(AnalysisKeywordSignal).filter_by(run_id=run_id).all()

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=_EXPORT_COLUMNS)
    writer.writeheader()
    for kw in keywords:
        row = {col: getattr(kw, col) for col in _EXPORT_COLUMNS}
        row["requires_human_review"] = str(kw.requires_human_review)
        writer.writerow(row)

    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="analysis-{run_id}.csv"'},
    )


# ===== Compare =====


@router.get("/compare")
def compare_runs(
    run_a: UUID = Query(...),
    run_b: UUID = Query(...),
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Compare two analysis runs side by side."""
    a = db.query(AnalysisRun).filter_by(id=run_a).first()
    if not a:
        raise HTTPException(status_code=404, detail="Run A not found")
    b = db.query(AnalysisRun).filter_by(id=run_b).first()
    if not b:
        raise HTTPException(status_code=404, detail="Run B not found")

    def _run_summary(run):
        return {
            "id": str(run.id),
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "status": run.status,
            "keyword_count": run.keyword_count or 0,
            "high_revenue_count": run.high_revenue_count or 0,
            "near_page1_count": run.near_page1_count or 0,
            "requires_review_count": run.requires_review_count or 0,
        }

    sum_a = _run_summary(a)
    sum_b = _run_summary(b)
    delta = {
        k: sum_b[k] - sum_a[k]
        for k in ("keyword_count", "high_revenue_count", "near_page1_count", "requires_review_count")
    }

    # Load keyword pairs
    kws_a = db.query(AnalysisKeywordSignal).filter_by(run_id=run_a).all()
    kws_b = db.query(AnalysisKeywordSignal).filter_by(run_id=run_b).all()

    pairs_a = {(kw.keyword, kw.domain): kw for kw in kws_a}
    pairs_b = {(kw.keyword, kw.domain): kw for kw in kws_b}

    keys_a = set(pairs_a.keys())
    keys_b = set(pairs_b.keys())

    def _kw_brief(kw):
        return {
            "keyword": kw.keyword,
            "domain": kw.domain,
            "brand": kw.brand,
            "revenue_signal": kw.revenue_signal,
            "rank_score": kw.rank_score,
        }

    added = [_kw_brief(pairs_b[k]) for k in list(keys_b - keys_a)[:50]]
    removed = [_kw_brief(pairs_a[k]) for k in list(keys_a - keys_b)[:50]]

    signal_changes = []
    for k in keys_a & keys_b:
        kw_old = pairs_a[k]
        kw_new = pairs_b[k]
        if kw_old.revenue_signal != kw_new.revenue_signal:
            signal_changes.append({
                "keyword": kw_old.keyword,
                "domain": kw_old.domain,
                "old_signal": kw_old.revenue_signal,
                "new_signal": kw_new.revenue_signal,
                "old_score": kw_old.rank_score,
                "new_score": kw_new.rank_score,
            })
            if len(signal_changes) >= 50:
                break

    return {
        "run_a": sum_a,
        "run_b": sum_b,
        "delta": delta,
        "keywords_added": added,
        "keywords_removed": removed,
        "signal_changes": signal_changes,
    }


# ===== Context =====


@router.get("/context")
def get_analysis_context(
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Get current analysis context (roster, phase, priority) (signed-in users)."""
    context = db.query(AnalysisContext).filter_by(is_current=True).first()
    if not context:
        # Return empty context
        return {
            "id": None,
            "version": 0,
            "build_phase": 1,
            "active_roster": [],
            "priority_keywords": [],
            "priority_notes": None,
        }

    return {
        "id": str(context.id),
        "version": context.version,
        "updated_at": context.updated_at.isoformat(),
        "updated_by": context.updated_by,
        "build_phase": context.build_phase,
        "active_roster": context.active_roster,
        "priority_keywords": context.priority_keywords,
        "priority_notes": context.priority_notes,
    }


@router.put("/context")
def update_analysis_context(
    body: dict,
    db: DBSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Update analysis context (admin only, audit-logged)."""
    # Mark current context as historical
    current = db.query(AnalysisContext).filter_by(is_current=True).first()
    if current:
        current.is_current = False

    # Create new context
    new_version = (current.version if current else 0) + 1
    new_context = AnalysisContext(
        id=uuid4(),
        is_current=True,
        version=new_version,
        updated_at=datetime.now(),
        updated_by=admin.username,
        active_roster=body.get("active_roster", []),
        build_phase=body.get("build_phase", 1),
        priority_keywords=body.get("priority_keywords", []),
        priority_notes=body.get("priority_notes"),
    )
    db.add(new_context)
    db.commit()

    logger.info(f"Analysis context updated to v{new_version} by {admin.username}")

    return {
        "id": str(new_context.id),
        "version": new_context.version,
        "build_phase": new_context.build_phase,
        "message": f"Context updated to version {new_version}",
    }
