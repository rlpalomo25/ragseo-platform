"""DataForSEO: gating, response parsing, spend cap, snapshots and analysis feed."""

import json

import pytest

from app.config import get_settings
from app.models.dataforseo import DataForSeoSnapshot
from app.services import dataforseo_report
from app.services.analysis.sources import _dataforseo_adapter
from app.services.dataforseo_client import (
    DataForSeoApiError,
    DataForSeoBudgetExhausted,
    DataForSeoClient,
    DataForSeoNotReady,
)
from tests.conftest import login

LOGIN = "unit-test-login"
PASSWORD = "unit-test-password"


def enable(monkeypatch, **overrides):
    settings = get_settings()
    values = {
        "seo_sources_enabled": True,
        "dataforseo_enabled": True,
        "dataforseo_login": LOGIN,
        "dataforseo_password": PASSWORD,
        "dataforseo_domains": "mastershield.com,kleangutter.com",
        "dataforseo_keywords": "micro mesh gutter guards",
        "dataforseo_ranked_limit": 10,
        "dataforseo_history_months": 24,
        "dataforseo_max_cost_per_refresh": 1.0,
    }
    values.update(overrides)
    for key, value in values.items():
        monkeypatch.setattr(settings, key, value)
    return settings


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        return self._payload


def months(latest_year, latest_month, count, base):
    rows = []
    year, month = latest_year, latest_month
    for i in range(count):
        rows.append({"year": year, "month": month, "search_volume": base + i})
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return rows


def keyword_data(keyword, volume, cpc=4.5, difficulty=12, quarterly=0):
    return {
        "keyword": keyword,
        "keyword_info": {
            "last_updated_time": "2026-11-17 22:19:02 +00:00",
            "competition": 0.4699999988079071,
            "competition_level": "MEDIUM",
            "cpc": cpc,
            "search_volume": volume,
            "monthly_searches": months(2026, 10, 12, volume),
            "search_volume_trend": {"monthly": 0, "quarterly": quarterly, "yearly": 5},
        },
        "keyword_properties": {"keyword_difficulty": difficulty},
        "search_intent_info": {"main_intent": "commercial"},
    }


def ranked_item(keyword, volume, rank, url, etv):
    return {
        "keyword_data": keyword_data(keyword, volume),
        "ranked_serp_element": {
            "serp_item": {
                "type": "organic",
                "rank_group": rank,
                "rank_absolute": rank + 1,
                "url": url,
                "etv": etv,
            }
        },
    }


def envelope(result, cost=0.0105, code=20000, message="Ok."):
    return {
        "status_code": 20000,
        "status_message": "Ok.",
        "cost": cost,
        "tasks": [
            {
                "status_code": code,
                "status_message": message,
                "cost": cost,
                "result": [result] if result is not None else None,
            }
        ],
    }


RANKED = {
    "mastershield.com": {
        "total_count": 442,
        "metrics": {"organic": {"etv": 659.4, "pos_1": 11, "pos_2_3": 23, "pos_4_10": 226}},
        "items": [
            ranked_item("MasterShield Gutter Guards", 1300, 1, "https://mastershield.com/", 102.4),
            ranked_item("gutter guards", 74000, 8, "https://mastershield.com/guards/", 50.0),
        ],
    },
    "kleangutter.com": {
        "total_count": 90,
        "metrics": {"organic": {"etv": 40.1}},
        "items": [
            ranked_item("gutter guards", 74000, 15, "https://kleangutter.com/", 3.0),
        ],
    },
}


class Recorder:
    def __init__(self, overrides=None):
        self.calls = []
        self.overrides = overrides or {}

    def __call__(self, path, tasks):
        self.calls.append((path, tasks))
        if path in self.overrides:
            value = self.overrides[path]
            return value(tasks) if callable(value) else value
        if path == dataforseo_report.RANKED_PATH:
            return FakeResponse(envelope(RANKED[tasks[0]["target"]]))
        if path == dataforseo_report.OVERVIEW_PATH:
            items = [keyword_data(k, 8100, cpc=4.12, difficulty=3) for k in tasks[0]["keywords"]]
            return FakeResponse(envelope({"items": items}, cost=0.0121))
        raise AssertionError(path)


def make_client(recorder, settings=None, **kwargs):
    return DataForSeoClient(settings=settings, request_fn=recorder, retry_wait=lambda s: None, **kwargs)


def test_disabled_source_sends_nothing(monkeypatch):
    settings = enable(monkeypatch, dataforseo_enabled=False)
    recorder = Recorder()
    with pytest.raises(DataForSeoNotReady):
        make_client(recorder, settings).post(dataforseo_report.RANKED_PATH, [{}])
    settings.dataforseo_enabled = True
    settings.dataforseo_password = ""
    with pytest.raises(DataForSeoNotReady):
        make_client(recorder, settings).post(dataforseo_report.RANKED_PATH, [{}])
    assert recorder.calls == []


def test_report_parses_volume_history_cpc_competition_difficulty_and_positions(monkeypatch):
    settings = enable(monkeypatch)
    recorder = Recorder()
    client = make_client(recorder, settings)
    report = dataforseo_report.build_report(client, settings)

    paths = [path for path, _ in recorder.calls]
    assert paths == [
        dataforseo_report.RANKED_PATH,
        dataforseo_report.RANKED_PATH,
        dataforseo_report.OVERVIEW_PATH,
    ]
    first = recorder.calls[0][1][0]
    assert first["target"] == "mastershield.com"
    assert first["location_code"] == 2840 and first["language_code"] == "en"
    assert first["limit"] == 10

    by_key = {row["key"]: row for row in report["keywords"]}
    assert set(by_key) == {"gutter guards", "micro mesh gutter guards", "mastershield gutter guards"}
    guards = by_key["gutter guards"]
    assert guards["volume"] == 74000
    assert guards["cpc"] == 4.5
    assert guards["competition"] == 0.47
    assert guards["competition_level"] == "MEDIUM"
    assert guards["difficulty"] == 12
    assert guards["best_position"] == 8
    assert {p["domain"]: p["position"] for p in guards["positions"]} == {
        "mastershield.com": 8,
        "kleangutter.com": 15,
    }
    assert guards["sources"] == ["domain:mastershield.com", "domain:kleangutter.com"]
    # Monthly history is oldest first, labelled by month.
    assert guards["monthly_searches"][0]["month"] == "2025-11"
    assert guards["monthly_searches"][-1] == {"month": "2026-10", "volume": 74000}
    assert guards["trend"] == "stable"

    explicit = by_key["micro mesh gutter guards"]
    assert explicit["sources"] == ["explicit"]
    assert explicit["positions"] == [] and explicit["best_position"] is None
    assert explicit["volume"] == 8100

    # Volume is a 12-month average ending with the latest month.
    assert report["period_start"] == "2025-11-01"
    assert report["period_end"] == "2026-10-31"
    assert report["window_type"] == "range"
    assert report["attribution"] == "Data by DataForSEO"
    assert report["summary"]["cost_usd"] == pytest.approx(0.0105 * 2 + 0.0121)
    assert report["summary"]["api_calls"] == 3
    assert report["domain_summaries"][0]["total_ranked"] == 442
    # Sorted by volume, highest first.
    assert report["keywords"][0]["key"] == "gutter guards"


def test_explicit_keyword_already_ranked_is_not_bought_twice(monkeypatch):
    settings = enable(monkeypatch, dataforseo_keywords="Gutter Guards")
    recorder = Recorder()
    report = dataforseo_report.build_report(make_client(recorder, settings), settings)
    assert dataforseo_report.OVERVIEW_PATH not in [p for p, _ in recorder.calls]
    guards = next(r for r in report["keywords"] if r["key"] == "gutter guards")
    assert "explicit" in guards["sources"]


def test_auth_failure_aborts_with_clear_flag(monkeypatch):
    settings = enable(monkeypatch)
    recorder = Recorder(
        {
            dataforseo_report.RANKED_PATH: FakeResponse(
                {"status_code": 40100, "status_message": "You are not authorized", "cost": 0},
                status_code=401,
            )
        }
    )
    with pytest.raises(DataForSeoApiError) as info:
        dataforseo_report.build_report(make_client(recorder, settings), settings)
    assert info.value.auth_failed
    assert len(recorder.calls) == 1


def test_task_level_error_is_reported_per_domain(monkeypatch):
    settings = enable(monkeypatch, dataforseo_keywords="")

    def ranked(tasks):
        if tasks[0]["target"] == "kleangutter.com":
            return FakeResponse(envelope(None, cost=0, code=40501, message="Invalid Field: 'target'."))
        return FakeResponse(envelope(RANKED["mastershield.com"]))

    recorder = Recorder({dataforseo_report.RANKED_PATH: ranked})
    report = dataforseo_report.build_report(make_client(recorder, settings), settings)
    assert report["errors"] == [
        {"source": "Ranked keywords · kleangutter.com", "error": "Invalid Field: 'target'."}
    ]
    assert report["domain_summaries"][1]["error"]
    assert report["summary"]["keywords"] == 2


def test_spend_cap_stops_further_calls(monkeypatch):
    settings = enable(monkeypatch, dataforseo_max_cost_per_refresh=0.01)
    recorder = Recorder()
    report = dataforseo_report.build_report(make_client(recorder, settings), settings)
    # The first call (0.0105) crosses the 0.01 cap; nothing else is sent.
    assert len(recorder.calls) == 1
    assert any("cap" in e["error"] for e in report["errors"])


def test_server_errors_retry_then_succeed(monkeypatch):
    settings = enable(monkeypatch)
    responses = [FakeResponse({}, 503), FakeResponse(envelope({"items": []}))]
    client = make_client(lambda path, tasks: responses.pop(0), settings)
    result = client.post(dataforseo_report.OVERVIEW_PATH, [{"keywords": ["x"]}])
    assert result["result"] == {"items": []}
    assert client.calls == 1


def test_budget_error_type(monkeypatch):
    settings = enable(monkeypatch)
    client = make_client(Recorder(), settings, max_cost=0)
    with pytest.raises(DataForSeoBudgetExhausted):
        client.post(dataforseo_report.OVERVIEW_PATH, [{}])


def test_refresh_stores_snapshot_and_reads_are_free(db_session, client, admin_user, test_user, monkeypatch):
    settings = enable(monkeypatch)
    recorder = Recorder()
    monkeypatch.setattr(
        dataforseo_report,
        "DataForSeoClient",
        lambda settings=None: make_client(recorder, settings),
    )

    assert login(client, "testwriter", "secret123").status_code == 200
    assert client.get("/api/dataforseo/report").status_code == 404
    status = client.get("/api/dataforseo/report/status").json()
    assert status["ready"] is True and status["configured"] is True
    assert client.post("/api/dataforseo/report/refresh").status_code == 403
    assert recorder.calls == []

    assert login(client, "testadmin", "adminpass").status_code == 200
    refreshed = client.post("/api/dataforseo/report/refresh")
    assert refreshed.status_code == 200, refreshed.text
    body = refreshed.json()
    assert body["refreshed"] is True
    assert body["collected_at"] and body["snapshot_id"]
    assert len(recorder.calls) == 3
    assert db_session.query(DataForSeoSnapshot).count() == 1

    report = client.get("/api/dataforseo/report")
    assert report.status_code == 200
    assert report.json()["summary"]["keywords"] == 3
    assert len(recorder.calls) == 3  # reading did not call the API

    history = client.get("/api/dataforseo/report/history").json()["snapshots"]
    assert len(history) == 1 and history[0]["keyword_count"] == 3
    points = client.get("/api/dataforseo/keyword-history", params={"keyword": "Gutter Guards"}).json()
    assert points["points"][0]["volume"] == 74000

    # Credentials never leave the backend.
    for payload in (body, status, report.json(), history):
        text = json.dumps(payload)
        assert LOGIN not in text and PASSWORD not in text
    assert settings.dataforseo_password == PASSWORD


def test_refresh_reports_bad_credentials(db_session, client, admin_user, monkeypatch):
    settings = enable(monkeypatch)
    recorder = Recorder(
        {
            dataforseo_report.RANKED_PATH: FakeResponse(
                {"status_code": 40100, "status_message": "not authorized", "cost": 0}, 401
            )
        }
    )
    monkeypatch.setattr(
        dataforseo_report, "DataForSeoClient", lambda settings=None: make_client(recorder, settings)
    )
    assert login(client, "testadmin", "adminpass").status_code == 200
    response = client.post("/api/dataforseo/report/refresh")
    assert response.status_code == 502
    assert "api-access" in response.json()["detail"]
    assert db_session.query(DataForSeoSnapshot).count() == 0


def test_analysis_adapter_reads_latest_snapshot_with_period(db_session, monkeypatch):
    settings = enable(monkeypatch)
    report = dataforseo_report.build_report(make_client(Recorder(), settings), settings)
    db_session.add(
        DataForSeoSnapshot(
            location_code=2840, language_code="en", domains=report["domains"],
            keyword_count=3, cost_usd=0.03, report=report,
        )
    )
    db_session.flush()

    result = _dataforseo_adapter(db_session, "kleangutter.com")
    assert result.status == "ok"
    rows = {row.keyword: row.metrics for row in result.rows}
    # Klean Gutter ranks for "gutter guards"; the explicit market keyword is kept.
    assert set(rows) == {"gutter guards", "micro mesh gutter guards"}
    assert rows["gutter guards"]["best_position"] == 15
    assert rows["gutter guards"]["cpc"] == 4.5
    assert result.period_start == "2025-11-01"
    assert result.period_end == "2026-10-31"
    assert result.window_type == "range"
    assert result.provenance == "DataForSEO"

    mastershield = _dataforseo_adapter(db_session, "mastershield.com")
    assert {row.keyword for row in mastershield.rows} == {
        "gutter guards", "mastershield gutter guards", "micro mesh gutter guards"
    }


def test_analysis_adapter_without_snapshot(db_session, monkeypatch):
    enable(monkeypatch)
    assert _dataforseo_adapter(db_session, "mastershield.com").status == "empty"
    enable(monkeypatch, dataforseo_enabled=False)
    assert _dataforseo_adapter(db_session, "mastershield.com").status == "disabled"
