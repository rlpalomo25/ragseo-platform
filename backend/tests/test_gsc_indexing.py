"""Page Indexing reads: URL Inspection and Sitemaps APIs, append-only provenance."""

from datetime import date
from pathlib import Path

import pytest

from app.config import get_settings
from app.models.external import ApiSyncRun, ExternalExport
from app.routers.gsc import router as gsc_router  # noqa: F401 -- registers routes
from app.services.gsc_indexing import get_sitemaps, get_top_pages_indexing
from app.services.gsc_sync import ensure_properties
from tests.conftest import login
from tests.test_gsc import SITE, enable_gsc

TODAY = date(2026, 11, 27)


class IndexingClient:
    def __init__(self):
        self.inspections: list[str] = []
        self.sitemap_gets: list[str] = []

    def query_range(self, site_url, start, end, **kwargs):
        assert kwargs["search_type"] == "web"
        assert kwargs["data_state"] == "final"
        return {
            "rows": [
                {"keys": ["https://example.com/a"], "clicks": 10, "impressions": 100},
                {"keys": ["https://example.com/b"], "clicks": 5, "impressions": 50},
            ],
            "metadata": {},
        }

    def inspect_url(self, site_url, url):
        self.inspections.append(url)
        if url.endswith("/a"):
            return {
                "inspectionResult": {
                    "indexStatusResult": {
                        "verdict": "PASS",
                        "coverageState": "Submitted and indexed",
                        "indexingState": "INDEXING_ALLOWED",
                        "robotsTxtState": "ALLOWED",
                        "lastCrawlTime": "2026-11-27T11:00:00Z",
                        "googleCanonical": url,
                        "userCanonical": url,
                        "sitemap": ["https://example.com/sitemap.xml"],
                    }
                }
            }
        return {"inspectionResult": {"indexStatusResult": {"coverageState": "Crawled - currently not indexed"}}}

    def list_sitemaps(self, site_url):
        return {"sitemap": [{"path": "https://example.com/sitemap.xml", "type": "sitemap"}]}

    def get_sitemap(self, site_url, feedpath):
        self.sitemap_gets.append(feedpath)
        return {
            "path": feedpath,
            "type": "sitemap",
            "lastSubmitted": "2026-11-01T00:00:00Z",
            "lastDownloaded": "2026-11-26T00:00:00Z",
            "warnings": "1",
            "errors": "0",
            "contents": [{"type": "web", "submitted": "12", "indexed": "14"}],
        }


def test_top_pages_inspection_is_measured_and_cached(db_session, monkeypatch, tmp_path: Path):
    enable_gsc(monkeypatch, tmp_path)
    ensure_properties(db_session)
    fake = IndexingClient()

    first = get_top_pages_indexing(
        db_session, site_url=SITE, range_key="30d", client=fake, today=TODAY
    )
    second = get_top_pages_indexing(
        db_session, site_url=SITE, range_key="30d", client=fake, today=TODAY
    )

    assert len(first["rows"]) == 2
    assert fake.inspections == ["https://example.com/a", "https://example.com/b"]
    assert first["rows"][0]["coverage_state"] == "Submitted and indexed"
    assert first["rows"][0]["canonical_match"] is True
    assert first["rows"][1]["canonical_match"] is None  # missing canonicals stay unknown
    assert first["rows"][1]["verdict"] is None
    assert first["summary"]["by_coverage_state"]["Crawled - currently not indexed"] == 1
    assert second["summary"]["cache_hits"] == 2
    assert len(fake.inspections) == 2

    exports = db_session.query(ExternalExport).filter(
        ExternalExport.source_type == "gsc_url_inspection"
    ).all()
    assert len(exports) == 2
    assert all(row.is_estimate is False and row.signal_family == "measured" for row in exports)
    assert all(row.provenance_source == "gsc" for row in exports)
    assert db_session.query(ApiSyncRun).filter(
        ApiSyncRun.operation == "url_inspection"
    ).count() == 2


def test_sitemaps_are_shaped_and_cached(db_session, monkeypatch, tmp_path: Path):
    enable_gsc(monkeypatch, tmp_path)
    ensure_properties(db_session)
    fake = IndexingClient()

    first = get_sitemaps(db_session, site_url=SITE, client=fake, today=TODAY)
    second = get_sitemaps(db_session, site_url=SITE, client=fake, today=TODAY)

    assert len(first["sitemaps"]) == 1
    assert first["sitemaps"][0]["warnings"] == 1
    assert first["sitemaps"][0]["contents"][0]["indexed"] == 14
    assert first["summary"]["submitted"] == 12 and first["summary"]["indexed"] == 14
    assert first["summary"]["cache_hit"] is False and second["summary"]["cache_hit"] is True
    assert fake.sitemap_gets == ["https://example.com/sitemap.xml"]
    assert db_session.query(ExternalExport).filter(
        ExternalExport.source_type == "gsc_sitemaps"
    ).count() == 1


def test_sitemaps_keep_missing_counts_unknown(db_session, monkeypatch, tmp_path: Path):
    enable_gsc(monkeypatch, tmp_path)
    ensure_properties(db_session)
    fake = IndexingClient()
    fake.get_sitemap = lambda site_url, feedpath: {  # type: ignore[method-assign]
        "path": feedpath,
        "type": "sitemap",
        "contents": [{"type": "web", "submitted": "12"}],
    }

    result = get_sitemaps(db_session, site_url=SITE, client=fake, today=TODAY)

    assert result["sitemaps"][0]["contents"][0]["indexed"] is None
    assert result["summary"]["submitted"] == 12
    assert result["summary"]["indexed"] is None  # never coerced to zero


def test_kill_switch_blocks_indexing(db_session, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", False)
    monkeypatch.setattr(settings, "gsc_enabled", False)

    with pytest.raises(Exception, match="kill switch"):
        get_sitemaps(db_session, site_url=SITE)


def test_indexing_endpoints_are_reader_accessible(
    db_session, client, admin_user, test_user, monkeypatch, tmp_path: Path
):
    enable_gsc(monkeypatch, tmp_path)
    ensure_properties(db_session)

    import app.routers.gsc as router_module

    monkeypatch.setattr(router_module, "get_top_pages_indexing", lambda *a, **kw: {"rows": []})
    monkeypatch.setattr(router_module, "get_sitemaps", lambda *a, **kw: {"sitemaps": []})

    assert login(client, "testwriter", "secret123").status_code == 200
    top = client.get(f"/api/gsc/indexing/top-pages?site_url={SITE}&range=30d")
    maps = client.get(f"/api/gsc/indexing/sitemaps?site_url={SITE}")
    assert top.status_code == 200 and top.json() == {"rows": []}
    assert maps.status_code == 200 and maps.json() == {"sitemaps": []}
