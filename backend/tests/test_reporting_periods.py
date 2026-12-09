"""Regression tests: per-source reporting periods and AI Overview sampling context."""

from uuid import uuid4

from app.models import AnalysisKeywordSignal, AnalysisRun
from app.services.analysis.metrics import source_periods
from app.services.analysis.sources import SourceResult, _day_bounds, _iso_day
from app.services.serp_report import _empty_run, _sample_context

from tests.conftest import login


def _cov(status="ok", start=None, end=None, window="range", period="label"):
    return {
        "status": status,
        "period": period,
        "period_start": start,
        "period_end": end,
        "window_type": window,
        "collected_at": "2026-12-09T00:00:00+00:00",
        "count": 1,
        "note": "",
        "error": None,
        "totals": None,
    }


def test_coverage_includes_machine_readable_window():
    result = SourceResult(
        source_name="gsc", status="ok", period="2026-11-01 to 2026-11-28", rows=[],
        provenance="GSC", note="", period_start="2026-11-01", period_end="2026-11-28",
        window_type="range",
    )
    coverage = result.coverage()
    assert coverage["period_start"] == "2026-11-01"
    assert coverage["period_end"] == "2026-11-28"
    assert coverage["window_type"] == "range"
    assert coverage["collected_at"]


def test_day_helpers_handle_dates_strings_and_junk():
    assert _iso_day("2026-11-05T10:00:00Z") == "2026-11-05"
    assert _iso_day("not a date") is None
    assert _iso_day(None) is None
    assert _day_bounds(["2026-11-05", None, "2026-10-01", "bad"]) == ("2026-10-01", "2026-11-05")
    assert _day_bounds([]) == (None, None)


def test_source_periods_flags_misaligned_windows():
    summary = source_periods({
        "gsc:a.com": _cov(start="2026-11-01", end="2026-11-28"),
        "ga4:a.com": _cov(start="2026-12-02", end="2026-12-08"),
        "visby:a.com": _cov(start=None, end=None, window=None, period="Visby snapshots"),
        "ahrefs:a.com": _cov(status="disabled"),
    })
    assert summary["aligned"] is False
    assert summary["undated"] == ["visby"]
    assert summary["sources"]["gsc"][0]["period_start"] == "2026-11-01"
    assert summary["sources"]["ahrefs"][0]["status"] == "disabled"


def test_source_periods_aligned_and_unknown():
    same = source_periods({
        "gsc:a.com": _cov(start="2026-11-01", end="2026-11-28"),
        "calls:a.com": _cov(start="2026-11-01", end="2026-11-28"),
    })
    assert same["aligned"] is True
    assert source_periods({"gsc:a.com": _cov(start="2026-11-01", end="2026-11-28")})["aligned"] is None


def test_keyword_detail_and_stats_expose_periods(client, db_session, test_user):
    run = AnalysisRun(
        id=uuid4(), status="completed", started_by="admin", keyword_count=1,
        source_coverage={
            "gsc:mastershield.com": _cov(start="2026-11-01", end="2026-11-28"),
            "leads:mastershield.com": _cov(start="2026-12-02", end="2026-12-09"),
        },
    )
    db_session.add(run)
    db_session.flush()
    db_session.add(
        AnalysisKeywordSignal(
            id=uuid4(), run_id=run.id, keyword="gutter guard cost",
            domain="mastershield.com", brand="mastershield",
            revenue_signal="low", revenue_signal_reason="x", data_confidence="medium",
            gsc_clicks=3, gsc_impressions=40, leads_count=0,
        )
    )
    db_session.commit()
    login(client, "testwriter", "secret123")

    detail = client.get(
        f"/api/analysis/runs/{run.id}/keywords/gutter guard cost",
        params={"domain": "mastershield.com"},
    ).json()
    assert detail["gsc"]["period"]["period_start"] == "2026-11-01"
    assert detail["leads"]["period"]["period_end"] == "2026-12-09"

    stats = client.get(f"/api/analysis/runs/{run.id}/stats").json()
    assert stats["source_periods"]["aligned"] is False
    assert set(stats["source_periods"]["sources"]) == {"gsc", "leads"}


def test_serp_sample_context_reads_known_fields_only():
    assert _sample_context({"searchParameters": {"gl": "us", "hl": "en", "device": "mobile"}}) == {
        "location": "us", "language": "en", "device": "mobile",
    }
    assert _sample_context({"keyword": "x"}) == {"location": None, "language": None, "device": None}


def test_serp_empty_run_has_unknown_sample():
    run = _empty_run("2026-11-05 gutter guards", [])
    assert run["sample"]["provider"] == "SERP Drive analysis"
    assert run["sample"]["device"] is None
    assert run["sample"]["location"] is None
