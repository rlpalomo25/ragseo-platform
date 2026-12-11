"""Phase 4: ATP dedupe, beta tolerance, null preservation and approval gate."""

from pathlib import Path

from app.config import get_settings
from app.models.atp import AtpParentSearch, AtpReportSnapshot, KeywordIdeaObservation
from app.models.external import MetricObservation
from app.services.atp_sync import run_search, snapshot_report

from tests.conftest import login

KEYWORD = "best plumber"


def enable_atp(monkeypatch, tmp_path: Path, *, approved: bool = True):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", True)
    monkeypatch.setattr(settings, "atp_enabled", True)
    monkeypatch.setattr(settings, "atp_api_key", "atp_pk_live_test")
    monkeypatch.setattr(settings, "atp_workspace_id", "ws-1")
    monkeypatch.setattr(settings, "atp_storage_approved", approved)
    return settings


class FakeAtpClient:
    def __init__(self, items=None):
        self.create_calls = 0
        self.items = (
            items
            if items is not None
            else [
                {
                    "keyword": "plumber near me",
                    "search_volume": 120,
                    "cost_per_click": 3.5,
                    "source_bucket": "questions",
                },
                {
                    "keyword": "emergency plumber",
                    "search_volume": None,
                    "cost_per_click": None,
                    "source_bucket": "prepositions",
                },
            ]
        )

    def create_search(self, keyword, **kwargs):
        self.create_calls += 1
        return {"parent_search_id": "parent-1", "status": "pending"}

    def poll_search(self, search_id, **kwargs):
        return {
            "parent_search_id": search_id,
            "status": "completed",
            "snapshot": {"id": "snap-1"},
            "searches": [{"id": "child-1", "provider": "gweb", "status": "completed"}],
            "future_beta_field": {"unexpected": True},
        }

    def report(self, search_id, **kwargs):
        return {
            "results": self.items,
            "provider": "google",
            "future_beta_field": {"drift": True},
        }


def test_24h_dedupe_avoids_paid_search(db_session, monkeypatch, tmp_path):
    enable_atp(monkeypatch, tmp_path)
    client = FakeAtpClient()
    first = run_search(db_session, keyword=KEYWORD, client=client)
    second = run_search(db_session, keyword=KEYWORD, client=client)

    assert first["parent_search_id"] == "parent-1"
    assert second["skipped"] == "deduplicated"
    assert client.create_calls == 1
    assert db_session.query(AtpParentSearch).count() == 1


def test_null_volume_stays_null_and_beta_fields_survive(db_session, monkeypatch, tmp_path):
    enable_atp(monkeypatch, tmp_path)
    client = FakeAtpClient()
    run_search(db_session, keyword=KEYWORD, client=client)
    result = snapshot_report(db_session, parent_search_id="parent-1", client=client)

    assert result["rows"] == 2
    rows = db_session.query(KeywordIdeaObservation).all()
    assert len(rows) == 2
    assert any(row.search_volume is None and row.cost_per_click is None for row in rows)
    assert all(row.is_estimate is True and row.signal_family == "estimated" for row in rows)
    assert (
        db_session.query(KeywordIdeaObservation)
        .filter(KeywordIdeaObservation.search_volume.is_(None))
        .count()
        == 1
    )
    snapshot = db_session.query(AtpReportSnapshot).one()
    assert snapshot.raw_payload["future_beta_field"]["drift"] is True
    observations = db_session.query(MetricObservation).all()
    assert len(observations) == 1  # only the non-null volume becomes an estimate observation
    assert observations[0].is_estimate is True


def test_approval_gate_blocks_request(db_session, monkeypatch, tmp_path):
    enable_atp(monkeypatch, tmp_path, approved=False)
    client = FakeAtpClient()
    result = run_search(db_session, keyword=KEYWORD, client=client)
    assert result["skipped"] == "not_approved"
    assert client.create_calls == 0


def test_legacy_atp_route_is_retired(db_session, client, admin_user, test_user, monkeypatch, tmp_path):
    enable_atp(monkeypatch, tmp_path)
    assert login(client, "testwriter", "secret123").status_code == 200
    assert client.get("/api/atp/status").status_code == 404
    assert login(client, "testadmin", "adminpass").status_code == 200
    response = client.get("/api/atp/status")
    assert response.status_code == 404
