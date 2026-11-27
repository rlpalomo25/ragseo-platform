"""Phase 2: GA4 quota, 403, quality flags, realtime isolation and idempotency."""

from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config import get_settings
from app.models.external import ApiSyncRun, MetricObservation
from app.models.ga4 import Ga4Connection, Ga4DailyMetric, Ga4RealtimeSnapshot
from app.services.ga4_client import Ga4ApiError, Ga4Client
from app.services.ga4_sync import capture_realtime, ensure_connections, get_ga4_summary, sync_ga4_day
from tests.conftest import login

PROPERTY = "123456789"
DAY = date(2026, 11, 20)


def enable_ga4(monkeypatch, tmp_path: Path):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", True)
    monkeypatch.setattr(settings, "ga4_enabled", True)
    monkeypatch.setattr(settings, "ga4_property_ids", PROPERTY)
    monkeypatch.setattr(settings, "ga4_credentials_file", str(tmp_path / "ga4.json"))
    (tmp_path / "ga4.json").write_text("{}")


def report(rows, dimensions, metrics, *, quota=None, metadata=None):
    return {
        "rows": [
            {"dimensions": [str(value) for value in dims], "metrics": [str(value) for value in values]}
            for dims, values in rows
        ],
        "metadata": metadata or {},
        "property_quota": quota or {"tokens_per_day": {"consumed": 1, "remaining": 9999}},
        "quota": quota or {"tokens_per_day": {"consumed": 1, "remaining": 9999}},
        "dimensions": dimensions,
        "metrics": metrics,
        "row_count": len(rows),
        "sampled": bool(metadata and metadata.get("sampling_metadatas")),
        "thresholded": bool(metadata and "threshold" in str(metadata).lower()),
        "has_other_row": any("(other)" in row[0] for row in rows),
        "currency": (metadata or {}).get("currency"),
        "time_zone": (metadata or {}).get("time_zone"),
    }


class FakeClient:
    def __init__(self, *, other_row: bool = False):
        self.calls: list[dict] = []
        self.other_row = other_row

    def supported_metrics(self):
        return {"sessions", "totalUsers", "screenPageViews", "eventCount", "keyEvents"}

    def run_report(self, **kwargs):
        self.calls.append(kwargs)
        day = kwargs["start_date"].isoformat() if hasattr(kwargs["start_date"], "isoformat") else kwargs["start_date"]
        if not kwargs["dimensions"]:
            return report(
                [([], ["100", "80", "250", "12", "3"])],
                [],
                kwargs["metrics"],
                quota={"tokens_per_day": {"consumed": 2, "remaining": 9998}},
            )
        detail = [(["2026-11-20", "session_start"], ["10", "5"])]
        if self.other_row:
            detail.append(([day, "(other)"], ["2", "1"]))
        return report(
            detail,
            kwargs["dimensions"],
            kwargs["metrics"],
            metadata={
                "sampling_metadatas": [{"samplesReadCounts": ["100"]}],
                "thresholded": True,
                "currency": "USD",
                "time_zone": "America/Los_Angeles",
            },
        )

    def run_realtime_report(self, **kwargs):
        self.calls.append(kwargs)
        return report([([], ["7", "9"])], [], kwargs["metrics"])


def test_client_sends_quota_flag_and_caps_dimensions(monkeypatch, tmp_path):
    enable_ga4(monkeypatch, tmp_path)
    seen: list[dict] = []

    def report_fn(request):
        seen.append(request)
        return {"rows": [], "property_quota": {"tokens_per_day": {"consumed": 1}}}

    client = Ga4Client(PROPERTY, report_fn=report_fn)
    result = client.run_report(start_date=DAY, end_date=DAY, dimensions=["date"], metrics=["sessions"])

    assert seen[0]["return_property_quota"] is True
    assert seen[0]["date_ranges"][0]["start_date"] == DAY.isoformat()
    assert seen[0]["dimensions"] == [{"name": "date"}]
    assert result["quota"]["tokens_per_day"]["consumed"] == 1

    with pytest.raises(Ga4ApiError):
        client.run_report(
            start_date=DAY,
            end_date=DAY,
            dimensions=[f"dim{i}" for i in range(10)],
            metrics=["sessions"],
        )


def test_403_is_not_retried(monkeypatch, tmp_path):
    enable_ga4(monkeypatch, tmp_path)
    calls: list[dict] = []

    def failing(request):
        calls.append(request)
        raise Ga4ApiError("permission denied", status=403, reason="permission_denied")

    client = Ga4Client(PROPERTY)
    client._service = SimpleNamespace(run_report=failing)
    with pytest.raises(Ga4ApiError) as exc:
        client.run_report(start_date=DAY, end_date=DAY, metrics=["sessions"])

    assert exc.value.status == 403
    assert len(calls) == 1


def test_sync_is_idempotent_with_quality_flags(db_session, monkeypatch, tmp_path):
    enable_ga4(monkeypatch, tmp_path)
    ensure_connections(db_session)
    fake = FakeClient(other_row=True)

    first = sync_ga4_day(db_session, property_id=PROPERTY, day=DAY, client=fake)
    second = sync_ga4_day(db_session, property_id=PROPERTY, day=DAY, client=fake)

    assert first["sampled"] is True and first["thresholded"] is True and first["has_other_row"] is True
    assert second["skipped"] == "already_synced"
    row = db_session.query(Ga4DailyMetric).one()
    assert row.sessions == 100 and row.key_events == 3 and row.currency == "USD"
    assert row.time_zone == "America/Los_Angeles"
    assert row.sampled and row.thresholded and row.has_other_row
    assert db_session.query(ApiSyncRun).count() == 1

    observations = db_session.query(MetricObservation).all()
    assert all(item.is_estimate is False and item.signal_family == "measured" for item in observations)
    assert all(not item.metric.startswith("leads") for item in observations)
    assert any(item.metric == "ga4.key_events.final" for item in observations)

    summary = get_ga4_summary(db_session, property_id=PROPERTY, day=DAY)
    assert summary["finalized"]["sessions"] == 100
    assert summary["provisional"] is None
    assert summary["note"].startswith("Realtime snapshots")


def test_realtime_never_enters_history(db_session, monkeypatch, tmp_path):
    enable_ga4(monkeypatch, tmp_path)
    ensure_connections(db_session)
    fake = FakeClient()

    result = capture_realtime(db_session, property_id=PROPERTY, client=fake)

    assert result["active_users"] == 7
    assert db_session.query(Ga4RealtimeSnapshot).count() == 1
    assert db_session.query(Ga4DailyMetric).count() == 0
    assert db_session.query(MetricObservation).count() == 0


def test_admin_endpoints_are_role_gated(db_session, client, admin_user, test_user, monkeypatch, tmp_path):
    enable_ga4(monkeypatch, tmp_path)
    assert login(client, "testwriter", "secret123").status_code == 200
    assert client.get("/api/ga4/connections").status_code == 403

    assert login(client, "testadmin", "adminpass").status_code == 200
    seeded = client.post("/api/ga4/connections/seed", json={})
    assert seeded.status_code == 200 and seeded.json()["seeded"] == 1

    class FakeSend:
        id = "ga4-task-1"

    sent: dict = {}

    def send_task(name, args=None, **kwargs):
        sent["name"] = name
        sent["args"] = args
        return FakeSend()

    from app.routers.ga4 import celery_app

    monkeypatch.setattr(celery_app, "send_task", send_task)
    queued = client.post(
        "/api/ga4/sync",
        json={"property_id": PROPERTY, "day": DAY.isoformat(), "provisional": False},
    )
    assert queued.status_code == 202 and queued.json()["task_id"] == "ga4-task-1"
    assert sent["name"] == "ga4.daily_sync"
    assert sent["args"] == [PROPERTY, DAY.isoformat(), False]

    summary = client.get(f"/api/ga4/summary?property_id={PROPERTY}&day={DAY.isoformat()}")
    assert summary.status_code == 200 and summary.json()["finalized"] is None


def test_proto_plus_metadata_is_normalised():
    """The live GA4 client returns proto-plus objects, not protobuf messages."""
    from google.analytics.data_v1beta.types import Metadata, MetricMetadata

    from app.services.ga4_client import Ga4Client, _to_dict

    message = Metadata(
        name="properties/123/metadata",
        metrics=[MetricMetadata(api_name="sessions", ui_name="Sessions")],
    )
    assert _to_dict(message)["metrics"][0]["api_name"] == "sessions"

    client = Ga4Client(PROPERTY, report_fn=lambda _request: {})
    client.get_metadata = lambda: _to_dict(message)
    assert "sessions" in client.supported_metrics()
