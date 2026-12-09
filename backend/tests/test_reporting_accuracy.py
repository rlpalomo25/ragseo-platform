"""Regression tests for reporting accuracy: weighted position and real zeros."""

from types import SimpleNamespace
from uuid import uuid4

from app.models import AnalysisKeywordSignal, AnalysisRun
from app.services.analysis.metrics import weighted_avg_position

from tests.conftest import login


def _kw(position, impressions):
    return SimpleNamespace(gsc_position=position, gsc_impressions=impressions)


def test_weighted_avg_position_uses_impressions():
    # Simple mean would be 25.5; GSC-style weighting is dominated by the big keyword.
    avg, count = weighted_avg_position([_kw(1.0, 9_000), _kw(50.0, 1_000)])
    assert avg == 5.9
    assert count == 2


def test_weighted_avg_position_skips_missing_and_zero_impressions():
    avg, count = weighted_avg_position([_kw(3.0, 100), _kw(None, 500), _kw(80.0, None), _kw(90.0, 0)])
    assert avg == 3.0
    assert count == 1


def test_weighted_avg_position_none_when_no_evidence():
    assert weighted_avg_position([_kw(None, None), _kw(4.0, 0)]) == (None, 0)


def _run_with_keyword(db_session, **signal_fields):
    run = AnalysisRun(id=uuid4(), status="completed", started_by="admin", keyword_count=1)
    db_session.add(run)
    db_session.flush()
    db_session.add(
        AnalysisKeywordSignal(
            id=uuid4(),
            run_id=run.id,
            keyword="gutter guard cost",
            domain="mastershield.com",
            brand="mastershield",
            revenue_signal="low",
            revenue_signal_reason="No lead or call evidence.",
            data_confidence="medium",
            **signal_fields,
        )
    )
    db_session.commit()
    return run


def test_keyword_detail_keeps_measured_zeros(client, db_session, test_user):
    run = _run_with_keyword(
        db_session,
        gsc_clicks=0,
        gsc_impressions=0,
        ga4_sessions=0,
        ga4_conversions=0,
        serp_our_position=0,
        ahrefs_volume=0,
        ahrefs_difficulty=0,
        ubersuggest_volume=0,
        visby_ai_visibility=0,
        visby_citation_count=0,
        leads_count=0,
        calls_count=0,
    )
    login(client, "testwriter", "secret123")
    response = client.get(
        f"/api/analysis/runs/{run.id}/keywords/gutter guard cost",
        params={"domain": "mastershield.com"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["gsc"]["clicks"] == 0
    assert body["gsc"]["impressions"] == 0
    assert body["ga4"]["sessions"] == 0
    assert body["serp"]["our_position"] == 0
    assert body["ahrefs"]["volume"] == 0
    assert body["ubersuggest"]["volume"] == 0
    assert body["visby"]["citation_count"] == 0
    assert body["leads"]["count"] == 0
    assert body["calls"]["count"] == 0


def test_keyword_detail_still_omits_missing_sources(client, db_session, test_user):
    run = _run_with_keyword(db_session)
    login(client, "testwriter", "secret123")
    response = client.get(
        f"/api/analysis/runs/{run.id}/keywords/gutter guard cost",
        params={"domain": "mastershield.com"},
    )
    assert response.status_code == 200
    body = response.json()
    for source in ("gsc", "ga4", "serp", "ahrefs", "ubersuggest", "visby", "leads", "calls"):
        assert body[source] is None


def test_run_stats_reports_weighted_position(client, db_session, test_user):
    run = AnalysisRun(id=uuid4(), status="completed", started_by="admin", keyword_count=2)
    db_session.add(run)
    db_session.flush()
    for keyword, position, impressions in (("a", 1.0, 9_000), ("b", 50.0, 1_000)):
        db_session.add(
            AnalysisKeywordSignal(
                id=uuid4(),
                run_id=run.id,
                keyword=keyword,
                domain="mastershield.com",
                brand="mastershield",
                revenue_signal="low",
                revenue_signal_reason="No lead or call evidence.",
                data_confidence="medium",
                gsc_position=position,
                gsc_impressions=impressions,
            )
        )
    db_session.commit()
    login(client, "testwriter", "secret123")
    body = client.get(f"/api/analysis/runs/{run.id}/stats").json()
    assert body["avg_position"] == 5.9
    assert body["avg_position_method"] == "impressions_weighted_tracked_keywords"
    assert body["avg_position_keyword_count"] == 2
