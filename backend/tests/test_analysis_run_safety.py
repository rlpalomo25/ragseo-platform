"""Analysis runs: visible while running, recorded on failure, never doubled."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.models import AnalysisRun
from app.services.analysis import overseer
from celery.exceptions import SoftTimeLimitExceeded


def _run(db, status="running", started_at=None):
    run = AnalysisRun(
        id=uuid4(),
        status=status,
        started_at=started_at or datetime.now(UTC),
        started_by="test",
        source_coverage={},
        keyword_count=0,
        high_revenue_count=0,
        near_page1_count=0,
        requires_review_count=0,
    )
    db.add(run)
    db.commit()
    return run


def test_second_run_is_refused_while_one_is_running(client, admin_user, db_session, monkeypatch):
    from app.routers import analysis as analysis_router

    from tests.conftest import login

    _run(db_session)
    queued = []
    monkeypatch.setattr(analysis_router.analysis_build, "delay", lambda **kw: queued.append(kw))
    login(client, "testadmin", "adminpass")
    response = client.post("/api/analysis/runs")
    assert response.status_code == 409
    assert queued == []


def test_stale_running_run_does_not_block(db_session):
    _run(db_session, started_at=datetime.now(UTC) - timedelta(hours=3))
    assert overseer.active_run(db_session) is None


def test_failed_run_is_recorded(db_session, monkeypatch):
    monkeypatch.setattr(overseer, "_ensure_context", lambda db: SimpleNamespace(id=None))
    monkeypatch.setattr(overseer, "_active_roster", lambda ctx: set())
    monkeypatch.setattr(overseer, "_priority_keywords", lambda ctx: set())

    def boom(db, domain):
        raise SoftTimeLimitExceeded()

    monkeypatch.setattr(overseer, "collect_all_sources", boom)
    with pytest.raises(SoftTimeLimitExceeded):
        overseer.run_analysis(db_session, started_by="test")
    runs = db_session.query(AnalysisRun).all()
    assert len(runs) == 1
    assert runs[0].status == "failed"


def test_task_limits_and_routes():
    from app import tasks
    from app.celery_app import celery_app

    assert tasks.analysis_build.soft_time_limit == tasks.ANALYSIS_SOFT_LIMIT
    assert tasks.run_agent_task.time_limit == tasks.AGENT_HARD_LIMIT
    routes = celery_app.conf.task_routes
    assert routes["analysis.build"]["queue"] == "analysis"
    assert routes["analysis.full_plan"]["queue"] == "analysis"
