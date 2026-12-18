"""Zeus mission-control API: one article's full journey in one payload."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session as DBSession

from app.database import get_db
from app.dependencies import require_writer
from app.models.job import AgentJob
from app.models.user import User
from app.services.analysis.progress import latest_progress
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
