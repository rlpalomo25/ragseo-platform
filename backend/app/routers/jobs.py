from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DBSession

from app.database import get_db
from app.dependencies import require_writer
from app.models.agent_task import AgentTask
from app.models.job import AgentJob, JobStage
from app.models.user import User
from app.services.audit import log_audit
from app.services.markdown_export import (
    build_filename,
    build_markdown,
    select_writer_output,
)
from app.services.orchestrator import approve_job, cancel_job, create_job, retry_job

router = APIRouter()


class JobCreateRequest(BaseModel):
    request: str = Field(min_length=10)
    title: str | None = None
    brand: str | None = None
    content_type: str | None = None


class JobSummary(BaseModel):
    id: str
    title: str
    status: str
    brand: str | None
    content_type: str | None
    source_plan_id: str | None = None
    revision_count: int
    max_revisions: int
    created_at: str
    updated_at: str


class StageDetail(BaseModel):
    id: str
    sequence: int
    agent_type: str
    task_id: str | None
    status: str
    feedback: str | None
    task_status: str | None
    output_data: dict | None
    error_message: str | None


class JobDetail(JobSummary):
    request: str
    notes: str | None
    stages: list[StageDetail]


def _summary(job: AgentJob) -> JobSummary:
    return JobSummary(
        id=str(job.id),
        title=job.title,
        status=job.status,
        brand=job.brand,
        content_type=job.content_type,
        source_plan_id=str(job.source_plan_id) if job.source_plan_id else None,
        revision_count=job.revision_count,
        max_revisions=job.max_revisions,
        created_at=job.created_at.isoformat() if job.created_at else "",
        updated_at=job.updated_at.isoformat() if job.updated_at else "",
    )


@router.post("", response_model=JobSummary, status_code=201)
def create_new_job(
    body: JobCreateRequest,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    job = create_job(
        db=db,
        created_by=user.id,
        request=body.request,
        title=body.title,
        brand=body.brand,
        content_type=body.content_type,
    )
    return _summary(job)


@router.get("")
def list_jobs(
    status: str | None = None,
    brand: str | None = None,
    content_type: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    query = db.query(AgentJob).order_by(AgentJob.created_at.desc())
    if status:
        query = query.filter(AgentJob.status == status)
    if brand:
        query = query.filter(AgentJob.brand == brand)
    if content_type:
        query = query.filter(AgentJob.content_type == content_type)
    jobs = query.limit(limit).all()
    return {"jobs": [_summary(j).model_dump() for j in jobs]}


@router.get("/{job_id}", response_model=JobDetail)
def get_job(
    job_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    job = db.query(AgentJob).filter(AgentJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    stages = db.query(JobStage).filter(JobStage.job_id == job.id).order_by(JobStage.sequence.asc()).all()

    stage_details = []
    for stage in stages:
        task = db.query(AgentTask).filter(AgentTask.id == stage.task_id).first() if stage.task_id else None
        stage_details.append(
            StageDetail(
                id=str(stage.id),
                sequence=stage.sequence,
                agent_type=stage.agent_type,
                task_id=str(stage.task_id) if stage.task_id else None,
                status=stage.status,
                feedback=stage.feedback,
                task_status=task.status if task else None,
                output_data=task.output_data if task else None,
                error_message=task.error_message if task else None,
            )
        )

    return JobDetail(
        **_summary(job).model_dump(),
        request=job.request,
        notes=job.notes,
        stages=stage_details,
    )


@router.post("/{job_id}/approve", response_model=JobSummary)
def approve_existing_job(
    job_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    job = db.query(AgentJob).filter(AgentJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    try:
        job = approve_job(db, job)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    return _summary(job)


@router.post("/{job_id}/retry", response_model=JobSummary)
def retry_existing_job(
    job_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    job = db.query(AgentJob).filter(AgentJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    try:
        job = retry_job(db, job)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    return _summary(job)


@router.get("/{job_id}/export.md")
def export_job_markdown(
    job_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    """Download the approved draft as Markdown with YAML front matter."""
    job = db.query(AgentJob).filter(AgentJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != "approved":
        raise HTTPException(
            status_code=409,
            detail="Only approved jobs can be exported",
        )

    output = select_writer_output(db, job)
    if not output:
        raise HTTPException(status_code=404, detail="No completed draft to export")

    filename = build_filename(output, job)
    # commit=True because this route is read-only: it mutates nothing else, so
    # there is no caller's transaction for the audit row to join. Without an
    # explicit commit the row would be flushed and then discarded when the
    # session closed at the end of the request, and job.export would leave no
    # audit trail at all.
    #
    # Written last, after the 404 above, so a rejected export still leaves no
    # audit row — only a served one is recorded.
    log_audit(
        db,
        user=user,
        action="job.export",
        route=f"/api/jobs/{job_id}/export.md",
        detail=f"job={job.id} file={filename}",
        commit=True,
    )

    return Response(
        content=build_markdown(output),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{job_id}/cancel", response_model=JobSummary)
def cancel_existing_job(
    job_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    job = db.query(AgentJob).filter(AgentJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    try:
        job = cancel_job(db, job)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    return _summary(job)
