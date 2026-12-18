"""Zeus mission view: aggregation, step derivation, chat job scoping."""

from uuid import UUID

from app.models import ChatThread
from app.models.agent_task import AgentTask
from app.models.job import AgentJob, JobStage
from app.services.agents.chat import build_chat_context
from app.services.zeus import mission_context_text, mission_for_job

from tests.conftest import login
from tests.test_plan_handoff import _approved_plan


def _stage(db, user, job, sequence, agent_type, output):
    task = AgentTask(
        agent_type=agent_type,
        status="completed",
        input_data={},
        output_data={"agent": agent_type, "output": output},
        created_by=user.id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    stage = JobStage(
        job_id=job.id,
        sequence=sequence,
        agent_type=agent_type,
        task_id=task.id,
        status="completed",
    )
    db.add(stage)
    db.commit()
    return stage


def _job_with_stages(db, user, **kwargs):
    job = AgentJob(
        title="Gutter Guard Cost Guide",
        request="Write the cost guide",
        brand="mastershield",
        status="awaiting_approval",
        created_by=user.id,
        **kwargs,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    _stage(
        db,
        user,
        job,
        1,
        "writer",
        {
            "content_markdown": "# Gutter Guard Cost\n\nDraft body.",
            "title": "Gutter Guard Cost",
        },
    )
    _stage(
        db,
        user,
        job,
        2,
        "auditor",
        {
            "verdict": "pass",
            "summary": "Matches the plan.",
            "findings": [],
        },
    )
    return job


def test_mission_aggregates_stages_draft_and_audit(db_session, test_user):
    job = _job_with_stages(db_session, test_user)
    mission = mission_for_job(db_session, job)

    assert mission["job"]["title"] == "Gutter Guard Cost Guide"
    assert mission["draft"]["markdown"].startswith("# Gutter Guard Cost")
    assert mission["audit"]["verdict"] == "pass"
    steps = {step["key"]: step for step in mission["steps"]}
    assert steps["writer"]["god"] == "Apollo"
    assert steps["writer"]["status"] == "done"
    assert steps["auditor"]["god"] == "Artemis"
    assert steps["approval"]["status"] == "active"  # awaiting_approval
    assert steps["approval"]["god"] == "Themis"
    # No linked plan: plan-dependent steps are unavailable, not fake-done.
    assert mission["plan"] is None
    assert steps["skeleton"]["status"] == "unavailable"
    assert steps["fullplan"]["status"] == "unavailable"


def test_mission_links_plan_and_analysis(db_session, test_user):
    _run, plan = _approved_plan(db_session)
    job = _job_with_stages(db_session, test_user, source_plan_id=plan.id)

    mission = mission_for_job(db_session, job)
    assert mission["plan"]["execution_plan_id"] == plan.execution_plan_id
    assert mission["plan"]["keyword"] == plan.keyword
    steps = {step["key"]: step for step in mission["steps"]}
    assert steps["skeleton"]["god"] == "Daedalus"
    assert steps["skeleton"]["status"] in ("done", "active", "pending")
    assert steps["fullplan"]["god"] == "Hephaestus"


def test_zeus_endpoints_require_auth_and_return_mission(client, db_session, test_user):
    job = _job_with_stages(db_session, test_user)
    assert client.get("/api/zeus/jobs").status_code == 401

    login(client, "testwriter", "secret123")
    listing = client.get("/api/zeus/jobs")
    assert listing.status_code == 200
    assert any(row["id"] == str(job.id) for row in listing.json()["jobs"])

    mission = client.get(f"/api/zeus/jobs/{job.id}")
    assert mission.status_code == 200
    assert mission.json()["draft"]["markdown"].startswith("# Gutter Guard Cost")
    assert client.get("/api/zeus/jobs/00000000-0000-0000-0000-000000000000").status_code == 404


def test_chat_thread_job_scope_injects_mission_context(client, db_session, test_user):
    job = _job_with_stages(db_session, test_user)
    login(client, "testwriter", "secret123")

    created = client.post(
        "/api/chat/threads",
        json={"agent_type": "writer", "job_id": str(job.id)},
    )
    assert created.status_code == 201
    payload = created.json()
    assert payload["job_id"] == str(job.id)
    assert payload["brand"] == "mastershield"  # inherited from the job

    thread = db_session.query(ChatThread).filter(ChatThread.id == UUID(payload["id"])).one()
    context = build_chat_context(db_session, thread, "Why did the auditor pass this?")
    assert context.context_status["job_id"] == str(job.id)
    assert context.context_status["brand_source"] == "job"
    assert "Zeus mission context" in context.reference_context
    assert "Gutter Guard Cost Guide" in context.reference_context

    text = mission_context_text(db_session, job.id)
    assert "Latest audit verdict: pass" in text


def test_recommendations_rank_by_score_and_link_plan(client, db_session, test_user):
    from uuid import uuid4

    from app.models.analysis import AnalysisKeywordSignal

    run, plan = _approved_plan(db_session)
    run.status = "completed"
    db_session.commit()

    def signal(keyword, rank_score, impressions):
        return AnalysisKeywordSignal(
            id=uuid4(),
            run_id=run.id,
            keyword=keyword,
            domain="mastershield.com",
            brand="mastershield",
            gsc_impressions=impressions,
            gsc_clicks=10,
            gsc_position=6.0,
            dataforseo_volume=5000,
            dataforseo_difficulty=20.0,
            revenue_signal="medium",
            revenue_signal_reason="Measured traffic exists.",
            data_confidence="high",
            rank_score=rank_score,
            analyst_insight="Strong near-page-1 candidate.",
        )

    db_session.add_all(
        [
            signal("obscure keyword", 5.0, 10),
            signal(plan.keyword.lower(), 99.0, 9000),
            AnalysisKeywordSignal(
                id=uuid4(),
                run_id=run.id,
                keyword="no demand keyword",
                domain="mastershield.com",
                brand="mastershield",
                gsc_impressions=2,
                gsc_clicks=0,
                revenue_signal="low",
                revenue_signal_reason="Insufficient data.",
                data_confidence="low",
                rank_score=100.0,
            ),
        ]
    )
    db_session.commit()

    login(client, "testwriter", "secret123")
    response = client.get("/api/zeus/recommendations?limit=10")
    assert response.status_code == 200
    body = response.json()
    assert body["run"]["id"] == str(run.id)
    recs = body["recommendations"]
    assert recs[0]["keyword"] == plan.keyword.lower()
    assert recs[0]["rank_score"] == 99.0
    assert recs[0]["analyst_insight"] == "Strong near-page-1 candidate."
    assert recs[0]["plan"]["execution_plan_id"] == plan.execution_plan_id
    assert recs[0]["plan"]["has_full_plan"] is True
    assert recs[1]["plan"] is None
    assert all(item["keyword"] != "no demand keyword" for item in recs)
    assert recs[0]["recommendation_tier"] == "measured_demand"


def _progress_run(db_session, status="running", with_signal=False, with_summary=False):
    from uuid import uuid4

    from app.models.analysis import AnalysisKeywordSignal, AnalysisRun

    run = AnalysisRun(id=uuid4(), status=status, started_by="test", keyword_count=0)
    db_session.add(run)
    db_session.commit()
    if with_signal:
        db_session.add(
            AnalysisKeywordSignal(
                id=uuid4(),
                run_id=run.id,
                keyword="gutter guards",
                domain="mastershield.com",
                brand="mastershield",
                revenue_signal="medium",
                revenue_signal_reason="x",
                data_confidence="high",
                rank_score=10.0,
            )
        )
        run.keyword_count = 1
    if with_summary:
        run.analyst_summary = "Summary written."
    db_session.commit()
    db_session.refresh(run)
    return run


def _stage_statuses(progress):
    return {stage["key"]: stage["status"] for stage in progress["stages"]}


def test_analysis_progress_running_derives_active_stage(db_session, test_user):
    from app.services.analysis.progress import run_progress

    run = _progress_run(db_session, status="running")
    progress = run_progress(db_session, run)
    statuses = _stage_statuses(progress)
    assert statuses["analyst"] == "active"
    assert statuses["summary"] == "pending"
    assert statuses["execution_plan"] == "pending"
    assert progress["stages_done"] == 0
    assert progress["run"]["signal_count"] == 0

    run2 = _progress_run(db_session, status="running", with_signal=True, with_summary=True)
    statuses2 = _stage_statuses(run_progress(db_session, run2))
    assert statuses2["analyst"] == "done"
    assert statuses2["summary"] == "done"
    assert statuses2["intel_pack"] == "active"


def test_analysis_progress_completed_missing_batch_is_unavailable(db_session, test_user):
    from app.services.analysis.progress import run_progress

    run = _progress_run(db_session, status="completed", with_signal=True, with_summary=True)
    statuses = _stage_statuses(run_progress(db_session, run))
    assert statuses["analyst"] == "done"
    assert statuses["intel_pack"] == "unavailable"
    assert statuses["execution_plan"] == "unavailable"


def test_analysis_progress_failed_run_marks_died_stage(db_session, test_user):
    from app.services.analysis.progress import run_progress

    run = _progress_run(db_session, status="failed")
    statuses = _stage_statuses(run_progress(db_session, run))
    assert statuses["analyst"] == "failed"
    assert statuses["summary"] == "pending"


def test_analysis_progress_endpoint(client, db_session, test_user):
    _progress_run(db_session, status="running")
    login(client, "testwriter", "secret123")
    response = client.get("/api/zeus/analysis-progress")
    assert response.status_code == 200
    body = response.json()
    assert body["run"]["status"] == "running"
    assert body["stages_total"] == 6
    assert body["stages"][0]["status"] == "active"


def test_chat_thread_unknown_job_is_404(client, db_session, test_user):
    login(client, "testwriter", "secret123")
    response = client.post(
        "/api/chat/threads",
        json={"agent_type": "writer", "job_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert response.status_code == 404
