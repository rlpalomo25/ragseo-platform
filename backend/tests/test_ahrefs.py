"""Phase 3: Ahrefs v3 unit accounting, keyset paging and approval gates."""

from datetime import date
from pathlib import Path

from app.config import get_settings
from app.models.ahrefs import AhrefsRankSnapshot
from app.models.external import MetricObservation
from app.services.ahrefs_client import AhrefsClient, _units_cost
from app.services.ahrefs_sync import sync_rank_snapshot

from tests.conftest import login

DOMAIN = "example.com"
DAY = date(2026, 11, 20)


def enable_ahrefs(monkeypatch, tmp_path: Path, *, approved: bool = True):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", True)
    monkeypatch.setattr(settings, "ahrefs_enabled", True)
    monkeypatch.setattr(settings, "ahrefs_api_key", "test-key")
    monkeypatch.setattr(settings, "ahrefs_mirror_approved", approved)
    monkeypatch.setattr(settings, "ahrefs_monthly_unit_cap", 1000)
    return settings


def test_unit_floor_and_cache_accounting():
    assert _units_cost({"x-api-rows": "1", "x-api-units-cost-row": "0.1"}, {}) == 50
    assert _units_cost({"x-api-rows": "20", "x-api-units-cost-row": "10"}, {}) == 200
    assert _units_cost({"x-api-cache": "HIT", "x-api-rows": "20"}, {}) == 0
    assert _units_cost({"x-api-units-cost-total-actual": "75"}, {}) == 75


def test_keyset_pagination_uses_stable_order(monkeypatch, tmp_path):
    enable_ahrefs(monkeypatch, tmp_path)
    calls: list[dict] = []

    def request_fn(method, endpoint, params):
        calls.append(params)
        rows = (
            [{"keyword": "a", "sum_traffic": 90}, {"keyword": "b", "sum_traffic": 80}]
            if len(calls) == 1
            else [{"keyword": "c", "sum_traffic": 70}]
        )
        return _Response({"data": rows}, {"x-api-rows": str(len(rows)), "x-api-units-cost-row": "1"})

    client = AhrefsClient(request_fn=request_fn)
    result = client.paged(
        "/v3/site-explorer/refdomains",
        params={"target": DOMAIN, "select": ["sum_traffic"], "order_by": ["sum_traffic", "desc"], "limit": 2},
        order_field="sum_traffic",
    )

    assert len(result["rows"]) == 3
    assert "where" not in calls[0]
    assert calls[1]["where"] == {"field": "sum_traffic", "is": ["lt", 80]}
    assert result["units_cost"] >= 50


def test_budget_fails_closed(monkeypatch, tmp_path):
    settings = enable_ahrefs(monkeypatch, tmp_path)
    settings.ahrefs_monthly_unit_cap = 50
    client = AhrefsClient(request_fn=lambda *a, **k: _Response({"data": []}, {"x-api-rows": "10"}))
    client.get("/v3/rank-tracker/overview", {})
    from app.services.ahrefs_client import AhrefsBudgetExhausted

    try:
        client.get("/v3/rank-tracker/overview", {})
    except AhrefsBudgetExhausted:
        pass
    else:
        raise AssertionError("second call must fail at the cap")


class _Response:
    def __init__(self, payload, headers):
        self.payload = payload
        self.headers = headers
        self.status_code = 200
        self.text = ""

    def json(self):
        return self.payload


class FakeAhrefsClient:
    def __init__(self):
        self.calls = 0

    def get(self, endpoint, params):
        self.calls += 1
        return {
            "data": {
                "data": [
                    {"keyword": "plumber", "position": 4.5, "country": "us", "language": "en", "device": "desktop"}
                ]
            },
            "units_cost": 50,
            "rows": 1,
            "cache": "MISS",
            "endpoint": endpoint,
        }


def test_approval_gate_blocks_request(db_session, monkeypatch, tmp_path):
    enable_ahrefs(monkeypatch, tmp_path, approved=False)
    client = FakeAhrefsClient()
    result = sync_rank_snapshot(db_session, domain=DOMAIN, day=DAY, client=client)
    assert result["skipped"] == "not_approved"
    assert client.calls == 0


def test_snapshots_are_estimated_and_attributed(db_session, monkeypatch, tmp_path):
    enable_ahrefs(monkeypatch, tmp_path)
    result = sync_rank_snapshot(db_session, domain=DOMAIN, day=DAY, client=FakeAhrefsClient())
    assert result["attribution"] == "Data by Ahrefs"
    row = db_session.query(AhrefsRankSnapshot).one()
    assert row.is_estimate is True and row.signal_family == "estimated"
    observation = db_session.query(MetricObservation).one()
    assert observation.is_estimate is True and observation.metric == "ahrefs.position"
    assert observation.raw_payload["attribution"] == "Data by Ahrefs"


def test_admin_status_is_role_gated(db_session, client, admin_user, test_user, monkeypatch, tmp_path):
    enable_ahrefs(monkeypatch, tmp_path)
    assert login(client, "testwriter", "secret123").status_code == 200
    assert client.get("/api/ahrefs/status").status_code == 403
    assert login(client, "testadmin", "adminpass").status_code == 200
    response = client.get("/api/ahrefs/status")
    assert response.status_code == 200
    assert response.json()["approved"] is True
    assert response.json()["attribution"] == "Data by Ahrefs"


def test_report_keywords_interleave_domains_and_drive():
    from app.services import ahrefs_report

    domain_rows = [
        {
            "keyword": f"domain keyword {index}",
            "source": "domain:example.com",
            "domain": "example.com",
            "volume": index,
            "difficulty": 20,
            "best_position": index,
            "best_position_url": f"https://example.com/{index}",
            "traffic": index * 10,
        }
        for index in range(1, 10)
    ]
    drive_rows = [
        {"keyword": f"drive keyword {index}", "source": "drive"} for index in range(1, 4)
    ]
    # A keyword can be both a domain organic keyword and an existing Drive run.
    drive_rows.append({"keyword": "domain keyword 1", "source": "drive"})

    selected = ahrefs_report._select_keywords(
        domain_rows, drive_rows, ["explicit keyword"], limit=6
    )
    keywords = [item["keyword"] for item in selected]

    assert keywords[0] == "explicit keyword"
    assert any(keyword.startswith("drive keyword") for keyword in keywords)
    assert any(keyword.startswith("domain keyword") for keyword in keywords)
    assert len(keywords) == 6
    overlap = next(item for item in selected if item["keyword"] == "domain keyword 1")
    assert {"domain:example.com", "drive"} <= set(overlap["sources"])


def test_page_type_uses_the_root_of_the_hierarchy():
    from app.services import ahrefs_report

    summary = ahrefs_report._page_type_summary(
        [
            {"page_type": "/commercial/product"},
            {"page_type": "/commercial/category"},
        ]
    )
    assert summary["primary_type"] == "commercial"
    assert summary["confidence"] == "high"


def test_report_normalises_serp_rows():
    from app.services import ahrefs_report

    row = {
        "position": 3,
        "url": "https://www.example.com/page",
        "title": "Example page",
        "type": "organic, ai_overview",
        "page_type": "/informational/guide",
        "domain_rating": 71.5,
        "url_rating": 12,
        "backlinks": 100,
        "refdomains": 10,
        "traffic": 250,
        "top_keyword": "example",
        "top_keyword_volume": 1000,
        "value": 500,
        "update_date": "2026-11-30",
    }
    result = ahrefs_report._normalise_position(row, ["example.com"])

    assert result["domain"] == "example.com"
    assert result["is_target"] is True
    assert result["type"] == ["organic", "ai_overview"]
    assert result["domain_rating"] == 71.5
    assert result["position"] == 3


def test_report_reads_for_signed_in_users_and_refresh_is_admin_only(
    db_session, client, admin_user, test_user, monkeypatch, tmp_path
):
    from app.services import ahrefs_report

    enable_ahrefs(monkeypatch, tmp_path)
    payload = {"runs": [], "summary": {}, "errors": [], "attribution": "Data by Ahrefs"}
    monkeypatch.setattr(ahrefs_report, "build_report", lambda force=False: payload)

    assert login(client, "testwriter", "secret123").status_code == 200
    status = client.get("/api/ahrefs/report/status")
    assert status.status_code == 200
    assert status.json()["configured"] is True
    assert status.json()["country"] == "us"
    assert client.get("/api/ahrefs/report").status_code == 200
    assert client.post("/api/ahrefs/report/refresh").status_code == 403

    assert login(client, "testadmin", "adminpass").status_code == 200
    refresh = client.post("/api/ahrefs/report/refresh")
    assert refresh.status_code == 200
    assert refresh.json()["refreshed"] is True
