"""Writer/Auditor handoff from an approved Doc 153 Phase 2 full plan."""

from uuid import UUID

import pytest
from app.models.agent_task import AgentTask
from app.models.job import AgentJob, JobStage
from app.services.agents import writer as writer_module
from app.services.agents.writer import run_writer
from app.services.analysis.handoff import PlanHandoffError
from app.services.orchestrator import (
    advance_job,
    create_job_from_plan,
    retry_job,
)

from tests.test_execution_plan import _seed_plan, _skeleton
from tests.test_full_execution_plan import _full_plan_payload


@pytest.fixture(autouse=True)
def no_celery(monkeypatch):
    """Stage dispatch must not hit Redis in unit tests."""
    recorded = []
    monkeypatch.setattr(
        "app.tasks.run_agent_task.delay",
        lambda *args, **kwargs: recorded.append(args),
    )
    return recorded


WRITER_OUTPUT = {
    "agent": "writer",
    "output": {
        "title": "T",
        "meta_title": "MT",
        "meta_description": "MD",
        "content_markdown": "# T\n\nDraft.",
    },
}

AUDIT_FAIL = {
    "agent": "auditor",
    "output": {
        "verdict": "fail",
        "summary": "Needs work.",
        "findings": [
            {"check": "H2 order", "severity": "major", "status": "fail", "notes": "Restore plan order."}
        ],
    },
}


def _approved_plan(
    db,
    *,
    plan_status: str = "approved",
    human_status: str = "approved",
    with_payload: bool = True,
):
    skeleton = _skeleton()
    run, plan = _seed_plan(db, brand="MasterShield", skeleton=skeleton)
    plan.plan_status = plan_status
    plan.human_approval_status = human_status
    plan.full_plan_payload = _full_plan_payload(skeleton) if with_payload else None
    db.commit()
    db.refresh(plan)
    return run, plan


def _latest_stage(db, job: AgentJob, agent_type: str | None = None) -> JobStage:
    query = db.query(JobStage).filter(JobStage.job_id == job.id)
    if agent_type:
        query = query.filter(JobStage.agent_type == agent_type)
    return query.order_by(JobStage.sequence.desc()).first()


def _stage_task(db, stage: JobStage) -> AgentTask:
    return db.query(AgentTask).filter(AgentTask.id == stage.task_id).first()


def _complete_stage(db, job: AgentJob, output: dict) -> AgentJob:
    stage = _latest_stage(db, job)
    task = _stage_task(db, stage)
    task.status = "completed"
    task.output_data = output
    db.commit()
    return advance_job(db, task)


# ---------------------------------------------------------------------------
# Creation gate
# ---------------------------------------------------------------------------


def test_approved_plan_starts_at_writer_with_the_plan(db_session, test_user):
    _, plan = _approved_plan(db_session)

    job = create_job_from_plan(db_session, created_by=test_user.id, plan=plan)

    assert job.source_plan_id == plan.id
    assert job.brand == "MasterShield"
    assert job.content_type == "pricing"
    assert plan.skeleton["h1"] in job.request

    stage = _latest_stage(db_session, job)
    assert stage.agent_type == "writer"
    assert stage.sequence == 1

    writer_input = _stage_task(db_session, stage).input_data
    assert writer_input["execution_plan_id"] == plan.execution_plan_id
    assert writer_input["execution_plan"]["structure"]["h1"] == plan.skeleton["h1"]
    assert writer_input["execution_plan_locked"]["meta_title"] == plan.skeleton["meta_title"]
    assert writer_input["canonical_url"] == "/gutter-guard-cost"


def test_non_approved_plan_is_refused(db_session, test_user):
    _, plan = _approved_plan(db_session, plan_status="pending_sot")

    with pytest.raises(PlanHandoffError, match="not 'approved'"):
        create_job_from_plan(db_session, created_by=test_user.id, plan=plan)

    assert db_session.query(AgentJob).count() == 0


def test_plan_without_human_approval_is_refused(db_session, test_user):
    _, plan = _approved_plan(db_session, human_status="rejected")

    with pytest.raises(PlanHandoffError, match="human approval"):
        create_job_from_plan(db_session, created_by=test_user.id, plan=plan)


def test_plan_without_full_payload_is_refused(db_session, test_user):
    _, plan = _approved_plan(db_session, with_payload=False)

    with pytest.raises(PlanHandoffError, match="no full plan payload"):
        create_job_from_plan(db_session, created_by=test_user.id, plan=plan)


def test_duplicate_active_job_is_refused(db_session, test_user):
    _, plan = _approved_plan(db_session)
    create_job_from_plan(db_session, created_by=test_user.id, plan=plan)

    with pytest.raises(PlanHandoffError, match="already has a job"):
        create_job_from_plan(db_session, created_by=test_user.id, plan=plan)


def test_plan_can_start_a_new_job_after_the_first_is_approved(db_session, test_user):
    _, plan = _approved_plan(db_session)
    first = create_job_from_plan(db_session, created_by=test_user.id, plan=plan)
    first.status = "approved"
    db_session.commit()

    second = create_job_from_plan(db_session, created_by=test_user.id, plan=plan)

    assert second.id != first.id
    assert second.source_plan_id == plan.id


# ---------------------------------------------------------------------------
# Orchestration keeps the plan on every writer/auditor path
# ---------------------------------------------------------------------------


def test_auditor_receives_the_approved_plan(db_session, test_user):
    _, plan = _approved_plan(db_session)
    job = create_job_from_plan(db_session, created_by=test_user.id, plan=plan)

    job = _complete_stage(db_session, job, WRITER_OUTPUT)

    audit_stage = _latest_stage(db_session, job, "auditor")
    audit_input = _stage_task(db_session, audit_stage).input_data
    assert audit_input["execution_plan_id"] == plan.execution_plan_id
    assert audit_input["execution_plan"]["structure"]["h1"] == plan.skeleton["h1"]


def test_revision_writer_keeps_the_approved_plan(db_session, test_user):
    _, plan = _approved_plan(db_session)
    job = create_job_from_plan(db_session, created_by=test_user.id, plan=plan)

    _complete_stage(db_session, job, WRITER_OUTPUT)
    job = _complete_stage(db_session, job, AUDIT_FAIL)

    revision_stage = _latest_stage(db_session, job, "writer")
    revision_input = _stage_task(db_session, revision_stage).input_data
    assert revision_input["execution_plan_id"] == plan.execution_plan_id
    assert "Restore plan order" in revision_input["revision_feedback"]


def test_retry_restarts_plan_job_at_writer_not_router(db_session, test_user):
    _, plan = _approved_plan(db_session)
    job = create_job_from_plan(db_session, created_by=test_user.id, plan=plan)

    job.status = "failed"
    db_session.commit()
    job = retry_job(db_session, job)

    retry_stage = _latest_stage(db_session, job)
    assert retry_stage.agent_type == "writer"
    retry_input = _stage_task(db_session, retry_stage).input_data
    assert retry_input["execution_plan_id"] == plan.execution_plan_id


# ---------------------------------------------------------------------------
# Writer binds the plan's locked meta fields
# ---------------------------------------------------------------------------


def test_writer_overrides_meta_with_locked_plan_fields(db_session, monkeypatch):
    _, plan = _approved_plan(db_session)
    response = (
        "===RAGSEO_META===\n"
        '{"title": "Model Title", "meta_title": "Model Meta", '
        '"meta_description": "Description", "archetype": "buyer_guide", '
        '"content_type": "comparison", "brand": "mastershield"}\n'
        "===RAGSEO_CONTENT===\n# Model Title\n\nBody.\n"
    )
    monkeypatch.setattr(writer_module, "call_llm", lambda **kw: response)

    result = run_writer(
        db_session,
        {
            "request": "Write the approved plan",
            "brand": "MasterShield",
            "content_type": "comparison",
            "execution_plan_id": plan.execution_plan_id,
            "execution_plan": plan.full_plan_payload,
            "execution_plan_locked": {
                "h1": plan.skeleton["h1"],
                "meta_title": plan.skeleton["meta_title"],
            },
            "canonical_url": plan.canonical_url,
        },
    )

    assert result["output"]["title"] == plan.skeleton["h1"]
    assert result["output"]["meta_title"] == plan.skeleton["meta_title"]
    assert result["output"]["execution_plan_id"] == plan.execution_plan_id


def test_writer_refuses_unapproved_or_forged_plan(db_session, monkeypatch):
    _, plan = _approved_plan(db_session, plan_status="pending_sot")
    monkeypatch.setattr(writer_module, "call_llm", lambda **kw: (_ for _ in ()).throw(AssertionError))

    with pytest.raises(ValueError, match="not approved"):
        run_writer(
            db_session,
            {
                "request": "Write the plan",
                "execution_plan_id": plan.execution_plan_id,
                "execution_plan": plan.full_plan_payload,
            },
        )

    _, approved = _approved_plan(db_session)
    forged = dict(approved.full_plan_payload)
    forged["structure"] = {**forged["structure"], "h1": "Forged H1"}
    with pytest.raises(ValueError, match="does not match"):
        run_writer(
            db_session,
            {
                "request": "Write the plan",
                "execution_plan_id": approved.execution_plan_id,
                "execution_plan": forged,
            },
        )


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------


def test_create_job_endpoint(client, db_session, test_user):
    from tests.conftest import login

    run, plan = _approved_plan(db_session)
    login(client, "testwriter", "secret123")

    response = client.post(f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/create-job")

    assert response.status_code == 201
    body = response.json()
    assert body["source_plan_id"] == str(plan.id)
    assert body["plan_status"] == "approved"
    job = db_session.query(AgentJob).filter(AgentJob.id == UUID(body["job_id"])).first()
    assert job is not None
    assert _latest_stage(db_session, job).agent_type == "writer"


def test_create_job_endpoint_rejects_unapproved_plan(client, db_session, test_user):
    from tests.conftest import login

    run, plan = _approved_plan(db_session, plan_status="pending_sot")
    login(client, "testwriter", "secret123")

    response = client.post(f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/create-job")

    assert response.status_code == 409
    assert "not 'approved'" in response.json()["detail"]
