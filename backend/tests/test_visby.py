"""Phase 6: Visby engine roles, null semantics, append-only snapshots and separation."""

from pathlib import Path

import pytest

from app.config import get_settings
from app.models.external import ExternalExport, MetricObservation
from app.models.visby import VisbyObservation, VisbyTrafficDaily
from app.services.visby_sync import (
    VisbyCsvError,
    VisbyEngineError,
    fusion_rows,
    import_prompt_csv,
    methodology_changed,
    sync_mcp_summary,
    validate_engine,
)
from tests.conftest import login

DOMAIN = "example.com"


def enable(monkeypatch, tmp_path: Path, *, approved: bool = True):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", True)
    monkeypatch.setattr(settings, "visby_enabled", True)
    monkeypatch.setattr(settings, "visby_mcp_url", "https://mcp.visby.ai/mcp")
    monkeypatch.setattr(settings, "visby_storage_approved", approved)
    monkeypatch.setattr(settings, "visby_visibility_engines", "chatgpt,claude,google_ai_overview")
    return settings


SNAPSHOT = {
    "workspace_id": "ws-1",
    "brand": "Example",
    "engines": ["chatgpt", "claude", "google_ai_overview"],
    "language": "en",
    "location": "US",
    "methodology_version": "visby-2026-03",
    "prompt_set_version": "prompts-v1",
    "competitor_set_version": "competitors-v1",
    "observations": [
        {
            "prompt_id": "p1", "text": "best plumber", "engine": "chatgpt",
            "visibility_score": 42.5, "mentioned": True, "answers_analyzed": 8,
            "citations": [{"url": "https://example.com/a", "domain": "example.com", "is_own_domain": True}],
            "brand_mentions": [{"brand": "Example", "is_own_brand": True, "position": 1}],
        },
        {
            "prompt_id": "p2", "text": "emergency plumber", "engine": "claude",
            "visibility_score": None, "mentioned": None, "answers_analyzed": None,
        },
    ],
    "competitors": [
        {"engine": "chatgpt", "competitor_id": "rival", "share_of_voice": None, "mention_rate": 0.25}
    ],
    "traffic": [
        {"source_engine": "perplexity", "day": "2026-11-20", "sessions": 12, "page_views": None},
    ],
}


def test_engine_roles_are_distinct(monkeypatch, tmp_path):
    enable(monkeypatch, tmp_path)
    assert validate_engine("ChatGPT", role="visibility") == "chatgpt"
    with pytest.raises(VisbyEngineError):
        validate_engine("perplexity", role="visibility")
    with pytest.raises(VisbyEngineError):
        validate_engine("madeup", role="visibility")
    assert validate_engine("perplexity", role="traffic") == "perplexity"


def test_snapshot_is_append_only_and_null_preserving(db_session, monkeypatch, tmp_path):
    enable(monkeypatch, tmp_path)
    first = sync_mcp_summary(db_session, domain=DOMAIN, project_id="prj-1", snapshot=SNAPSHOT)
    second = sync_mcp_summary(db_session, domain=DOMAIN, project_id="prj-1", snapshot=SNAPSHOT)
    assert first["rows"] == 3  # two visibility prompts + one traffic row
    assert second["skipped"] == "duplicate_hash"
    rows = db_session.query(VisbyObservation).all()
    assert len(rows) == 2
    assert any(row.visibility_score is None and row.answers_analyzed is None for row in rows)
    assert all(row.is_estimate and row.signal_family == "visby_simulated_visibility" for row in rows)
    assert db_session.query(VisbyTrafficDaily).count() == 1
    assert db_session.query(ExternalExport).count() == 1

    observations = db_session.query(MetricObservation).all()
    assert len(observations) == 1  # only the non-null visibility score
    assert observations[0].signal_family == "visby_simulated_visibility"
    assert observations[0].raw_payload["answers_analyzed"] == 8
    assert methodology_changed(db_session, domain=DOMAIN, version="visby-2026-01") is True
    assert methodology_changed(db_session, domain=DOMAIN, version="visby-2026-03") is False


def test_csv_is_hash_idempotent_and_strict(db_session, monkeypatch, tmp_path):
    enable(monkeypatch, tmp_path)
    csv_bytes = (
        b"Prompt,Engine,Visibility Score,Mentioned,Mention Count,Answers Analyzed\n"
        b"best plumber,chatgpt,55,true,2,7\n"
    )
    first = import_prompt_csv(db_session, domain=DOMAIN, project_id="prj-1", content=csv_bytes)
    second = import_prompt_csv(db_session, domain=DOMAIN, project_id="prj-1", content=csv_bytes)
    assert first["imported"] == 1
    assert second["skipped"] == "duplicate_hash"
    with pytest.raises(VisbyCsvError):
        import_prompt_csv(db_session, domain=DOMAIN, project_id="prj-1", content=b"Unknown,Headers\nx,y\n")


def test_fusion_keeps_signals_separate(db_session, monkeypatch, tmp_path):
    enable(monkeypatch, tmp_path)
    sync_mcp_summary(db_session, domain=DOMAIN, project_id="prj-1", snapshot=SNAPSHOT)
    from datetime import date

    result = fusion_rows(db_session, domain=DOMAIN, day=date(2026, 11, 20))
    # The visibility snapshot is dated today, so the older day has no Visby rows.
    assert result == []
    today_rows = fusion_rows(db_session, domain=DOMAIN, day=date.today())
    assert len(today_rows) == 1
    assert today_rows[0]["signal_family"] == "visby_simulated_visibility"


def test_unknown_engine_fails_loudly(db_session, monkeypatch, tmp_path):
    enable(monkeypatch, tmp_path)
    snapshot = dict(SNAPSHOT)
    snapshot["observations"] = [{"prompt_id": "p9", "text": "x", "engine": "secret_private_model", "visibility_score": 1}]
    with pytest.raises(VisbyEngineError):
        sync_mcp_summary(db_session, domain=DOMAIN, project_id="prj-1", snapshot=snapshot)


def test_admin_status_is_role_gated(db_session, client, admin_user, test_user, monkeypatch, tmp_path):
    enable(monkeypatch, tmp_path)
    assert login(client, "testwriter", "secret123").status_code == 200
    assert client.get("/api/visby/status").status_code == 403
    assert login(client, "testadmin", "adminpass").status_code == 200
    response = client.get("/api/visby/status")
    assert response.status_code == 200
    assert response.json()["tool_count"] == 5
    assert "perplexity" not in response.json()["visibility_engines"]


def test_resolve_project_matches_visby_website():
    from app.services.visby_sync import resolve_project

    class FakeClient:
        def call_tool(self, name, arguments):
            assert name == "list_workspaces" and arguments == {}
            return {
                "data": {
                    "workspaces": [
                        {
                            "workspaceId": "ws-1",
                            "projects": [
                                {"_id": "prj-1", "website": "https://MasterShield.com"}
                            ],
                        }
                    ]
                }
            }

    assert resolve_project(FakeClient(), "mastershield.com") == ("ws-1", "prj-1")


def test_sse_text_content_is_unwrapped():
    from app.services.visby_client import _extract_data

    payload = {"content": [{"type": "text", "text": '{"data":{"ok":true}}'}]}
    assert _extract_data(payload) == {"data": {"ok": True}}


def test_live_snapshot_keeps_resolved_workspace(db_session, monkeypatch, tmp_path):
    from app.models.visby import VisbyProject

    enable(monkeypatch, tmp_path)

    class FakeClient:
        def call_tool(self, name, arguments):
            if name == "list_workspaces":
                return {"data": {"workspaces": [{
                    "workspaceId": "ws-1",
                    "projects": [{"_id": "prj-1", "website": "https://example.com"}],
                }]}}
            assert name == "get_visibility_summary"
            assert arguments == {"workspaceId": "ws-1", "projectId": "prj-1"}
            return {"data": {"insights": [{"insightType": "CONTENT_MATCHING"}]}}

    result = sync_mcp_summary(db_session, domain=DOMAIN, project_id=DOMAIN, client=FakeClient())
    assert result["project_id"] == "prj-1"
    project = db_session.query(VisbyProject).one()
    assert project.workspace_id == "ws-1"
    export = db_session.query(ExternalExport).one()
    assert export.raw_payload["workspace_id"] == "ws-1"


def test_existing_project_workspace_is_backfilled(db_session, monkeypatch, tmp_path):
    from app.models.visby import VisbyProject

    enable(monkeypatch, tmp_path)
    sync_mcp_summary(db_session, domain=DOMAIN, project_id="prj-1", snapshot={"insights": [{"x": 1}]})
    sync_mcp_summary(
        db_session, domain=DOMAIN, project_id="prj-1",
        snapshot={"workspace_id": "ws-real", "insights": [{"x": 2}]},
    )
    assert db_session.query(VisbyProject).one().workspace_id == "ws-real"
