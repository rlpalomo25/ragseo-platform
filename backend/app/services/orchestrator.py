"""Pipeline orchestration: jobs, stage chaining, failure routing (Doc 230).

Flow: router -> writer -> auditor -> human gate.
- Audit PASS / PASS_WITH_NOTES  => job awaits human approval.
- Audit FAIL                    => back to writer with findings as revision
                                   feedback, up to max_revisions, then the job
                                   fails with an escalation note.
- Task-level errors (infra/LLM) => job fails; content-quality failures are
                                   audit verdicts, not exceptions.
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DBSession

from app.models.agent_task import AgentTask
from app.models.analysis import ExecutionPlanItem
from app.models.job import AgentJob, JobStage

logger = logging.getLogger(__name__)

# Agent tasks have a 1800s hard limit (app/tasks.py AGENT_HARD_LIMIT). A task
# still `running` past this is a zombie (worker lost / revoked on connection
# loss); the sweeper reclaims these. 40 min leaves drift vs. the limit.
STALE_RUNNING_AFTER = timedelta(minutes=40)


def create_job(
    db: DBSession,
    created_by,
    request: str,
    title: str | None = None,
    brand: str | None = None,
    content_type: str | None = None,
    max_revisions: int = 2,
) -> AgentJob:
    job = AgentJob(
        title=title or (request[:80] + ("…" if len(request) > 80 else "")),
        request=request,
        brand=brand,
        content_type=content_type,
        status="running",
        max_revisions=max_revisions,
        created_by=created_by,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    _dispatch_stage(
        db,
        job,
        "router",
        {
            "request": request,
        },
    )
    return job


# Statuses that mean a plan already has a job in flight. A new job may start
# once the previous one is approved, failed, or cancelled — an approved draft
# is a completed deliverable, not an active lock on the plan.
ACTIVE_PLAN_JOB_STATUSES = ("running", "awaiting_approval")


def create_job_from_plan(
    db: DBSession,
    created_by,
    plan: ExecutionPlanItem,
    max_revisions: int = 2,
) -> AgentJob:
    """Start a writer job anchored to an approved Doc 153 full plan.

    This is the *only* entry point into the writer from a plan. The router is
    skipped on purpose: the approved plan already carries the brand, page type,
    keyword, structure, and evidence decisions, so re-routing would let a
    second classification override the human-approved direction.
    """
    # Deferred import: handoff imports models/schemas only, but keeping the
    # analysis-specific gate out of the module import cycle is still safer.
    from app.services.analysis.handoff import (
        PlanHandoffError,
        build_writer_input,
        validate_plan_for_handoff,
    )

    full_plan = validate_plan_for_handoff(plan)

    active = (
        db.query(AgentJob)
        .filter(
            AgentJob.source_plan_id == plan.id,
            AgentJob.status.in_(ACTIVE_PLAN_JOB_STATUSES),
        )
        .first()
    )
    if active is not None:
        raise PlanHandoffError(
            f"Execution plan already has a job in status '{active.status}' ({active.id}). "
            "Wait for it to finish, or cancel it, before starting another."
        )

    input_data = build_writer_input(plan, full_plan)
    job = AgentJob(
        title=full_plan.structure.h1[:500],
        request=input_data["request"],
        brand=plan.brand,
        content_type=input_data["content_type"],
        status="running",
        max_revisions=max_revisions,
        created_by=created_by,
        source_plan_id=plan.id,
    )
    db.add(job)
    try:
        db.commit()
    except IntegrityError as exc:
        # The partial unique index uq_agent_jobs_active_plan fired: another
        # request started a job for this plan between our check and insert.
        db.rollback()
        raise PlanHandoffError(
            "Another job for this plan started concurrently. Refresh the pipeline before retrying."
        ) from exc
    db.refresh(job)

    _dispatch_stage(db, job, "writer", input_data)
    return job


def _dispatch_stage(
    db: DBSession, job: AgentJob, agent_type: str, input_data: dict, feedback: str | None = None
) -> JobStage:
    from app.tasks import run_agent_task  # deferred: avoids circular import

    last_seq = (
        db.query(JobStage.sequence)
        .filter(JobStage.job_id == job.id)
        .order_by(JobStage.sequence.desc())
        .first()
    )
    sequence = (last_seq[0] + 1) if last_seq else 1

    # Guard (Fix 5B): every dispatch path funnels through here, so the
    # crash-window redelivery re-entry is handled in one place. If a prior
    # (committed) run on the SAME job already dispatched this exact next stage
    # and its AgentTask, reuse that dispatch instead of creating a duplicate —
    # which would otherwise (a) double-queue an LLM agent run and (b) violate
    # uq_job_stages_job_sequence once the worker that died was redelivered.
    existing = (
        db.query(JobStage)
        .filter(
            JobStage.job_id == job.id,
            JobStage.sequence == sequence,
        )
        .first()
    )
    if existing is not None and existing.task_id is not None:
        logger.info(
            "_dispatch_stage: seq=%s already dispatched for job %s (redelivery) — reusing",
            sequence,
            job.id,
        )
        return existing

    stage = JobStage(
        job_id=job.id,
        sequence=sequence,
        agent_type=agent_type,
        status="pending",
        feedback=feedback,
    )
    db.add(stage)
    db.flush()

    task = AgentTask(
        agent_type=agent_type,
        status="pending",
        input_data=input_data,
        created_by=job.created_by,
    )
    db.add(task)
    db.flush()

    stage.task_id = task.id
    db.commit()
    db.refresh(stage)

    run_agent_task.delay(str(task.id), agent_type, input_data)
    return stage


def advance_job(db: DBSession, task: AgentTask) -> AgentJob | None:
    """Route the pipeline after a stage task finishes. No-op for standalone tasks."""
    stage = db.query(JobStage).filter(JobStage.task_id == task.id).first()
    if not stage:
        return None

    job = db.query(AgentJob).filter(AgentJob.id == stage.job_id).first()
    if not job:
        return None

    # Guard 1 (Fix 5B): the pipeline runs tasks with acks_late +
    # reject_on_worker_lost, so a worker that dies around a stage completion
    # gets that agent task redelivered and `advance_job` re-entered IN THE
    # SAME job. Two distinct crash windows:
    #   (a) advance already landed  -> must NOT re-dispatch the next stage
    #       (that would double LLM spend and double revision_count bumps);
    #   (b) worker died AFTER run_agent committed "completed" but BEFORE
    #       advance_job persisted the next stage -> the pipeline would stall
    #       forever with the job stuck in "running" unless we resume it here.
    # "completed" is therefore a no-op ONLY when the advancement actually
    # landed: the next stage exists, or the auditor already moved the job off
    # "running" (awaiting_approval / failed terminal) without a next stage.
    if stage.status == "completed":
        next_exists = (
            db.query(JobStage)
            .filter(
                JobStage.job_id == job.id,
                JobStage.sequence == stage.sequence + 1,
            )
            .first()
            is not None
        )
        auditor_terminal = stage.agent_type == "auditor" and job.status in ("awaiting_approval", "failed")
        if next_exists or auditor_terminal:
            logger.info(
                "advance_job: stage %s already advanced (redelivery) — no-op",
                stage.sequence,
            )
            return job
        logger.info(
            "advance_job: stage %s completed but never advanced (crash window) — resuming",
            stage.sequence,
        )

    if job.status == "cancelled":
        stage.status = "skipped"
        db.commit()
        return job

    if task.status == "failed":
        # GATE-2 guard: a retry rows a fresh pipeline in AFTER this failure.
        # A stale resume of this old (already-routed) failed task must NOT
        # re-fail the retried job — its failure was superseded by newer stages.
        newer_exists = (
            db.query(JobStage).filter(JobStage.job_id == job.id, JobStage.sequence > stage.sequence).first()
            is not None
        )
        if newer_exists:
            logger.info(
                "advance_job: stale failed task %s for job %s — job already advanced past it (retry), no-op",
                task.id,
                job.id,
            )
            return job
        stage.status = "failed"
        job.status = "failed"
        job.notes = f"Stage '{stage.agent_type}' errored: {(task.error_message or '')[:500]}"
        db.commit()
        return job

    stage.status = "completed"

    if stage.agent_type == "router":
        output = task.output_data or {}
        job.brand = job.brand or output.get("brand")
        job.content_type = job.content_type or output.get("content_type")
        _dispatch_stage(
            db,
            job,
            "writer",
            {
                "request": job.request,
                # A brand chosen by the person who created the job always wins;
                # the router's inference is only the fallback. Otherwise a job
                # created for MasterShield can be written as Klean Gutter and
                # then audited against MasterShield doctrine on the first pass.
                "brand": job.brand or output.get("brand"),
                "content_type": output.get("content_type"),
                "intent": output.get("intent"),
                "applicable_docs": output.get("applicable_docs") or [],
            },
        )

    elif stage.agent_type == "writer":
        auditor_input: dict = {
            "source_task_id": str(task.id),
            "brand": job.brand,
            "content_type": job.content_type,
        }
        if job.source_plan_id:
            plan = db.query(ExecutionPlanItem).filter(ExecutionPlanItem.id == job.source_plan_id).first()
            if plan and plan.full_plan_payload:
                # The auditor must see the same approved plan the writer did,
                # so plan drift is audited rather than guessed at.
                from app.services.analysis.handoff import plan_context_for_auditor

                auditor_input.update(plan_context_for_auditor(plan))
        _dispatch_stage(db, job, "auditor", auditor_input)

    elif stage.agent_type == "auditor":
        _handle_audit_result(db, job, task)

    db.commit()
    db.refresh(job)
    return job


def _writer_input_for_job(db: DBSession, job: AgentJob, feedback: str | None = None) -> dict:
    """Writer input for a revision/retry, preserving plan-origin context."""
    if job.source_plan_id:
        from app.services.analysis.handoff import build_writer_input, validate_plan_for_handoff

        plan = db.query(ExecutionPlanItem).filter(ExecutionPlanItem.id == job.source_plan_id).first()
        if plan is None:
            raise ValueError(
                f"Job {job.id} is linked to execution plan {job.source_plan_id}, "
                "but that plan no longer exists."
            )
        full_plan = validate_plan_for_handoff(plan)
        return build_writer_input(plan, full_plan, revision_feedback=feedback)

    router_output = _router_output(db, job) or {}
    input_data = {
        "request": job.request,
        "brand": job.brand,
        "content_type": job.content_type,
        "applicable_docs": router_output.get("applicable_docs") or [],
    }
    if feedback:
        input_data["revision_feedback"] = feedback
    return input_data


def _handle_audit_result(db: DBSession, job: AgentJob, task: AgentTask) -> None:
    output = (task.output_data or {}).get("output") or {}
    verdict = output.get("verdict")

    if verdict in ("pass", "pass_with_notes"):
        job.status = "awaiting_approval"
        return

    # FAIL -> revision loop.
    if job.revision_count < job.max_revisions:
        job.revision_count += 1
        feedback = _format_findings(output.get("findings") or [])
        _dispatch_stage(
            db,
            job,
            "writer",
            _writer_input_for_job(db, job, feedback=feedback),
            feedback=feedback,
        )
    else:
        job.status = "failed"
        job.notes = (
            f"Audit returned FAIL after {job.max_revisions} revision(s). "
            "Escalated for human review. Last findings: "
            + _format_findings(output.get("findings") or [])[:800]
        )


def _format_findings(findings: list[dict]) -> str:
    lines = []
    for f in findings:
        lines.append(
            f"- [{f.get('severity', 'minor')}/{f.get('status', 'warn')}] "
            f"{f.get('check', 'unnamed check')}: {f.get('notes', '')}"
        )
    return "\n".join(lines) or "(no findings provided)"


def _router_output(db: DBSession, job: AgentJob) -> dict | None:
    stage = (
        db.query(JobStage)
        .filter(JobStage.job_id == job.id, JobStage.agent_type == "router")
        .order_by(JobStage.sequence.desc())
        .first()
    )
    if not stage or not stage.task_id:
        return None
    task = db.query(AgentTask).filter(AgentTask.id == stage.task_id).first()
    return task.output_data if task else None


def approve_job(db: DBSession, job: AgentJob) -> AgentJob:
    if job.status != "awaiting_approval":
        raise ValueError(f"Job is not awaiting approval (status: {job.status})")
    job.status = "approved"
    db.commit()
    db.refresh(job)
    return job


def cancel_job(db: DBSession, job: AgentJob) -> AgentJob:
    if job.status not in ("running", "awaiting_approval", "failed"):
        raise ValueError(f"Job cannot be cancelled from status: {job.status}")
    job.status = "cancelled"
    db.commit()
    db.refresh(job)
    return job


RETRYABLE_STATUSES = ("failed", "cancelled")


def retry_job(db: DBSession, job: AgentJob) -> AgentJob:
    """Re-dispatch a failed/cancelled job as a fresh pipeline run.

    The original stages are preserved as history (old ``failed`` stages become
    ``skipped``); a brand-new chain (router -> writer -> auditor) is appended at
    the next sequence numbers so ``uq_job_stages_job_sequence`` is respected.
    """
    if job.status not in RETRYABLE_STATUSES:
        raise ValueError(f"Job cannot be retried from status: {job.status}")

    # In-flight guard: a job can land in "failed" via the sweeper while its
    # original Celery task is STILL executing on a live worker. Retrying would
    # dispatch a second router stage -> concurrent agents + double advance_job
    # routing. Refuse rather than double-spend.
    running = (
        db.query(AgentTask)
        .join(JobStage, JobStage.task_id == AgentTask.id)
        .filter(JobStage.job_id == job.id, AgentTask.status == "running")
        .first()
    )
    if running is not None:
        raise ValueError(f"Job has a task still in flight (task {running.id}); refusing to double-dispatch")

    # Build the first input before mutating job state: if the linked plan is
    # no longer eligible, the job must stay failed/cancelled, not left
    # "running" with nothing dispatched.
    plan_input = _writer_input_for_job(db, job) if job.source_plan_id else None

    # Preserve history: prior failed stages stay as rows but read as skipped in
    # the timeline, so the fresh run reads cleanly.
    db.query(JobStage).filter(JobStage.job_id == job.id, JobStage.status == "failed").update(
        {"status": "skipped"}, synchronize_session=False
    )
    job.status = "running"
    job.revision_count = 0
    job.notes = None
    db.commit()

    if plan_input is not None:
        # Plan-origin jobs restart at the writer with the same approved plan;
        # never re-run the router, whose classification could drift from the
        # plan a human already approved.
        _dispatch_stage(db, job, "writer", plan_input)
    else:
        _dispatch_stage(
            db,
            job,
            "router",
            {
                "request": job.request,
            },
        )
    return job


def sweep_stale_tasks(
    db: DBSession,
    stale_after: timedelta = STALE_RUNNING_AFTER,
) -> dict:
    """Reclaim AgentTasks stuck in ``running`` and fail their jobs (Fix 5).

    With ``acks_late`` + ``reject_on_worker_lost`` Celery redelivers lost
    tasks, but ``worker_cancel_long_running_tasks_on_connection_loss`` revokes
    (never redelivers) the tasks of a worker that drops its connection, and a
    hard ``task_time_limit`` kill loses the message entirely. Either way a row
    is left permanently ``running`` with no completion — cleanly visible only
    by idleness. Celery's hard limit is 900s, so anything still running past
    ``stale_after`` (default 30 min) is a zombie.

    Each reclaimed task is marked ``failed`` (with the reason), then
    ``advance_job`` routes it: stage -> failed, job -> failed. Per-task commit
    keeps a later failure from losing earlier work.
    """
    cutoff = datetime.now(UTC) - stale_after
    stale_tasks = (
        db.query(AgentTask)
        .filter(
            AgentTask.status == "running",
            AgentTask.started_at < cutoff,
        )
        .all()
    )

    for task in stale_tasks:
        task.status = "failed"
        task.completed_at = datetime.now(UTC)
        task.error_message = (
            "sweeper: task stayed 'running' past "
            f"{int(stale_after.total_seconds())}s (celery hard limit is 1800s); "
            "marked failed and routed to job failure (worker loss / revocation)."
        )
        db.commit()
        try:
            advance_job(db, task)
        except Exception:
            logger.exception("sweep_stale_tasks: advance_job failed for task %s", task.id)

    db.commit()
    return {"stale_tasks": len(stale_tasks), "stale_after_seconds": int(stale_after.total_seconds())}
