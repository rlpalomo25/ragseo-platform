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
