"""GA4 reporting: bounded ranges, metadata validation, append-only cache and reader access."""

from datetime import date
from pathlib import Path

import pytest
from app.config import get_settings
from app.models.external import ApiSyncRun, ExternalExport
from app.routers.ga4 import router as ga4_router  # noqa: F401 -- registers routes
from app.services.ga4_report import Ga4ReportUnavailable, get_ga4_report, range_dates
from app.services.ga4_sync import ensure_connections

from tests.conftest import login
from tests.test_ga4 import PROPERTY, enable_ga4

TODAY = date(2026, 11, 27)
FINAL_END = date(2026, 11, 24)  # property-local D-3
PROVISIONAL_END = date(2026, 11, 26)  # property-local D-1


def report(rows, dimensions, metrics, *, null_metrics=False):
    shaped = []
    for dims, values in rows:
        metric_values = []
        for index, raw in enumerate(values):
            metric_values.append(None if null_metrics and index == 0 else str(raw))
        shaped.append(
            {"dimensions": [str(value) for value in dims], "metrics": metric_values}
        )
    return {
        "rows": shaped,
        "dimensions": dimensions,
        "metrics": metrics,
        "row_count": len(shaped),
        "metadata": {"time_zone": "America/Chicago", "currency": "USD"},
        "property_quota": {"tokens_per_day": {"consumed": 6, "remaining": 9994}},
        "quota": {"tokens_per_day": {"consumed": 6, "remaining": 9994}},
        "sampled": False,
        "thresholded": False,
        "has_other_row": False,
        "currency": "USD",
        "time_zone": "America/Chicago",
    }


class ReportClient:
    """Deterministic fake recording the exact GA4 report request contract."""

    def __init__(self, *, null_metrics: bool = False):
        self.calls: list[dict] = []
        self.null_metrics = null_metrics

    def get_metadata(self):
        return {
            "metrics": [
                {"apiName": name}
                for name in (
                    "sessions",
                    "totalUsers",
                    "newUsers",
                    "engagedSessions",
                    "engagementRate",
                    "screenPageViews",
                    "keyEvents",
                    "screenPageViewsPerSession",
                    "averageSessionDuration",
                )
            ],
            "dimensions": [
                {"apiName": name}
                for name in ("date", "sessionDefaultChannelGroup", "landingPage", "deviceCategory", "country")
            ],
            "time_zone": "America/Chicago",
        }

    def run_report(self, **kwargs):
        self.calls.append(kwargs)
        dimensions = list(kwargs.get("dimensions") or [])
        metrics = list(kwargs.get("metrics") or [])
        if not dimensions:
            rows = [([], ["100", "80", "50", "40", "0.5", "250", "3"])]
        elif dimensions == ["date"]:
            rows = [(["2026-11-23"], ["40", "30", "20", "16", "0.4", "100", "1"])]
        elif dimensions == ["sessionDefaultChannelGroup"]:
            rows = [(["Organic Search"], ["60", "50", "30", "24", "0.6", "150", "2"])]
        elif dimensions == ["landingPage"]:
            rows = [(["/services/roofing"], ["30", "24", "0.8", "2.1", "1"])]
        elif dimensions == ["deviceCategory"]:
            rows = [(["MOBILE"], ["70", "56", "0.7", "95.5", "2"])]
        else:
            rows = [(["US"], ["90", "72", "0.75", "110.0", "3"])]
        return report(rows, dimensions, metrics, null_metrics=self.null_metrics)


def test_range_dates_respect_property_timezone_and_state():
    assert range_dates("30d", data_state="final", time_zone="UTC", today=TODAY) == (
        date(2026, 10, 26),
        FINAL_END,
    )
    assert range_dates("30d", data_state="provisional", time_zone="UTC", today=TODAY) == (
        date(2026, 10, 28),
        PROVISIONAL_END,
    )
    with pytest.raises(ValueError):
        range_dates("24h", data_state="final", time_zone="UTC", today=TODAY)


def test_report_request_contract_and_measured_provenance(db_session, monkeypatch, tmp_path: Path):
    enable_ga4(monkeypatch, tmp_path)
    ensure_connections(db_session)
    fake = ReportClient()

    result = get_ga4_report(
        db_session, property_id=PROPERTY, range_key="30d", client=fake, today=TODAY
    )

    assert len(fake.calls) == 6
    assert {tuple(call["dimensions"]) for call in fake.calls} == {
        (),
        ("date",),
        ("sessionDefaultChannelGroup",),
        ("landingPage",),
        ("deviceCategory",),
        ("country",),
    }
    assert all(str(call["start_date"]) == "2026-10-26" for call in fake.calls)
    assert all(str(call["end_date"]) == FINAL_END.isoformat() for call in fake.calls)
    assert result["data_state"] == "final"
    assert result["is_estimate"] is False and result["signal_family"] == "measured"
    assert result["cache_hit"] is False
    assert result["totals"]["sessions"] == 100
    assert result["panels"]["landing_pages"]["rows"][0]["key"] == "/services/roofing"
    assert result["panels"]["devices"]["rows"][0]["key"] == "MOBILE"

    exports = db_session.query(ExternalExport).filter(
        ExternalExport.source_type == "ga4_report_api"
    ).all()
    assert len(exports) == 6
    assert all(row.provenance_source == "ga4" and row.is_estimate is False for row in exports)
    assert all(row.data_state == "final" and row.completeness == "final" for row in exports)
    assert all(row.request_fingerprint and row.raw_payload for row in exports)
    assert db_session.query(ApiSyncRun).filter(ApiSyncRun.operation == "report").count() == 6


def test_missing_metrics_stay_null(db_session, monkeypatch, tmp_path: Path):
    enable_ga4(monkeypatch, tmp_path)
    ensure_connections(db_session)

    result = get_ga4_report(
        db_session,
        property_id=PROPERTY,
        range_key="30d",
        client=ReportClient(null_metrics=True),
        today=TODAY,
    )

    assert result["totals"]["sessions"] is None
    assert result["panels"]["days"]["rows"][0]["sessions"] is None
    assert result["panels"]["landing_pages"]["rows"][0]["sessions"] is None


def test_cache_reuse_and_force_append_only(db_session, monkeypatch, tmp_path: Path):
    enable_ga4(monkeypatch, tmp_path)
    ensure_connections(db_session)
    fake = ReportClient()

    first = get_ga4_report(
        db_session, property_id=PROPERTY, range_key="30d", client=fake, today=TODAY
    )
    second = get_ga4_report(
        db_session, property_id=PROPERTY, range_key="30d", client=fake, today=TODAY
    )
    forced = get_ga4_report(
        db_session, property_id=PROPERTY, range_key="30d", client=fake, today=TODAY, force=True
    )

    assert first["cache_hit"] is False
    assert second["cache_hit"] is True
    assert forced["cache_hit"] is False
    assert len(fake.calls) == 12
    assert db_session.query(ExternalExport).filter(
        ExternalExport.source_type == "ga4_report_api"
    ).count() == 12


def test_kill_switch_blocks_report(db_session, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", False)
    monkeypatch.setattr(settings, "ga4_enabled", False)

    class ExplodingClient:
        def get_metadata(self):
            raise AssertionError("client must not be called while disabled")

    with pytest.raises(Ga4ReportUnavailable, match="kill switch"):
        get_ga4_report(
            db_session, property_id=PROPERTY, range_key="30d", client=ExplodingClient()
        )


def test_report_endpoint_is_available_to_authenticated_readers(
    db_session, client, admin_user, test_user, monkeypatch, tmp_path: Path
):
    enable_ga4(monkeypatch, tmp_path)
    ensure_connections(db_session)

    import app.routers.ga4 as ga4_router_module

    monkeypatch.setattr(
        ga4_router_module, "get_ga4_report", lambda *a, **kw: {"property_id": PROPERTY, "panels": {}}
    )

    assert login(client, "testwriter", "secret123").status_code == 200
    response = client.get(f"/api/ga4/report?property_id={PROPERTY}&range=30d")
    assert response.status_code == 200
    assert response.json()["property_id"] == PROPERTY

    bad = client.get(f"/api/ga4/report?property_id={PROPERTY}&range=24h")
    assert bad.status_code == 422
