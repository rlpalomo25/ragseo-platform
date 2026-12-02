"""Analysis phase API: runs, keywords, and context management."""

import logging
from datetime import datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session as DBSession

from app.database import get_db
from app.dependencies import require_admin, get_current_user
from app.models import AnalysisRun, AnalysisKeywordSignal, AnalysisContext
from app.models.user import User
from app.tasks import analysis_build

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
    # TODO: Check if a run is already in progress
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
    }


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
    search: str | None = Query(None),
    sort_by: str = Query("rank_score", pattern="^(rank_score|revenue_signal|data_confidence|keyword)$"),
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

    # Sorting
    if sort_by == "rank_score":
        q = q.order_by(desc(AnalysisKeywordSignal.rank_score))
    elif sort_by == "revenue_signal":
        # Order: high, medium, low, conflicting
        revenue_order = {"high": 0, "medium": 1, "low": 2, "conflicting": 3}
        q = q.order_by(AnalysisKeywordSignal.revenue_signal)
    elif sort_by == "data_confidence":
        q = q.order_by(AnalysisKeywordSignal.data_confidence)
    elif sort_by == "keyword":
        q = q.order_by(AnalysisKeywordSignal.keyword)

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
    db: DBSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Get full details of one keyword from a run (signed-in users)."""
    kw = db.query(AnalysisKeywordSignal).filter(
        AnalysisKeywordSignal.run_id == run_id,
        AnalysisKeywordSignal.keyword == keyword.lower().strip(),
    ).first()

    if not kw:
        raise HTTPException(status_code=404, detail="Keyword not found in this run")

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
        } if kw.gsc_impressions or kw.gsc_clicks else None,
        "ga4": {
            "sessions": kw.ga4_sessions,
            "conversions": kw.ga4_conversions,
            "conversion_rate": kw.ga4_conversion_rate,
            "landing_pages": kw.ga4_landing_pages,
            "provenance": kw.ga4_provenance,
        } if kw.ga4_sessions or kw.ga4_conversions else None,
        "serp": {
            "page_type": kw.serp_page_type,
            "ai_overview": kw.serp_ai_overview,
            "our_position": kw.serp_our_position,
            "top_competitor": kw.serp_top_competitor,
            "content_gaps": kw.serp_content_gaps,
            "question_count": kw.serp_question_count,
            "provenance": kw.serp_provenance,
        } if kw.serp_page_type or kw.serp_our_position else None,
        "ahrefs": {
            "volume": kw.ahrefs_volume,
            "difficulty": kw.ahrefs_difficulty,
            "traffic_potential": kw.ahrefs_traffic_potential,
            "trend": kw.ahrefs_trend,
            "provenance": kw.ahrefs_provenance,
        } if kw.ahrefs_volume or kw.ahrefs_difficulty else None,
        "ubersuggest": {
            "volume": kw.ubersuggest_volume,
            "difficulty": kw.ubersuggest_difficulty,
            "trend": kw.ubersuggest_trend,
            "provenance": kw.ubersuggest_provenance,
        } if kw.ubersuggest_volume or kw.ubersuggest_difficulty else None,
        "visby": {
            "ai_visibility": kw.visby_ai_visibility,
            "citation_count": kw.visby_citation_count,
            "provenance": kw.visby_provenance,
        } if kw.visby_ai_visibility or kw.visby_citation_count else None,
        "leads": {
            "count": kw.leads_count,
            "provenance": kw.leads_provenance,
        } if kw.leads_count else None,
        "calls": {
            "count": kw.calls_count,
            "provenance": kw.calls_provenance,
        } if kw.calls_count else None,
        "revenue_signal": kw.revenue_signal,
        "revenue_signal_reason": kw.revenue_signal_reason,
        "data_confidence": kw.data_confidence,
        "requires_human_review": kw.requires_human_review,
        "flags": kw.flags.split(",") if kw.flags else [],
        "rank_score": kw.rank_score,
        "already_on_roster": kw.already_on_roster,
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
