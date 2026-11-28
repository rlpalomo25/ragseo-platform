"""Reporting reads: bounded ranges, multimodal panels, web queries, append-only cache."""

from datetime import date
from pathlib import Path

import pytest

from app.config import get_settings
from app.models.external import ApiSyncRun, ExternalExport
from app.routers.gsc import router as gsc_router  # noqa: F401 -- registers routes
from app.services.gsc_report import GscReportUnavailable, get_gsc_report, range_dates
from app.services.gsc_sync import ensure_properties
from tests.conftest import login
from tests.test_gsc import SITE, enable_gsc

TODAY = date(2026, 11, 27)
END = date(2026, 11, 24)  # Pacific D-3


class ReportClient:
    """Deterministic fake that records the exact GSC request contract."""

    def __init__(self, *, include_null_metrics: bool = False):
        self.calls: list[dict] = []
        self.include_null_metrics = include_null_metrics

    def query_range(self, site_url, start, end, **kwargs):
        self.calls.append(
            {
                "site_url": site_url,
                "start": str(start),
                "end": str(end),
                "dimensions": list(kwargs.get("dimensions") or []),
                "search_type": kwargs["search_type"],
                "data_state": kwargs["data_state"],
                "row_limit": kwargs["row_limit"],
                "max_pages": kwargs["max_pages"],
            }
        )
        dimension = kwargs.get("dimensions") or []
        if not dimension:
            rows = [{"clicks": 12, "impressions": 300, "ctr": 0.04, "position": 3.5}]
        elif dimension == ["date"]:
            rows = [
                {"keys": ["2026-11-23"], "clicks": 5, "impressions": 100, "ctr": 0.05, "position": 2.0},
                {"keys": [END.isoformat()], "clicks": 7, "impressions": 200, "ctr": 0.035, "position": 5.0},
            ]
        elif dimension == ["device"]:
            rows = [{"keys": ["MOBILE"], "clicks": 12, "impressions": 300, "ctr": 0.04, "position": 3.5}]
        else:
            rows = [{"keys": ["first-key"], "clicks": 8, "impressions": 150, "ctr": None, "position": None}]
            if self.include_null_metrics:
                rows.append({"keys": ["no-metrics"]})
        return {
            "rows": rows,
            "metadata": {"responseAggregationType": "auto"},
            "first_incomplete_date": None,
            "pages": 1,
        }


def test_range_dates_stop_at_final_day():
    assert range_dates("30d", TODAY) == (date(2026, 10, 26), END)
    assert range_dates("3mo", TODAY) == (date(2026, 8, 27), END)
    assert range_dates("6mo", TODAY) == (date(2026, 5, 29), END)
    with pytest.raises(ValueError):
        range_dates("24h", TODAY)


def test_report_request_contract_and_measured_provenance(db_session, monkeypatch, tmp_path: Path):
    enable_gsc(monkeypatch, tmp_path)
    ensure_properties(db_session)
    fake = ReportClient()

    report = get_gsc_report(
        db_session, site_url=SITE, range_key="30d", client=fake, today=TODAY
    )

    assert len(fake.calls) == 5
    assert {(c["dimensions"][0] if c["dimensions"] else "totals"): c["search_type"] for c in fake.calls} == {
        "totals": "webMultimodal",
        "date": "webMultimodal",
        "page": "webMultimodal",
        "device": "webMultimodal",
        "query": "web",
    }
    assert all(c["data_state"] == "final" for c in fake.calls)
    assert all(c["start"] == "2026-10-26" and c["end"] == END.isoformat() for c in fake.calls)
    assert all(c["max_pages"] == 1 for c in fake.calls)

    assert report["totals"] == {"clicks": 12, "impressions": 300, "ctr": 0.04, "position": 3.5}
    assert report["panels"]["queries"]["search_type"] == "web"
    assert report["panels"]["pages"]["search_type"] == "webMultimodal"
    assert report["panels"]["queries"]["rows"][0]["key"] == "first-key"
    assert report["is_estimate"] is False and report["signal_family"] == "measured"
    assert report["cache_hit"] is False

    exports = db_session.query(ExternalExport).filter(
        ExternalExport.source_type == "search_console_report_api"
    ).all()
    assert len(exports) == 5
    assert all(row.provenance_source == "gsc" and row.is_estimate is False for row in exports)
    assert all(row.data_state == "final" and row.completeness == "final" for row in exports)
    assert all(row.request_fingerprint for row in exports)
    assert db_session.query(ApiSyncRun).filter(ApiSyncRun.operation == "report").count() == 5


def test_missing_metrics_stay_null(db_session, monkeypatch, tmp_path: Path):
    enable_gsc(monkeypatch, tmp_path)
    ensure_properties(db_session)
    fake = ReportClient(include_null_metrics=True)

    report = get_gsc_report(
        db_session, site_url=SITE, range_key="30d", client=fake, today=TODAY
    )

    first, second = report["panels"]["queries"]["rows"]
    assert first["ctr"] is None and first["position"] is None
    assert second["clicks"] is None and second["impressions"] is None


def test_cache_reuse_and_force_append_only(db_session, monkeypatch, tmp_path: Path):
    enable_gsc(monkeypatch, tmp_path)
    ensure_properties(db_session)
    fake = ReportClient()

    first = get_gsc_report(db_session, site_url=SITE, range_key="30d", client=fake, today=TODAY)
    second = get_gsc_report(db_session, site_url=SITE, range_key="30d", client=fake, today=TODAY)
    forced = get_gsc_report(
        db_session, site_url=SITE, range_key="30d", client=fake, today=TODAY, force=True
    )

    assert first["cache_hit"] is False
    assert second["cache_hit"] is True
    assert forced["cache_hit"] is False
    assert len(fake.calls) == 10  # first + forced only
    assert db_session.query(ExternalExport).filter(
        ExternalExport.source_type == "search_console_report_api"
    ).count() == 10


def test_kill_switch_blocks_report(db_session, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", False)
    monkeypatch.setattr(settings, "gsc_enabled", False)

    class ExplodingClient:
        def query_range(self, *args, **kwargs):
            raise AssertionError("client must not be called while disabled")

    with pytest.raises(GscReportUnavailable, match="kill switch"):
        get_gsc_report(db_session, site_url=SITE, range_key="30d", client=ExplodingClient())


def test_report_endpoint_is_available_to_authenticated_readers(
    db_session, client, admin_user, test_user, monkeypatch, tmp_path: Path
):
    enable_gsc(monkeypatch, tmp_path)
    ensure_properties(db_session)

    import app.routers.gsc as gsc_router_module

    monkeypatch.setattr(gsc_router_module, "get_gsc_report", lambda *a, **kw: {"site_url": SITE, "panels": {}})

    assert login(client, "testwriter", "secret123").status_code == 200
    response = client.get(f"/api/gsc/report?site_url={SITE}&range=30d")
    assert response.status_code == 200
    assert response.json()["site_url"] == SITE

    bad = client.get(f"/api/gsc/report?site_url={SITE}&range=24h")
    assert bad.status_code == 422
