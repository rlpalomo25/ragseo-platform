"""Visby two-track ingest: official Prompt Visibility CSV + five-tool MCP summary.

Both tracks are append-only and scoped to an ``external_exports`` hash. Visby
visibility is a sampled, vendor-computed estimate: it is never written to
``ai_overview_impressions``, ``search_console_daily`` or ``ga4_events``, and
Perplexity/Copilot rows are traffic sources, not visibility engines.
"""

import csv
import hashlib
import io
from datetime import UTC, date, datetime
from urllib.parse import urlparse

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.external import ExternalExport
from app.models.visby import (
    VisbyBrandMention,
    VisbyCitation,
    VisbyCompetitorBenchmark,
    VisbyObservation,
    VisbyProject,
    VisbyPrompt,
    VisbyPromptSetVersion,
    VisbyTrafficDaily,
)
from app.services.source_limits import source_lock
from app.services.source_runs import (
    canonical_json,
    fail_run,
    finish_run,
    record_observation,
    request_fingerprint,
    start_run,
)
from app.services.visby_client import VisbyMcpClient
from app.services.visby_oauth import visby_token_provider

TRAFFIC_ONLY_ENGINES = frozenset({"perplexity", "copilot"})
CSV_HEADERS = {
    "Prompt": "text", "Engine": "engine", "Visibility Score": "visibility_score",
    "Mentioned": "mentioned", "Mention Count": "mention_count", "Position": "position",
    "Answers Analyzed": "answers_analyzed", "Observed At": "observed_at",
}


class VisbyCsvError(ValueError):
    pass


class VisbyEngineError(ValueError):
    pass


class VisbyProjectNotFound(ValueError):
    pass


def _guard(settings) -> bool:
    return settings.source_enabled("visby") and settings.source_approved("visby")


def _host(value: str) -> str:
    url = value if "://" in value else f"https://{value}"
    return (urlparse(url).hostname or value).strip().lower().removeprefix("www.")


def resolve_project(client: VisbyMcpClient, domain: str) -> tuple[str, str]:
    """Resolve a domain to the live Visby workspaceId/projectId pair."""
    payload = client.call_tool("list_workspaces", {}).get("data")
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        payload = payload["data"]
    workspaces = payload.get("workspaces", []) if isinstance(payload, dict) else []
    target = _host(domain)
    for workspace in workspaces:
        workspace_id = workspace.get("workspaceId") or workspace.get("workspace_id")
        for project in workspace.get("projects", []):
            website = project.get("website") or project.get("domain") or ""
            if _host(website) != target:
                continue
            project_id = (
                project.get("_id") or project.get("projectId") or project.get("project_id")
            )
            if workspace_id and project_id:
                return str(workspace_id), str(project_id)
    raise VisbyProjectNotFound(f"No Visby project matches {domain}")


def validate_engine(engine: str, *, role: str) -> str:
    """Visibility engines and traffic-only engines are distinct families."""
    settings = get_settings()
    name = engine.strip().lower()
    visibility = {item.lower() for item in settings.visby_visibility_engine_list}
    if role == "visibility":
        if name in TRAFFIC_ONLY_ENGINES:
            raise VisbyEngineError(f"{engine} is a traffic source, not a visibility engine")
        if name not in visibility:
            raise VisbyEngineError(f"Unknown/unenabled Visby visibility engine: {engine}")
    elif role == "traffic":
        if name not in TRAFFIC_ONLY_ENGINES and name not in visibility:
            raise VisbyEngineError(f"Unknown Visby traffic source: {engine}")
    else:
        raise VisbyEngineError(f"Unknown engine role: {role}")
    return name


def _export(db, *, run_id, fingerprint, domain, file_hash, source_kind, rows=0, metadata=None, file_name="snapshot.json"):
    # Every official module CSV is a file import; only the MCP summary is API.
    is_csv = source_kind.endswith("_csv")
    export = ExternalExport(
        source_type=f"visby_{source_kind}" if is_csv else "visby_mcp_snapshot",
        domain=domain,
        file_name=file_name,
        file_hash=file_hash,
        exported_at=datetime.now(UTC),
        row_count=rows,
        status="api",
        provider="visby",
        provenance_source="visby",
        import_method="file" if is_csv else "api",
        capture_method=source_kind,
        request_fingerprint=fingerprint,
        data_as_of=datetime.now(UTC),
        is_estimate=True,
        signal_family="visby_simulated_visibility",
        completeness="snapshot",
        sync_metadata=metadata or {"estimate_only": True},
        sync_run_id=run_id,
    )
    db.add(export)
    db.flush()
    return export


def _num(value, *, integer: bool = False):
    """NULL stays NULL. Zero is only stored when the vendor sent an explicit 0."""
    if value is None or str(value).strip() in ("", "N/A", "-"):
        return None
    number = float(str(value).replace(",", ""))
    return int(number) if integer else number


def _bool_or_none(value):
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _provenance(source_kind, methodology_version, module):
    return {
        "provenance_source": "visby",
        "import_method": "file" if source_kind.endswith("_csv") else "api",
        "capture_method": source_kind,
        "is_estimate": True,
        "signal_family": "visby_simulated_visibility" if module == "visibility" else "visby_referral_traffic",
        "data_as_of": datetime.now(UTC),
        "source_kind": source_kind,
        "methodology_version": methodology_version,
        "raw_payload": {"vendor_methodology": "visby", "estimate_only": True},
    }


def _ensure_project(db, *, domain, project_id, snapshot, source_export_id, run_id, source_kind, methodology_version):
    project = db.query(VisbyProject).filter(VisbyProject.project_id == project_id).one_or_none()
    if project is None:
        project = VisbyProject(
            project_id=project_id,
            workspace_id=str(snapshot.get("workspace_id") or "unknown"),
            domain=domain,
            brand=snapshot.get("brand"),
            engines=snapshot.get("engines") or [],
            engine_set_version=hashlib.sha256(canonical_json(snapshot.get("engines") or []).encode()).hexdigest()[:16],
            language=snapshot.get("language"),
            location=snapshot.get("location"),
            source_export_id=source_export_id,
            sync_run_id=run_id,
            **_provenance(source_kind, methodology_version, "visibility"),
        )
        db.add(project)
        db.flush()
    elif snapshot.get("workspace_id") and project.workspace_id in ("", "unknown"):
        # Older snapshots predate the live tool's workspace resolution.
        project.workspace_id = str(snapshot["workspace_id"])
    return project


def _store_observations(
    db, *, domain, project_id, rows, source_export_id, run_id, source_kind,
    methodology_version, prompt_set_version, competitor_set_version,
) -> int:
    stored = 0
    for item in rows:
        engine = validate_engine(str(item.get("engine") or ""), role="visibility")
        prompt_id = str(item.get("prompt_id") or item.get("Prompt ID") or item.get("text") or "")
        if not prompt_id:
            continue
        prompt = db.query(VisbyPrompt).filter(
            VisbyPrompt.project_id == project_id, VisbyPrompt.prompt_id == prompt_id
        ).one_or_none()
        if prompt is None:
            prompt = VisbyPrompt(
                project_id=project_id,
                prompt_id=prompt_id,
                text=str(item.get("text") or item.get("prompt") or prompt_id),
                funnel_stage=item.get("funnel_stage"),
                tags=item.get("tags"),
                is_branded=bool(item.get("is_branded", False)),
                language=item.get("language"),
                location=item.get("location"),
                prompt_set_version=prompt_set_version,
                first_seen_at=datetime.now(UTC),
                source_export_id=source_export_id,
                sync_run_id=run_id,
                **_provenance(source_kind, methodology_version, "visibility"),
            )
            db.add(prompt)
            db.flush()
        observed = item.get("observed_at") or datetime.now(UTC).isoformat()
        observed_at = observed if isinstance(observed, datetime) else datetime.fromisoformat(str(observed).replace("Z", "+00:00"))
        visibility_score = _num(item.get("visibility_score", item.get("Visibility Score")))
        answers = _num(item.get("answers_analyzed", item.get("Answers Analyzed")), integer=True)
        observation = VisbyObservation(
            project_id=project_id,
            prompt_id=prompt_id,
            engine=engine,
            run_index=int(item.get("run_index") or 1),
            visibility_score=visibility_score,
            mentioned=_bool_or_none(item.get("mentioned")),
            mention_count=_num(item.get("mention_count", item.get("Mention Count")), integer=True),
            position=_num(item.get("position", item.get("Position"))),
            sentiment=item.get("sentiment"),
            intent=item.get("intent"),
            answers_analyzed=answers,
            answer_text_hash=item.get("answer_text_hash"),
            model_version_hint=item.get("model_version_hint"),
            prompt_set_version=prompt_set_version,
            competitor_set_version=competitor_set_version,
            observed_at=observed_at,
            source_export_id=source_export_id,
            sync_run_id=run_id,
            **_provenance(source_kind, methodology_version, "visibility"),
        )
        db.add(observation)
        db.flush()
        for citation in item.get("citations") or []:
            db.add(VisbyCitation(
                observation_id=observation.id,
                cited_url=str(citation.get("url") or citation.get("cited_url") or ""),
                cited_domain=citation.get("domain"),
                is_own_domain=_bool_or_none(citation.get("is_own_domain")),
                citation_position=citation.get("position"),
                source_title=citation.get("title"),
                source_export_id=source_export_id,
                sync_run_id=run_id,
                **_provenance(source_kind, methodology_version, "visibility"),
            ))
        for mention in item.get("brand_mentions") or []:
            db.add(VisbyBrandMention(
                observation_id=observation.id,
                brand_name=str(mention.get("brand") or mention.get("brand_name") or ""),
                is_own_brand=bool(mention.get("is_own_brand", False)),
                mention_position=mention.get("position"),
                sentiment=mention.get("sentiment"),
                source_export_id=source_export_id,
                sync_run_id=run_id,
                **_provenance(source_kind, methodology_version, "visibility"),
            ))
        if visibility_score is not None:
            record_observation(
                db, source="visby", subject_type="prompt", subject=prompt_id,
                metric="visby.visibility_score", value=visibility_score,
                is_estimate=True, signal_family="visby_simulated_visibility",
                source_ref=domain,
                lang=item.get("language"), loc_id=item.get("location"),
                data_as_of=observed_at,
                raw_payload={
                    "engine": engine, "answers_analyzed": answers,
                    "methodology_version": methodology_version, "estimate_only": True,
                },
            )
        stored += 1
    return stored


def sync_mcp_summary(
    db: DBSession,
    *,
    domain: str,
    project_id: str = "",
    workspace_id: str = "",
    snapshot: dict | None = None,
    client: VisbyMcpClient | None = None,
) -> dict:
    """One sanctioned MCP visibility-summary read, appended as a new snapshot."""
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved"}
    if snapshot is None:
        client = client or VisbyMcpClient(token_provider=visby_token_provider)
        if not workspace_id or not project_id or project_id == domain:
            resolved_ws, resolved_id = resolve_project(client, domain)
            workspace_id = workspace_id or resolved_ws
            if not project_id or project_id == domain:
                project_id = resolved_id
        result = client.call_tool(
            "get_visibility_summary", {"workspaceId": workspace_id, "projectId": project_id}
        )
        snapshot = dict(result["data"])
        # Keep the resolved workspace on the append-only snapshot: the live tool
        # response contains only insights, so this is the only provenance for it.
        if workspace_id:
            snapshot["workspace_id"] = workspace_id
    fingerprint = request_fingerprint("visby", "visibility_summary", {"project_id": project_id, "snapshot": canonical_json(snapshot)})
    file_hash = hashlib.sha256(fingerprint.encode()).hexdigest()
    if db.query(ExternalExport).filter(ExternalExport.file_hash == file_hash).first() is not None:
        return {"skipped": "duplicate_hash"}
    with source_lock("visby", f"summary:{project_id}", ttl_seconds=600) as acquired:
        if not acquired:
            return {"skipped": "locked"}
        run = start_run(
            db, source="visby", operation="visibility_summary", params={"project_id": project_id},
            endpoint=settings.visby_mcp_url or "mcp", property_ref=domain,
        )
        try:
            methodology_version = str(snapshot.get("methodology_version") or "unversioned")
            prompt_set_version = str(snapshot.get("prompt_set_version") or hashlib.sha256(
                canonical_json(snapshot.get("prompts") or []).encode()).hexdigest()[:16])
            competitor_set_version = str(snapshot.get("competitor_set_version") or hashlib.sha256(
                canonical_json(snapshot.get("competitors") or []).encode()).hexdigest()[:16])
            export = _export(
                db, run_id=run.id, fingerprint=fingerprint, domain=domain, file_hash=file_hash,
                source_kind="mcp_summary",
                metadata={
                    "methodology_version": methodology_version,
                    "prompt_set_version": prompt_set_version,
                    "competitor_set_version": competitor_set_version,
                },
            )
            export.raw_payload = snapshot
            _ensure_project(
                db, domain=domain, project_id=project_id, snapshot=snapshot,
                source_export_id=export.id, run_id=run.id, source_kind="mcp_summary",
                methodology_version=methodology_version,
            )
            db.add(VisbyPromptSetVersion(
                project_id=project_id, version=prompt_set_version,
                activated_at=datetime.now(UTC),
                checksum=hashlib.sha256(prompt_set_version.encode()).hexdigest(),
                archived_prompt_count=int(snapshot.get("archived_prompt_count") or 0),
                source_export_id=export.id, sync_run_id=run.id,
                **_provenance("mcp_summary", methodology_version, "visibility"),
            ))
            rows = snapshot.get("observations") or snapshot.get("prompts") or []
            if isinstance(rows, dict):
                rows = [rows]
            stored = _store_observations(
                db, domain=domain, project_id=project_id, rows=[row for row in rows if isinstance(row, dict)],
                source_export_id=export.id, run_id=run.id, source_kind="mcp_summary",
                methodology_version=methodology_version, prompt_set_version=prompt_set_version,
                competitor_set_version=competitor_set_version,
            )
            for bench in snapshot.get("competitors") or []:
                db.add(VisbyCompetitorBenchmark(
                    project_id=project_id,
                    engine=validate_engine(str(bench.get("engine") or ""), role="visibility"),
                    funnel_stage=bench.get("funnel_stage"),
                    competitor_id=str(bench.get("competitor_id") or bench.get("name") or ""),
                    share_of_voice=_num(bench.get("share_of_voice")),
                    mention_rate=_num(bench.get("mention_rate")),
                    avg_position=_num(bench.get("avg_position")),
                    visibility_score=_num(bench.get("visibility_score")),
                    competitor_set_version=competitor_set_version,
                    source_export_id=export.id, sync_run_id=run.id,
                    **_provenance("mcp_summary", methodology_version, "visibility"),
                ))
            stored += _store_traffic(db, snapshot=snapshot, domain=domain, project_id=project_id,
                                     source_export_id=export.id, run_id=run.id,
                                     methodology_version=methodology_version)
            finish_run(db, run, rows=stored)
            db.commit()
            return {
                "project_id": project_id, "rows": stored,
                "methodology_version": methodology_version,
                "prompt_set_version": prompt_set_version,
                "note": "Visby visibility is sampled; do not compare to GSC impressions directly.",
            }
        except Exception as exc:
            fail_run(db, run, error=str(exc), error_code=getattr(exc, "error_code", type(exc).__name__))
            db.commit()
            raise


def _store_traffic(db, *, snapshot, domain, project_id, source_export_id, run_id, methodology_version) -> int:
    stored = 0
    for row in snapshot.get("traffic") or []:
        engine = validate_engine(str(row.get("source_engine") or row.get("engine") or ""), role="traffic")
        day = date.fromisoformat(str(row.get("day"))[:10])
        db.add(VisbyTrafficDaily(
            project_id=project_id, domain=domain, source_engine=engine, day=day,
            sessions=_num(row.get("sessions"), integer=True),
            page_views=_num(row.get("page_views"), integer=True),
            conversions=_num(row.get("conversions"), integer=True),
            revenue=_num(row.get("revenue")),
            engagement_seconds=_num(row.get("engagement_seconds")),
            source_export_id=source_export_id, sync_run_id=run_id,
            **_provenance("mcp_summary", methodology_version, "traffic"),
        ))
        stored += 1
    return stored


def import_prompt_csv(
    db: DBSession, *, domain: str, project_id: str, content: bytes,
    methodology_version: str = "unversioned", file_name: str = "prompt-visibility.csv",
) -> dict:
    """Strict, hash-deduped import of the official Prompt Visibility CSV."""
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved"}
    file_hash = hashlib.sha256(content).hexdigest()
    if db.query(ExternalExport).filter(ExternalExport.file_hash == file_hash).first() is not None:
        return {"skipped": "duplicate_hash", "file_hash": file_hash}
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    headers = set(reader.fieldnames or [])
    if not headers or not headers.issubset(set(CSV_HEADERS)) or "Prompt" not in headers or "Engine" not in headers:
        raise VisbyCsvError(
            f"Unexpected Prompt Visibility CSV headers: {sorted(headers)}. Update CSV_HEADERS explicitly."
        )
    rows = [{CSV_HEADERS[key]: value for key, value in raw.items() if key in CSV_HEADERS and value != ""}
            for raw in reader]
    fingerprint = request_fingerprint("visby", "prompt_csv", {"file_hash": file_hash, "project_id": project_id})
    run = start_run(
        db, source="visby", operation="prompt_csv", params={"file_hash": file_hash, "project_id": project_id},
        endpoint="upload", property_ref=domain,
    )
    export = _export(
        db, run_id=run.id, fingerprint=fingerprint, domain=domain, file_hash=file_hash,
        source_kind="prompt_csv", rows=len(rows), file_name=file_name,
        metadata={"methodology_version": methodology_version},
    )
    prompt_set_version = hashlib.sha256(canonical_json([row.get("text") for row in rows]).encode()).hexdigest()[:16]
    _ensure_project(
        db, domain=domain, project_id=project_id, snapshot={"brand": domain},
        source_export_id=export.id, run_id=run.id, source_kind="prompt_csv",
        methodology_version=methodology_version,
    )
    stored = _store_observations(
        db, domain=domain, project_id=project_id, rows=rows, source_export_id=export.id,
        run_id=run.id, source_kind="prompt_csv", methodology_version=methodology_version,
        prompt_set_version=prompt_set_version, competitor_set_version="unversioned",
    )
    finish_run(db, run, rows=stored)
    db.commit()
    return {"imported": stored, "file_hash": file_hash, "prompt_set_version": prompt_set_version}


def methodology_changed(db: DBSession, *, domain: str, version: str) -> bool:
    """A score change caused by a vendor methodology fix is not a real trend."""
    latest = (
        db.query(VisbyObservation.methodology_version)
        .join(VisbyProject, VisbyProject.project_id == VisbyObservation.project_id)
        .filter(VisbyProject.domain == domain)
        .distinct()
        .all()
    )
    known = {row[0] for row in latest}
    return bool(known) and version not in known


def fusion_rows(db: DBSession, *, domain: str, day: date) -> list[dict]:
    """Read model: side-by-side signals with provenance; never summed."""
    from app.models.external import MetricObservation

    rows = (
        db.query(MetricObservation)
        .filter(MetricObservation.source_ref == domain)
        .all()
    )
    return [
        {
            "metric": row.metric,
            "value": row.value,
            "signal_family": row.signal_family,
            "is_estimate": row.is_estimate,
            "data_as_of": row.data_as_of.isoformat() if row.data_as_of else None,
            "raw_payload": row.raw_payload,
        }
        for row in rows
        if row.data_as_of and row.data_as_of.date() == day
    ]
