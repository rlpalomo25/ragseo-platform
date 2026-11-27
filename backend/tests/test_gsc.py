"""Phase 1: GSC request contract, provenance and provisional/final separation."""

from datetime import date, timedelta
from pathlib import Path

from app.config import get_settings
from app.models.external import ApiSyncRun, MetricObservation, SearchConsoleDaily
from app.routers.gsc import router as gsc_router  # noqa: F401 -- registers routes for app import
from app.services.gsc_client import GscClient
from app.services.gsc_sync import ensure_properties, get_gsc_summary, sync_gsc_day
from tests.conftest import login

SITE = "sc-domain:example.com"
DAY = date(2026, 11, 20)


def enable_gsc(monkeypatch, tmp_path: Path | None = None):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", True)
    monkeypatch.setattr(settings, "gsc_enabled", True)
    monkeypatch.setattr(settings, "gsc_properties", SITE)
    credentials = tmp_path / "gsc.json" if tmp_path else Path("/app/app/config.py")
    if tmp_path:
        credentials.write_text("{}")
    monkeypatch.setattr(settings, "gsc_credentials_file", str(credentials))


class FakeClient:
    """No network: records every call, returns deterministic GSC-shaped rows."""

    def __init__(self, *, provisional_clicks: int = 5, final_clicks: int = 100):
        self.calls: list[dict] = []
        self.provisional_clicks = provisional_clicks
        self.final_clicks = final_clicks

    def query(self, site_url, day, *, dimensions=None, search_type="web", data_state="final"):
        self.calls.append(
            {
                "site_url": site_url,
                "day": str(day),
                "dimensions": list(dimensions or []),
                "search_type": search_type,
                "data_state": data_state,
            }
        )
        clicks = self.provisional_clicks if data_state == "all" else self.final_clicks
        if not dimensions:
            return {
                "rows": [{"clicks": clicks, "impressions": clicks * 10, "ctr": 0.1, "position": 2.5}],
                "metadata": {"responseAggregationType": "auto"},
                "first_incomplete_date": "2026-11-19" if data_state == "all" else None,
            }
        return {
            "rows": [
                {
                    "keys": [f"{dimensions[0]}-value"],
                    "clicks": 1,
                    "impressions": 10,
                    "ctr": 0.1,
                    "position": 3.0,
                }
            ],
            "metadata": {},
            "first_incomplete_date": None,
        }


def test_client_paginates_with_explicit_request_body(monkeypatch, tmp_path):
    enable_gsc(monkeypatch, tmp_path)
    monkeypatch.setattr(get_settings(), "gsc_row_limit", 2)
    bodies: list[dict] = []

    def query_fn(site_url, body):
        bodies.append(body)
        count = 2 if len(bodies) == 1 else 1
        return {"rows": [{"keys": [f"p{i}"], "clicks": i} for i in range(count)], "metadata": {}}

    client = GscClient(query_fn=query_fn)
    result = client.query(SITE, DAY, dimensions=["page"], search_type="web", data_state="final")

    assert len(result["rows"]) == 3
    assert [b["startRow"] for b in bodies] == [0, 2]
    assert all(b["startDate"] == b["endDate"] == DAY.isoformat() for b in bodies)
    assert all(b["type"] == "web" and b["dataState"] == "final" for b in bodies)
    assert all(b["rowLimit"] == 2 and b["dimensions"] == ["page"] for b in bodies)


def test_sync_is_idempotent_and_keeps_measured_kpis_clean(db_session, monkeypatch, tmp_path):
    enable_gsc(monkeypatch, tmp_path)
    ensure_properties(db_session)
    fake = FakeClient()

    first = sync_gsc_day(db_session, site_url=SITE, day=DAY, client=fake)
    second = sync_gsc_day(db_session, site_url=SITE, day=DAY, client=fake)

    assert first["rows"] == 5 and first["data_state"] == "final"
    assert second["skipped"] == "already_synced"
    assert db_session.query(SearchConsoleDaily).count() == 1
    assert db_session.query(ApiSyncRun).count() == 1
    observations = db_session.query(MetricObservation).all()
    assert len(observations) == 4
    assert all(row.is_estimate is False and row.signal_family == "measured" for row in observations)
    assert all(row.metric.endswith(".final") for row in observations)


def test_provisional_and_final_are_separate_rows(db_session, monkeypatch, tmp_path):
    enable_gsc(monkeypatch, tmp_path)
    ensure_properties(db_session)
    fake = FakeClient()

    provisional = sync_gsc_day(db_session, site_url=SITE, day=DAY, provisional=True, client=fake)
    final = sync_gsc_day(db_session, site_url=SITE, day=DAY, client=fake)

    assert provisional["data_state"] == "all" and final["data_state"] == "final"
    assert db_session.query(SearchConsoleDaily).count() == 2
    summary = get_gsc_summary(db_session, site_url=SITE, day=DAY)
    assert summary["finalized"]["clicks"] == 100
    assert summary["provisional"]["clicks"] == 5
    assert summary["provisional"]["first_incomplete_date"] == "2026-11-19"
    assert summary["note"].startswith("Page/query rows")


def test_kill_switch_prevents_any_client_call(db_session, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", False)
    monkeypatch.setattr(settings, "gsc_enabled", False)

    class ExplodingClient:
        def query(self, *args, **kwargs):
            raise AssertionError("client must not be called while disabled")

    result = sync_gsc_day(db_session, site_url=SITE, day=DAY, client=ExplodingClient())
    assert result["skipped"] == "disabled"
    assert db_session.query(ApiSyncRun).count() == 0


def test_admin_endpoints_are_role_gated(db_session, client, admin_user, test_user, monkeypatch, tmp_path):
    enable_gsc(monkeypatch, tmp_path)
    assert login(client, "testwriter", "secret123").status_code == 200
    assert client.get("/api/gsc/properties").status_code == 403

    assert login(client, "testadmin", "adminpass").status_code == 200
    seeded = client.post("/api/gsc/properties/seed", json={"discover": False})
    assert seeded.status_code == 200 and seeded.json()["seeded"] == 1

    class FakeSend:
        id = "task-123"

    sent = {}

    def send_task(name, args=None, **kwargs):
        sent["name"] = name
        sent["args"] = args
        return FakeSend()

    from app.routers.gsc import celery_app

    monkeypatch.setattr(celery_app, "send_task", send_task)
    queued = client.post(
        "/api/gsc/sync",
        json={"site_url": SITE, "day": DAY.isoformat(), "provisional": False},
    )
    assert queued.status_code == 202 and queued.json()["task_id"] == "task-123"
    assert sent["name"] == "gsc.daily_sync"
    assert sent["args"] == [SITE, DAY.isoformat(), False, "web"]

    summary = client.get(f"/api/gsc/summary?site_url={SITE}&day={DAY.isoformat()}")
    assert summary.status_code == 200 and summary.json()["finalized"] is None
