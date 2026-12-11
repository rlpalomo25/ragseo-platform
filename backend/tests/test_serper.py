"""Serper query-intelligence client, persistence, and API tests."""

from uuid import UUID

from app.models.serper import SerperResult, SerperSearch
from app.services.serper_client import SerperClient
from app.services.serper_sync import _result_rows, run_search

from tests.conftest import login

PAYLOAD = {
    "searchParameters": {"q": "gutter guards", "gl": "us", "hl": "en"},
    "peopleAlsoAsk": [
        {
            "question": "Are gutter guards worth it?",
            "snippet": "They can reduce cleaning frequency.",
            "title": "Example answer",
            "link": "https://example.com/gutter-guards",
        }
    ],
    "relatedSearches": [
        {"query": "best gutter guards"},
        {"query": "gutter guard cost"},
    ],
}


class FakeSerperClient:
    def search(self, query, *, language, region, num):
        assert query == "gutter guards"
        assert language == "en"
        assert region == "us"
        assert num == 10
        return PAYLOAD


def _enable_serper(monkeypatch):
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", True)
    monkeypatch.setattr(settings, "serper_enabled", True)
    monkeypatch.setattr(settings, "serper_storage_approved", True)


def test_result_rows_normalize_paa_and_related_searches():
    rows = _result_rows(PAYLOAD)

    assert [row["result_type"] for row in rows] == [
        "people_also_ask",
        "related_search",
        "related_search",
    ]
    assert rows[0]["question"] == "Are gutter guards worth it?"
    assert rows[1]["question"] == "best gutter guards"


def test_run_search_persists_measured_results(db_session, monkeypatch):
    _enable_serper(monkeypatch)

    result = run_search(
        db_session,
        query="gutter guards",
        client=FakeSerperClient(),
    )

    assert result["result_count"] == 3
    search = db_session.query(SerperSearch).one()
    assert search.provenance_source == "serper"
    assert search.is_estimate is False
    assert db_session.query(SerperResult).count() == 3


def test_run_search_deduplicates_for_24_hours(db_session, monkeypatch):
    _enable_serper(monkeypatch)
    first = run_search(db_session, query="gutter guards", client=FakeSerperClient())
    second = run_search(db_session, query="gutter guards", client=FakeSerperClient())

    assert first["result_count"] == 3
    assert second["skipped"] == "deduplicated"
    assert second["search_id"] == first["search_id"]


def test_serper_client_sends_api_key_and_normalizes_json():
    import httpx

    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=PAYLOAD)

    settings = type(
        "Settings",
        (),
        {
            "serper_api_url": "https://google.serper.dev",
            "serper_api_key": "test-key",
            "serper_timeout_seconds": 3,
        },
    )()
    client = SerperClient(settings=settings, transport=httpx.MockTransport(handler))
    try:
        response = client.search("gutter guards", language="en", region="us")
    finally:
        client.close()

    assert response == PAYLOAD
    assert requests[0].headers["X-API-KEY"] == "test-key"
    assert requests[0].url.path == "/search"


def test_serper_requires_approval(client, db_session, test_user, monkeypatch):
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", True)
    monkeypatch.setattr(settings, "serper_enabled", True)
    monkeypatch.setattr(settings, "serper_api_key", "configured")
    monkeypatch.setattr(settings, "serper_storage_approved", False)
    login(client, "testwriter", "secret123")

    response = client.post("/api/serper/search", json={"query": "gutter guards"})

    assert response.status_code == 403


def test_serper_status_is_available_to_authenticated_readers(client, db_session, test_user, monkeypatch):
    from app.config import get_settings

    _enable_serper(monkeypatch)
    monkeypatch.setattr(get_settings(), "serper_api_key", "configured")
    login(client, "testwriter", "secret123")

    response = client.get("/api/serper/status")

    assert response.status_code == 200
    assert response.json()["enabled"] is True


def test_serper_search_detail_returns_provenance(db_session, test_user, monkeypatch, client):
    _enable_serper(monkeypatch)
    result = run_search(db_session, query="gutter guards", client=FakeSerperClient())
    login(client, "testwriter", "secret123")

    response = client.get(f"/api/serper/searches/{UUID(result['search_id'])}")

    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "serper"
    assert body["results"][0]["provider"] == "serper"
