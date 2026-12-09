"""v1 golden path: approved plan -> writer -> auditor -> human approval -> Markdown.

This chains the API steps a person clicks through for one MasterShield article,
so a break anywhere between "Start writer draft" and the export shows up here.
"""

from uuid import UUID

from app.models.job import AgentJob

from tests.conftest import login
from tests.test_plan_handoff import (
    WRITER_OUTPUT,
    _approved_plan,
    _complete_stage,
    _latest_stage,
    no_celery,  # noqa: F401 - autouse fixture: stage dispatch must not hit Redis
)

AUDIT_PASS = {
    "agent": "auditor",
    "output": {"verdict": "pass", "summary": "Matches the approved plan.", "findings": []},
}


def test_approved_plan_becomes_an_exported_article(client, db_session, test_user):
    run, plan = _approved_plan(db_session)
    login(client, "testwriter", "secret123")

    created = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/create-job"
    )
    assert created.status_code == 201
    job = db_session.query(AgentJob).filter(AgentJob.id == UUID(created.json()["job_id"])).first()
    assert _latest_stage(db_session, job).agent_type == "writer"

    job = _complete_stage(db_session, job, WRITER_OUTPUT)
    assert _latest_stage(db_session, job).agent_type == "auditor"

    job = _complete_stage(db_session, job, AUDIT_PASS)
    assert job.status == "awaiting_approval"

    assert client.get(f"/api/jobs/{job.id}/export.md").status_code != 200

    approved = client.post(f"/api/jobs/{job.id}/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    exported = client.get(f"/api/jobs/{job.id}/export.md")
    assert exported.status_code == 200
    assert "# T" in exported.text
    assert "Draft." in exported.text
