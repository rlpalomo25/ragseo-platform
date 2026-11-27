from uuid import UUID

from app.models.audit import AuditLog
from app.models.job import AgentJob

from tests.conftest import login


def _auth_writer(client, test_user):
    resp = login(client, "testwriter", "secret123")
    assert resp.status_code == 200


def test_calendar_crud_and_range_filter(client, db_session, test_user):
    _auth_writer(client, test_user)

    create = client.post(
        "/api/calendar",
        json={
            "title": "Spring gutter guide",
            "brief": "Seasonal planning piece",
            "brand": "kleangutter",
            "content_type": "blog_post",
            "target_keyword": "spring gutter cleaning",
            "planned_date": "2026-11-10",
            "priority": "high",
        },
    )
    assert create.status_code == 201
    entry = create.json()
    assert entry["status"] == "planned"
    assert entry["brand"] == "kleangutter"

    listed = client.get("/api/calendar?from=2026-11-01&to=2026-11-30&brand=kleangutter")
    assert listed.status_code == 200
    ids = [e["id"] for e in listed.json()["entries"]]
    assert entry["id"] in ids

    outside = client.get("/api/calendar?from=2026-12-01&to=2026-12-31")
    assert outside.status_code == 200
    assert all(e["id"] != entry["id"] for e in outside.json()["entries"])

    patch = client.patch(
        f"/api/calendar/{entry['id']}",
        json={"status": "approved", "planned_date": "2026-11-12", "notes": "Ready for pipeline"},
    )
    assert patch.status_code == 200
    body = patch.json()
    assert body["status"] == "approved"
    assert body["planned_date"] == "2026-11-12"
    assert body["notes"] == "Ready for pipeline"

    db_session.expire_all()
    audits = (
        db_session.query(AuditLog).filter(AuditLog.action.in_(["calendar.create", "calendar.update"])).all()
    )
    assert {a.action for a in audits} == {"calendar.create", "calendar.update"}


def test_calendar_create_job_links_entry(client, db_session, test_user, monkeypatch):
    _auth_writer(client, test_user)
    dispatched = []

    def fake_delay(*args, **kwargs):
        dispatched.append(args)

    monkeypatch.setattr("app.tasks.run_agent_task.delay", fake_delay)

    create = client.post(
        "/api/calendar",
        json={
            "title": "MasterShield comparison refresh",
            "brief": "Update comparison page",
            "brand": "mastershield",
            "content_type": "comparison",
            "planned_date": "2026-11-15",
        },
    )
    entry_id = create.json()["id"]

    resp = client.post(f"/api/calendar/{entry_id}/create-job")
    assert resp.status_code == 200
    body = resp.json()
    assert body["job_id"]
    assert body["entry"]["job_id"] == body["job_id"]
    assert body["entry"]["status"] == "in_progress"
    assert body["entry"]["job_status"] == "running"
    assert len(dispatched) == 1

    job = db_session.query(AgentJob).filter(AgentJob.id == UUID(body["job_id"])).first()
    assert job is not None
    assert job.brand == "mastershield"
    assert job.content_type == "comparison"

    again = client.post(f"/api/calendar/{entry_id}/create-job")
    assert again.status_code == 409

    db_session.expire_all()
    audit = db_session.query(AuditLog).filter(AuditLog.action == "calendar.create_job").first()
    assert audit is not None
    assert str(job.id) in (audit.detail or "")


def test_calendar_requires_writer(client, db_session):
    resp = client.get("/api/calendar")
    assert resp.status_code == 401
