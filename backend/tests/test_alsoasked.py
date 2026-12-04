"""AlsoAsked: dedupe, PAA persistence, provenance and plan errors."""

from app.config import get_settings
from app.models.alsoasked import AlsoAskedQuestion, AlsoAskedSearch
from app.models.external import ExternalExport, MetricObservation
from app.services.alsoasked_client import AlsoAskedPlanError, _api_error
from app.services.alsoasked_sync import run_search

from tests.conftest import login

TERM = "gutter guards"


def enable_alsoasked(monkeypatch, *, approved: bool = True):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", True)
    monkeypatch.setattr(settings, "alsoasked_enabled", True)
    monkeypatch.setattr(settings, "alsoasked_api_key", "aa-live-test")
    monkeypatch.setattr(settings, "alsoasked_storage_approved", approved)
    monkeypatch.setattr(settings, "alsoasked_language", "en")
    monkeypatch.setattr(settings, "alsoasked_region", "us")
    monkeypatch.setattr(settings, "alsoasked_depth", 2)
    return settings


def _completed_payload():
    return {
        "id": "search-1",
        "status": "success",
        "cached": False,
        "credits_remaining": 48,
        "queries": [
            {
                "term": TERM,
                "status": "success",
                "language_fallback": False,
                "region_fallback": False,
                "results": [
                    {
                        "question": "Are gutter guards worth it?",
                        "position": [1],
                        "answer_excerpt": "They reduce cleaning.",
                        "answer_href": "https://example.com/guards",
                        "answer_page_title": "Gutter guard guide",
                        "ai_overview": True,
                        "ai_overview_hrefs": ["https://example.com/ai"],
                        "ai_overview_page_titles": ["AI source"],
                    },
                    {
                        "question": "How much do gutter guards cost?",
                        "position": [1, 2],
                        "answer_excerpt": None,
                        "answer_href": None,
                        "answer_page_title": None,
                        "ai_overview": False,
                    },
                ],
            }
        ],
    }


class FakeAlsoAskedClient:
    def __init__(self, payload=None):
        self.payload = payload or _completed_payload()
        self.search_calls = 0
        self.poll_calls = 0
        self.closed = False

    def search(self, terms, **kwargs):
        self.search_calls += 1
        assert terms == [TERM]
        assert kwargs["is_async"] is True
        return {"id": "search-1", "status": "pending"}

    def poll_search(self, search_id, **kwargs):
        self.poll_calls += 1
        return self.payload

    def get_search(self, search_id, **kwargs):
        return self.payload

    def account(self):
        return {"credits": 50}

    def close(self):
        self.closed = True


def test_24h_dedupe_avoids_paid_search(db_session, monkeypatch):
    enable_alsoasked(monkeypatch)
    client = FakeAlsoAskedClient()
    first = run_search(db_session, terms=[TERM], client=client)
    second = run_search(db_session, terms=[TERM], client=client)

    assert first["search_id"] == "search-1"
    assert first["question_count"] == 2
    assert second["skipped"] == "deduplicated"
    assert client.search_calls == 1
    assert db_session.query(AlsoAskedSearch).count() == 1


def test_questions_persist_with_provenance(db_session, monkeypatch):
    enable_alsoasked(monkeypatch)
    result = run_search(db_session, terms=[TERM], client=FakeAlsoAskedClient())

    assert result["ai_overview_count"] == 1
    questions = db_session.query(AlsoAskedQuestion).order_by(AlsoAskedQuestion.question).all()
    assert len(questions) == 2
    assert all(row.provenance_source == "alsoasked" for row in questions)
    assert all(row.signal_family == "measured" and row.is_estimate is False for row in questions)
    assert questions[0].position == [1]
    assert questions[1].position == [1, 2]
    assert questions[1].level == 2
    assert questions[1].answer_href is None  # nulls stay null, never invented
    assert questions[1].ai_overview is False

    search = db_session.query(AlsoAskedSearch).one()
    assert search.status == "success"
    assert search.credits_remaining == 48
    export = db_session.query(ExternalExport).one()
    assert export.provider == "alsoasked"
    assert export.row_count == 2

    observation = db_session.query(MetricObservation).one()
    assert observation.metric == "alsoasked.question_count"
    assert observation.value == 2.0
    assert observation.is_estimate is False


def test_approval_gate_blocks_request(db_session, monkeypatch):
    enable_alsoasked(monkeypatch, approved=False)
    client = FakeAlsoAskedClient()
    result = run_search(db_session, terms=[TERM], client=client)

    assert result["skipped"] == "not_approved"
    assert client.search_calls == 0
    assert db_session.query(AlsoAskedSearch).count() == 0


def test_insufficient_plan_is_not_retryable():
    error = _api_error(
        402,
        '{"status":"insufficient_plan","message":"upgrade"}',
        {},
    )
    assert isinstance(error, AlsoAskedPlanError)
    assert error.error_code == "insufficient_plan"
    assert error.retryable is False


def test_status_reports_configuration_without_spending_credits(
    db_session, client, admin_user, test_user, monkeypatch
):
    enable_alsoasked(monkeypatch)
    assert login(client, "testwriter", "secret123").status_code == 200
    response = client.get("/api/alsoasked/status")
    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is True
    assert body["approved"] is True
    assert body["configured"] is True
    assert body["sandbox"] is False
    assert body["depth"] == 2

    # Account reads are admin-only and not reachable for a writer.
    assert client.get("/api/alsoasked/account").status_code == 403
