"""Zeus mission-control API: one article's full journey in one payload."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session as DBSession

from app.database import get_db
from app.dependencies import require_writer
from app.models import AnalysisRun
from app.models.job import AgentJob
from app.models.user import User
from app.services.analysis.progress import latest_progress
from app.services.analysis.keyword_bundles import bundles_for_run
from app.services.zeus import mission_for_job, recommendations

router = APIRouter()


@router.get("/zeus/jobs")
def list_zeus_jobs(
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    jobs = db.query(AgentJob).order_by(AgentJob.created_at.desc()).limit(limit).all()
    return {
        "jobs": [
            {
                "id": str(job.id),
                "title": job.title,
                "brand": job.brand,
                "content_type": job.content_type,
                "status": job.status,
                "source_plan_id": str(job.source_plan_id) if job.source_plan_id else None,
                "created_at": job.created_at.isoformat() if job.created_at else None,
            }
            for job in jobs
        ]
    }


@router.get("/zeus/recommendations")
def get_zeus_recommendations(
    limit: int = Query(10, ge=1, le=50),
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    return recommendations(db, limit=limit)


@router.get("/zeus/analysis-progress")
def get_zeus_analysis_progress(
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    """Live stage-by-stage progress of the active (or latest) analysis run."""
    return latest_progress(db)


@router.get("/zeus/keyword-bundles")
def get_zeus_keyword_bundles(
    run_id: UUID | None = Query(None),
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    """Return persisted main-keyword/cluster-keyword bundles for an analysis run."""
    run = (
        db.query(AnalysisRun).filter(AnalysisRun.id == run_id).first()
        if run_id
        else db.query(AnalysisRun)
        .filter(AnalysisRun.status == "completed")
        .order_by(AnalysisRun.completed_at.desc())
        .first()
    )
    if run is None:
        return {"run": None, "bundles": []}
    return {
        "run": {
            "id": str(run.id),
            "status": run.status,
            "keyword_count": run.keyword_count,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        },
        "bundles": bundles_for_run(db, run.id),
    }


@router.get("/zeus/jobs/{job_id}")
def get_zeus_mission(
    job_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    job = db.query(AgentJob).filter(AgentJob.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return mission_for_job(db, job)
