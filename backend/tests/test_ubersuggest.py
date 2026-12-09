"""Phase 5: Ubersuggest MCP allowlist, approval gate and CSV idempotency."""

import json
from pathlib import Path

import pytest
from app.config import get_settings
from app.models.external import ExternalExport, MetricObservation
from app.models.ubersuggest import UbersuggestKeyword
from app.services.ubersuggest_client import UbersuggestApiError, UbersuggestMcpClient, UbersuggestNotReady
from app.services.ubersuggest_sync import UbersuggestCsvError, import_csv, sync_mcp_report

from tests.conftest import login

DOMAIN = "example.com"


def enable(monkeypatch, tmp_path: Path, *, approved: bool = True):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", True)
    monkeypatch.setattr(settings, "ubersuggest_enabled", True)
    monkeypatch.setattr(settings, "ubersuggest_mcp_url", "https://ubersuggest-mcp.neilpatelapi.com/mcp")
    monkeypatch.setattr(settings, "ubersuggest_terms_approved", approved)
    return settings


class FakeMcp:
    def __init__(self, data=None, *, is_error=False):
        self.calls = []
        self.data = data if data is not None else [
            {"keyword": "plumber near me", "volume": 120, "difficulty": 22, "cpc": None},
            {"keyword": "emergency plumber", "volume": None, "difficulty": None, "cpc": None},
        ]
        self.is_error = is_error

    def call_tool(self, name, arguments=None, *, subject=None):
        self.calls.append((name, arguments, subject))
        if self.is_error:
            raise UbersuggestApiError("tool error", code="tool_error")
        return {"tool": name, "data": self.data, "is_error": False}


def _response(status=200, payload=None):
    class Response:
        status_code = status
        text = json.dumps(payload or {"result": {"isError": False}})

    return Response()


def test_tool_allowlist_and_approval_gate(monkeypatch, tmp_path):
    enable(monkeypatch, tmp_path, approved=False)
    client = UbersuggestMcpClient()
    with pytest.raises(UbersuggestNotReady):
        client.call_tool("internal_scrape_endpoint", {})
    with pytest.raises(UbersuggestNotReady):
        client.call_tool("keyword_metrics", {})


def test_401_refreshes_once_then_retries(monkeypatch, tmp_path):
    settings = enable(monkeypatch, tmp_path)
    responses = [_response(401), _response(200, {"result": {"structuredContent": {"data": []}}})]
    tokens = []

    def token_provider(force):
        tokens.append(force)
        return "token"

    client = UbersuggestMcpClient(
        token_provider=token_provider,
        request_fn=lambda *a, **k: responses.pop(0),
        settings=settings,
        retry_wait=lambda _s: None,
    )
    result = client.call_tool("auth_status", {})
    assert tokens == [False, True]
    assert result["is_error"] is False


def test_mcp_rows_are_estimated_and_null_is_preserved(db_session, monkeypatch, tmp_path):
    enable(monkeypatch, tmp_path)
    client = FakeMcp()
    result = sync_mcp_report(db_session, domain=DOMAIN, report_type="keyword_ideas", client=client)
    assert result["rows"] == 2
    rows = db_session.query(UbersuggestKeyword).all()
    assert len(rows) == 2
    assert any(row.volume is None and row.cpc is None for row in rows)
    assert all(row.is_estimate and row.signal_family == "estimated" for row in rows)
    observations = db_session.query(MetricObservation).all()
    assert len(observations) == 1  # null volume never becomes a zero observation
    assert observations[0].is_estimate is True
    second = sync_mcp_report(db_session, domain=DOMAIN, report_type="keyword_ideas", client=client)
    assert second["skipped"] == "already_synced"
    assert db_session.query(ExternalExport).count() == 1


def test_csv_is_hash_idempotent_and_strict(db_session, monkeypatch, tmp_path):
    enable(monkeypatch, tmp_path)
    csv_bytes = b"Keyword,Volume,Difficulty,CPC\nplumber,120,22,\nemergency,150,30,4.5\n"
    first = import_csv(db_session, domain=DOMAIN, report_type="keyword_ideas", content=csv_bytes)
    second = import_csv(db_session, domain=DOMAIN, report_type="keyword_ideas", content=csv_bytes)
    assert first["imported"] == 2
    assert second["skipped"] == "duplicate_hash"
    assert db_session.query(ExternalExport).count() == 1

    with pytest.raises(UbersuggestCsvError):
        import_csv(
            db_session, domain=DOMAIN, report_type="keyword_ideas",
            content=b"SecretColumn,Another\nfoo,bar\n",
        )


def test_admin_status_is_role_gated(db_session, client, admin_user, test_user, monkeypatch, tmp_path):
    enable(monkeypatch, tmp_path)
    assert login(client, "testwriter", "secret123").status_code == 200
    assert client.get("/api/ubersuggest/status").status_code == 403
    assert login(client, "testadmin", "adminpass").status_code == 200
    response = client.get("/api/ubersuggest/status")
    assert response.status_code == 200 and response.json()["approved"] is True
