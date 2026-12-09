"""Seven official Visby report modules: strict imports, reads and provenance."""

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from app.config import get_settings
from app.models.audit import AuditLog
from app.models.external import ApiSyncRun, ExternalExport, SourceConnection
from app.models.visby import (
    VisbyCitation,
    VisbyObservation,
    VisbyProject,
    VisbyReview,
    VisbyTask,
)
from app.services.visby_modules import (
    CSV_HEADERS,
    MODULES,
    import_module_csv,
    module_rows,
)
from app.services.visby_sync import VisbyCsvError
from app.tasks import visby_modules_weekly

from tests.conftest import login

DOMAIN = "example.com"


def enable(monkeypatch, *, approved: bool = True):
    settings = get_settings()
    monkeypatch.setattr(settings, "seo_sources_enabled", True)
    monkeypatch.setattr(settings, "visby_enabled", True)
    monkeypatch.setattr(settings, "visby_mcp_url", "https://mcp.visby.ai/mcp")
    monkeypatch.setattr(settings, "visby_storage_approved", approved)
    monkeypatch.setattr(settings, "visby_visibility_engines", "chatgpt,claude,google_ai_overview")
    return settings


def _csv(module: str, rows: list[dict] | None = None, *, headers: list[str] | None = None) -> bytes:
    headers = headers or list(CSV_HEADERS[module])
    lines = [",".join(headers)]
    for row in rows or []:
        lines.append(",".join(f'"{str(row.get(header, "") or "").replace(chr(34), chr(34) * 2)}"' for header in headers))
    return ("\n".join(lines) + "\n").encode("utf-8")


def _token_file(tmp_path: Path, monkeypatch, *, expired: bool = False):
    path = tmp_path / "visby-oauth.json"
    path.write_text(json.dumps({
        "access_token": "ACCESS-TOKEN-DO-NOT-LEAK",
        "refresh_token": "REFRESH-TOKEN-DO-NOT-LEAK",
        "token_endpoint": "https://example.invalid/token",
        "client_id": "client-id",
        "expires_at": time.time() - 10 if expired else time.time() + 3600,
    }))
    monkeypatch.setenv("VISBY_OAUTH_TOKEN_FILE", str(path))
    return path


def _task_rows():
    return [
        {"Task ID": "t-low", "Title": "Low", "Priority": "LOW", "Due At": ""},
        {"Task ID": "t-high", "Title": "High", "Priority": "High", "Due At": "2026-12-01T00:00:00Z"},
        {"Task ID": "t-unknown", "Title": "Unknown", "Priority": "critical", "Due At": ""},
        {"Task ID": "t-medium", "Title": "Medium", "Priority": "medium", "Due At": ""},
    ]


READ_ROUTES = {
    "prompt_visibility": "/api/visby/prompt-visibility",
    "competitors": "/api/visby/competitors",
    "citations": "/api/visby/citations",
    "tasks": "/api/visby/tasks",
    "content": "/api/visby/content",
    "gap_analysis": "/api/visby/gap-analysis",
    "reviews": "/api/visby/reviews",
}


def test_status_fields_are_safe_and_reads_are_admin_only(
    monkeypatch, tmp_path, client, db_session, admin_user, test_user,
):
    enable(monkeypatch)
    _token_file(tmp_path, monkeypatch)
    db_session.add(SourceConnection(
        source="visby", external_ref="prj-1", credential_ref="secrets/visby-token", enabled=True,
    ))
    db_session.commit()

    assert login(client, "testwriter", "secret123").status_code == 200
    assert client.get("/api/visby/status").status_code == 403
    for route in READ_ROUTES.values():
        assert client.get(route, params={"domain": DOMAIN}).status_code == 403
    assert client.post(
        "/api/visby/import/tasks",
        data={"domain": DOMAIN, "project_id": "prj-1"},
        files={"file": ("tasks.csv", _csv("tasks", _task_rows()), "text/csv")},
    ).status_code == 403

    assert login(client, "testadmin", "adminpass").status_code == 200
    status = client.get("/api/visby/status").json()
    assert set(status["modules"]) == set(MODULES)
    assert isinstance(status["token_state"], str)
    assert status["tool_count"] == 5
    payload = json.dumps(status)
    for secret in ("ACCESS-TOKEN-DO-NOT-LEAK", "REFRESH-TOKEN-DO-NOT-LEAK", "credential_ref"):
        assert secret not in payload
    for module, route in READ_ROUTES.items():
        response = client.get(route, params={"domain": DOMAIN})
        assert response.status_code == 200
        body = response.json()
        assert body["module"] == module and body["domain"] == DOMAIN and body["rows"] == []
        assert "credential_ref" not in json.dumps(body)

    _token_file(tmp_path, monkeypatch, expired=True)
    assert client.get("/api/visby/status").json()["token_state"] == "expired"


def test_status_flags_reauth_from_run_ledger_without_leaking_error(
    monkeypatch, tmp_path, client, db_session, admin_user,
):
    enable(monkeypatch)
    _token_file(tmp_path, monkeypatch)
    db_session.add(ApiSyncRun(
        source="visby", operation="mcp_summary", endpoint="mcp",
        params_hash="a" * 64, request_fingerprint="b" * 64,
        status="failed", error_code="oauth_refresh_failed",
        error="REFRESH-TOKEN-DO-NOT-LEAK: human re-authorisation required",
    ))
    db_session.commit()
    assert login(client, "testadmin", "adminpass").status_code == 200
    status = client.get("/api/visby/status").json()
    assert status["token_state"] == "reauth_required"
    assert "REFRESH-TOKEN-DO-NOT-LEAK" not in json.dumps(status)


def test_snapshot_insights_are_read_without_invented_or_review_text(
    monkeypatch, tmp_path, client, db_session, admin_user,
):
    enable(monkeypatch)
    _token_file(tmp_path, monkeypatch)
    now = datetime.now(UTC)
    export = ExternalExport(
        source_type="visby_mcp_snapshot", domain=DOMAIN, file_name="snapshot.json",
        file_hash="snapshot-insights-hash", provider="visby", provenance_source="visby",
        import_method="api", capture_method="mcp_summary", is_estimate=True,
        signal_family="visby_simulated_visibility", exported_at=now, data_as_of=now,
        sync_metadata={"methodology_version": "visby-insights-v1"},
        raw_payload={"insights": [
            {
                "_id": "insight-tasks", "projectId": "prj-snapshot",
                "insightType": "TECHNICAL_LANDING_ANALYSIS",
                "insightValues": {"geoScore": 78}, "createdAt": now.isoformat(),
                "tasks": [
                    {"_id": "task-medium", "title": "Medium", "priority": "MEDIUM", "status": "PENDING"},
                    {"_id": "task-high", "title": "High", "priority": "HIGH", "status": "PENDING"},
                    {"_id": "task-urgent", "title": "Urgent", "priority": "URGENT", "status": "PENDING"},
                ],
            },
            {
                "_id": "insight-reviews", "projectId": "prj-snapshot",
                "insightType": "REVIEW_ANALYSIS",
                "insightValues": {"reviews": [{
                    "sourcePlatform": "Forbes Home", "sentiment": "MIXED",
                    "date": now.isoformat(), "url": "https://example.com/review",
                    "review": "PRIVATE REVIEW BODY MUST NOT BE STORED",
                }]}, "createdAt": now.isoformat(), "tasks": [],
            },
            {
                "_id": "insight-gaps", "projectId": "prj-snapshot",
                "insightType": "CITATION_CONTENT_GAP",
                "insightValues": {"gaps": [{
                    "gapId": "gap-1", "citedDomain": "competitor.com", "gapType": "CONTENT_GAP",
                    "citedUrl": "https://competitor.com/guide", "citedTitle": "Competitor guide",
                    "opportunityScore": 85,
                    "affectedPrompts": [{
                        "promptId": "prompt-1", "prompt": "What works?",
                        "funnelType": "TOP_OF_FUNNEL", "yourBrandMentioned": False,
                    }],
                }]}, "createdAt": now.isoformat(), "tasks": [],
            },
            {
                "_id": "insight-brief", "projectId": "prj-snapshot",
                "insightType": "CONTENT_BRIEF_GENERATION",
                "insightValues": {"brief": {"contentId": "content-1", "title": "A brief", "text": "secret brief body"}},
                "createdAt": now.isoformat(), "updatedAt": now.isoformat(), "tasks": [],
            },
        ]},
    )
    db_session.add(export)
    db_session.flush()
    db_session.add(VisbyProject(
        workspace_id="ws-snapshot", project_id="prj-snapshot", domain=DOMAIN,
        source_export_id=export.id, source_kind="mcp_summary",
        methodology_version="visby-insights-v1", is_estimate=True,
        signal_family="visby_simulated_visibility", provenance_source="visby",
        import_method="api", capture_method="mcp_summary",
    ))
    db_session.commit()
    assert login(client, "testadmin", "adminpass").status_code == 200

    tasks = client.get("/api/visby/tasks", params={"domain": DOMAIN}).json()["rows"]
    assert [row["task_id"] for row in tasks] == ["task-high", "task-medium", "task-urgent"]
    assert [row["priority_rank"] for row in tasks] == [3, 2, None]
    assert all(row["source_kind"] == "mcp_summary_insights" for row in tasks)

    reviews = client.get("/api/visby/reviews", params={"domain": DOMAIN}).json()["rows"]
    assert reviews[0]["platform"] == "Forbes Home"
    assert reviews[0]["rating"] is None
    assert "PRIVATE REVIEW BODY MUST NOT BE STORED" not in json.dumps(reviews)

    gaps = client.get("/api/visby/gap-analysis", params={"domain": DOMAIN}).json()["rows"]
    assert gaps[0]["gap_type"] == "CONTENT_GAP"
    assert gaps[0]["competitor"] == "competitor.com"
    assert gaps[0]["recommended_task_id"] is None

    contents = client.get("/api/visby/content", params={"domain": DOMAIN}).json()["rows"]
    assert contents[0]["content_id"] == "content-1"
    assert contents[0]["url"] is None
    assert "secret brief body" not in json.dumps(contents)

    visibility = client.get("/api/visby/prompt-visibility", params={"domain": DOMAIN}).json()["rows"]
    assert visibility[0]["prompt_id"] == "prompt-1"
    assert visibility[0]["prompt"] == "What works?"
    assert visibility[0]["mentioned"] is False
    assert visibility[0]["engine"] is None and visibility[0]["visibility_score"] is None
    assert visibility[0]["source_kind"] == "mcp_summary_insights"

    competitors = client.get("/api/visby/competitors", params={"domain": DOMAIN}).json()["rows"]
    assert competitors[0]["competitor"] == "competitor.com"
    assert competitors[0]["share_of_voice"] is None
    assert competitors[0]["engine"] is None
    assert competitors[0]["source_kind"] == "mcp_summary_insights"

    citations = client.get("/api/visby/citations", params={"domain": DOMAIN}).json()["rows"]
    assert citations[0]["cited_url"] == "https://competitor.com/guide"
    assert citations[0]["cited_domain"] == "competitor.com"
    assert citations[0]["source_title"] == "Competitor guide"
    assert citations[0]["prompt"] == "What works?"
    assert citations[0]["position"] is None and citations[0]["is_own_domain"] is None
    assert citations[0]["source_kind"] == "mcp_summary_insights"


def test_legacy_data_insights_and_unlist_citations_are_read(db_session):
    now = datetime.now(UTC)
    export = ExternalExport(
        source_type="visby_mcp_snapshot", domain="legacy.example", file_name="snapshot.json",
        file_hash="snapshot-legacy-hash", provider="visby", provenance_source="visby",
        import_method="api", capture_method="mcp_summary", is_estimate=True,
        signal_family="visby_simulated_visibility", exported_at=now, data_as_of=now,
        raw_payload={"data": {"insights": [{
            "_id": "insight-unlist", "projectId": "prj-legacy",
            "insightType": "UNLIST_REASONS_ANALYSIS",
            "insightValues": {"citations": [{
                "title": "Reference", "url": "https://reference.example/a",
                "domain": "reference.example",
            }], "brands": []},
            "createdAt": now.isoformat(), "tasks": [],
        }]}},
    )
    db_session.add(export)
    db_session.flush()
    db_session.add(VisbyProject(
        workspace_id="ws-legacy", project_id="prj-legacy", domain="legacy.example",
        source_export_id=export.id, source_kind="mcp_summary", is_estimate=True,
        signal_family="visby_simulated_visibility", provenance_source="visby",
        import_method="api", capture_method="mcp_summary",
    ))
    db_session.commit()

    citations = module_rows(db_session, module="citations", domain="legacy.example")
    assert citations[0]["cited_url"] == "https://reference.example/a"
    assert citations[0]["cited_domain"] == "reference.example"
    assert citations[0]["source_title"] == "Reference"
    assert citations[0]["prompt"] is None
    assert citations[0]["source_kind"] == "mcp_summary_insights"


def test_strict_header_validation_and_unknown_module(client, db_session, admin_user, monkeypatch):
    enable(monkeypatch)
    assert login(client, "testadmin", "adminpass").status_code == 200

    bad_alias = _csv("tasks", _task_rows(), headers=["Task Id", "Priority"])
    response = client.post(
        "/api/visby/import/tasks",
        data={"domain": DOMAIN, "project_id": "prj-1"},
        files={"file": ("tasks.csv", bad_alias, "text/csv")},
    )
    assert response.status_code == 422
    assert "Unexpected tasks CSV headers" in response.json()["detail"]
    assert "Task ID" in response.json()["detail"]

    missing_key = _csv("reviews", headers=["Platform", "Rating"])
    response = client.post(
        "/api/visby/import/reviews",
        data={"domain": DOMAIN, "project_id": "prj-1"},
        files={"file": ("reviews.csv", missing_key, "text/csv")},
    )
    assert response.status_code == 422
    assert "Review ID" in response.json()["detail"]

    unknown = client.post(
        "/api/visby/import/secret_module",
        data={"domain": DOMAIN, "project_id": "prj-1"},
        files={"file": ("x.csv", b"ID\nx\n", "text/csv")},
    )
    assert unknown.status_code == 422
    with pytest.raises(VisbyCsvError):
        import_module_csv(db_session, module="tasks", domain=DOMAIN, project_id="prj-1",
                          content=_csv("tasks", headers=["Task ID", "Bogus"]))


def test_hash_dedupe_and_success_audit(client, db_session, admin_user, monkeypatch):
    enable(monkeypatch)
    assert login(client, "testadmin", "adminpass").status_code == 200
    payload = _csv("tasks", _task_rows())
    args = {"data": {"domain": DOMAIN, "project_id": "prj-1", "methodology_version": "v1"}}
    first = client.post(
        "/api/visby/import/tasks", files={"file": ("tasks.csv", payload, "text/csv")}, **args
    )
    assert first.status_code == 200
    assert first.json()["imported"] == 4
    second = client.post(
        "/api/visby/import/tasks", files={"file": ("tasks.csv", payload, "text/csv")}, **args
    )
    assert second.status_code == 200
    assert second.json()["skipped"] == "duplicate_hash"
    assert db_session.query(ExternalExport).count() == 1
    assert db_session.query(VisbyTask).count() == 4
    audit = db_session.query(AuditLog).filter(AuditLog.action == "visby.module_imported").all()
    assert len(audit) == 1
    assert audit[0].detail == "tasks:example.com"

    # A different byte string is a new export, not an update in place.
    changed = client.post(
        "/api/visby/import/tasks",
        files={"file": ("tasks.csv", _csv("tasks", _task_rows()[:1]), "text/csv")}, **args
    )
    assert changed.status_code == 200
    assert db_session.query(ExternalExport).count() == 2
    assert db_session.query(VisbyTask).count() == 5


def test_task_priority_order_nulls_and_ties(client, db_session, admin_user, monkeypatch):
    enable(monkeypatch)
    assert login(client, "testadmin", "adminpass").status_code == 200
    response = client.post(
        "/api/visby/import/tasks",
        data={"domain": DOMAIN, "project_id": "prj-1"},
        files={"file": ("tasks.csv", _csv("tasks", _task_rows()), "text/csv")},
    )
    assert response.status_code == 200

    rows = client.get("/api/visby/tasks", params={"domain": DOMAIN}).json()["rows"]
    ids = [row["task_id"] for row in rows]
    assert ids == ["t-high", "t-medium", "t-low", "t-unknown"]
    ranks = {row["task_id"]: row["priority_rank"] for row in rows}
    assert ranks == {"t-high": 3, "t-medium": 2, "t-low": 1, "t-unknown": None}
    unknown = next(row for row in rows if row["task_id"] == "t-unknown")
    assert unknown["due_at"] is None
    high = next(row for row in rows if row["task_id"] == "t-high")
    assert high["due_at"].startswith("2026-12-01T00:00:00")
    assert "credential_ref" not in json.dumps(rows)

    # Stable ties: newer observation first, id only breaks exact ties.
    now = datetime.now(UTC)
    db_session.query(VisbyTask).filter(VisbyTask.task_id == "t-medium").update(
        {"observed_at": now - timedelta(days=2)}
    )
    db_session.query(VisbyTask).filter(VisbyTask.task_id == "t-high").update(
        {"observed_at": now - timedelta(days=1)}
    )
    db_session.commit()
    ordered = module_rows(db_session, module="tasks", domain=DOMAIN)
    assert [row["task_id"] for row in ordered[:2]] == ["t-high", "t-medium"]


def test_module_reads_carry_provenance_and_keep_nulls(monkeypatch, db_session):
    enable(monkeypatch)
    fixtures = {
        "prompt_visibility": [
            {"Prompt": "best plumber", "Engine": "chatgpt", "Visibility Score": ""},
        ],
        "competitors": [
            {"Competitor": "Rival", "Engine": "claude", "Share of Voice": "", "Visibility Score": ""},
        ],
        "citations": [
            {"Prompt": "best plumber", "Engine": "chatgpt", "Cited URL": "https://example.com/a",
             "Cited Domain": "example.com", "Own Domain": "", "Citation Position": "2"},
        ],
        "content": [{"Content ID": "c-1", "Title": "Guide", "Status": "draft", "URL": ""}],
        "gap_analysis": [{"Gap ID": "g-1", "Prompt": "best plumber", "Opportunity Score": ""}],
        "reviews": [{"Review ID": "r-1", "Platform": "g2", "Rating": "", "Reviewed At": ""}],
    }
    for module, rows in fixtures.items():
        result = import_module_csv(db_session, module=module, domain=DOMAIN,
                                   project_id="prj-1", content=_csv(module, rows))
        assert result["imported"] == 1

    rows = module_rows(db_session, module="citations", domain=DOMAIN)
    assert len(rows) == 1
    assert rows[0]["prompt"] == "best plumber"
    assert rows[0]["cited_url"] == "https://example.com/a"
    assert rows[0]["citation_position"] == 2
    assert rows[0]["position"] == 2
    assert rows[0]["prompt_text"] == "best plumber"
    assert rows[0]["is_own_domain"] is None
    competitor = module_rows(db_session, module="competitors", domain=DOMAIN)[0]
    assert competitor["competitor"] == "Rival" and competitor["share_of_voice"] is None
    assert rows[0]["provenance_source"] == "visby"
    assert rows[0]["import_method"] == "file"
    assert rows[0]["capture_method"] == "citations_csv"
    assert rows[0]["is_estimate"] is True
    assert db_session.query(VisbyCitation).count() == 1

    gap = module_rows(db_session, module="gap_analysis", domain=DOMAIN)[0]
    assert gap["opportunity_score"] is None
    review = module_rows(db_session, module="reviews", domain=DOMAIN)[0]
    assert review["rating"] is None and review["reviewed_at"] is None
    assert db_session.query(VisbyReview).one().rating is None
    content = module_rows(db_session, module="content", domain=DOMAIN)[0]
    assert content["created_at"] is None and content["updated_at"] is None
    visibility = module_rows(db_session, module="prompt_visibility", domain=DOMAIN)[0]
    assert visibility["visibility_score"] is None
    assert visibility["prompt"] == "best plumber" and visibility["prompt_text"] == "best plumber"
    assert db_session.query(VisbyObservation).count() >= 2

    for module in MODULES:
        payload = json.dumps(module_rows(db_session, module=module, domain=DOMAIN))
        assert "credential_ref" not in payload
        assert "TOKEN" not in payload


def test_weekly_module_task_is_inert_without_sanctioned_source(monkeypatch):
    monkeypatch.delenv("VISBY_MODULE_SOURCE_DIR", raising=False)
    enable(monkeypatch, approved=False)
    assert visby_modules_weekly.apply().get("return_value") == {"skipped": "not_approved"}
    enable(monkeypatch, approved=True)
    assert visby_modules_weekly.apply().get("return_value") == {"skipped": "no_sanctioned_source"}
