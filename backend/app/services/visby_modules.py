"""Seven official Visby report modules: strict CSV ingest and read models.

Every module is vendor-sampled, append-only and scoped to one external export.
Unknown schemas, engines and priority labels fail loudly; blank cells stay NULL
rather than becoming zero. Module estimates are never mixed with measured
GSC/GA4 facts, and no credentials or raw tokens are ever read from a row.
"""

import csv
import hashlib
import io
from datetime import datetime
from typing import Any

from sqlalchemy import and_, case, func
from sqlalchemy.orm import Session as DBSession

from app.models.external import ExternalExport
from app.models.visby import (
    VisbyCitation,
    VisbyCompetitorBenchmark,
    VisbyContent,
    VisbyGapAnalysis,
    VisbyObservation,
    VisbyProject,
    VisbyPrompt,
    VisbyReview,
    VisbyTask,
)
from app.services.source_runs import (
    canonical_json,
    fail_run,
    finish_run,
    request_fingerprint,
    start_run,
)
from app.services.visby_sync import (
    VisbyCsvError,
    _bool_or_none,
    _ensure_project,
    _export,
    _num,
    _provenance,
    _store_observations,
    import_prompt_csv,
    validate_engine,
)

MODULES = (
    "prompt_visibility", "competitors", "citations", "tasks", "content",
    "gap_analysis", "reviews",
)
SOURCE_KINDS = {module: f"{module}_csv" for module in MODULES}
CSV_HEADERS: dict[str, dict[str, str]] = {
    "prompt_visibility": {
        "Prompt": "text", "Engine": "engine", "Visibility Score": "visibility_score",
        "Mentioned": "mentioned", "Mention Count": "mention_count", "Position": "position",
        "Answers Analyzed": "answers_analyzed", "Observed At": "observed_at",
    },
    "competitors": {
        "Competitor": "competitor", "Engine": "engine", "Share of Voice": "share_of_voice",
        "Mention Rate": "mention_rate", "Average Position": "avg_position",
        "Visibility Score": "visibility_score", "Funnel Stage": "funnel_stage",
    },
    "citations": {
        "Prompt": "prompt", "Engine": "engine", "Cited URL": "cited_url",
        "Cited Domain": "cited_domain", "Own Domain": "own_domain",
        "Citation Position": "citation_position", "Source Title": "source_title",
        "Observed At": "observed_at",
    },
    "tasks": {
        "Task ID": "task_id", "Title": "title", "Description": "description",
        "Status": "status", "Priority": "priority", "Impact": "impact",
        "Category": "category", "Page URL": "page_url", "Due At": "due_at",
    },
    "content": {
        "Content ID": "content_id", "Title": "title", "Status": "status",
        "Brief ID": "brief_id", "URL": "url", "Funnel Stage": "funnel_stage",
        "Created At": "created_at", "Updated At": "updated_at",
    },
    "gap_analysis": {
        "Gap ID": "gap_id", "Prompt": "prompt", "Competitor": "competitor",
        "Gap Type": "gap_type", "Opportunity Score": "opportunity_score",
        "Funnel Stage": "funnel_stage", "Recommended Task ID": "recommended_task_id",
        "Recommended Content ID": "recommended_content_id",
    },
    "reviews": {
        "Review ID": "review_id", "Platform": "platform", "Rating": "rating",
        "Sentiment": "sentiment", "Reviewed At": "reviewed_at", "Source URL": "source_url",
    },
}
REQUIRED_HEADERS = {
    "prompt_visibility": "Prompt",
    "competitors": "Competitor",
    "citations": "Cited URL",
    "tasks": "Task ID",
    "content": "Content ID",
    "gap_analysis": "Gap ID",
    "reviews": "Review ID",
}
PRIORITY_RANK = {"high": 3, "medium": 2, "low": 1}
NOTE = (
    "Vendor-sampled Visby estimates from official CSVs and MCP snapshot insights, with "
    "provenance; snapshot-derived visibility rows are partial and missing values stay null. "
    "These rows are never summed with measured GSC/GA4 facts."
)


class VisbyModuleCsvError(VisbyCsvError):
    """Raised for a module CSV whose schema or required values are not sanctioned."""


def _parse_csv(module: str, content: bytes) -> list[dict[str, Any]]:
    expected = CSV_HEADERS[module]
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    headers = list(reader.fieldnames or [])
    unknown = sorted(set(headers) - set(expected))
    required = REQUIRED_HEADERS[module]
    if (
        not headers
        or unknown
        or len(headers) != len(set(headers))
        or required not in headers
    ):
        raise VisbyModuleCsvError(
            f"Unexpected {module} CSV headers: {sorted(set(headers))}. "
            f"Expected a subset of {sorted(expected)} with required column '{required}'. "
            "Update CSV_HEADERS explicitly; aliases are never guessed."
        )
    rows: list[dict[str, Any]] = []
    for raw in reader:
        row = {}
        for header, key in expected.items():
            value = raw.get(header)
            value = value.strip() if isinstance(value, str) else value
            row[key] = value if value not in (None, "") else None
        if any(value is not None for value in row.values()):
            rows.append(row)
    if not rows:
        raise VisbyModuleCsvError(f"{module} CSV contains no data rows")
    return rows


def _dt(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _rank(value: Any) -> int | None:
    """Only explicit high/medium/low labels get a rank; anything else is NULL."""
    if value is None:
        return None
    return PRIORITY_RANK.get(str(value).strip().lower())


def _store_module_rows(
    db, *, module: str, project_id: str, rows: list[dict[str, Any]],
    export, run, methodology_version: str, source_kind: str,
) -> int:
    prov = _provenance(source_kind, methodology_version, "visibility")

    if module == "competitors":
        competitors = []
        for row in rows:
            competitor = row.get("competitor")
            if not competitor:
                raise VisbyModuleCsvError("Competitor is required on every competitors row")
            if not row.get("engine"):
                raise VisbyModuleCsvError("Engine is required on every competitors row; it is never inferred")
            competitors.append(competitor)
            db.add(VisbyCompetitorBenchmark(
                project_id=project_id,
                engine=validate_engine(str(row["engine"]), role="visibility"),
                funnel_stage=row.get("funnel_stage"),
                competitor_id=competitor,
                share_of_voice=_num(row.get("share_of_voice")),
                mention_rate=_num(row.get("mention_rate")),
                avg_position=_num(row.get("avg_position")),
                visibility_score=_num(row.get("visibility_score")),
                competitor_set_version=hashlib.sha256(
                    canonical_json(sorted(competitors)).encode()
                ).hexdigest()[:16],
                source_export_id=export.id, sync_run_id=run.id, **dict(prov),
            ))

    elif module == "citations":
        # One observation per prompt/engine/observed-at keeps the existing
        # observation uniqueness constraint intact while preserving every URL.
        grouped: dict[tuple, dict[str, Any]] = {}
        for row in rows:
            url = row.get("cited_url")
            if not url:
                raise VisbyModuleCsvError("Cited URL is required on every citations row")
            if not row.get("engine"):
                raise VisbyModuleCsvError("Engine is required on every citations row; it is never inferred")
            engine = validate_engine(str(row["engine"]), role="visibility")
            prompt = row.get("prompt")
            key = (prompt or "", engine, row.get("observed_at") or "")
            item = grouped.get(key)
            if item is None:
                item = {
                    "prompt_id": prompt or f"citation:{hashlib.sha256(url.encode()).hexdigest()[:16]}",
                    "text": prompt or "",
                    "engine": engine,
                    "citations": [],
                }
                if row.get("observed_at"):
                    item["observed_at"] = row["observed_at"]
                grouped[key] = item
            item["citations"].append({
                "url": url,
                "domain": row.get("cited_domain"),
                "is_own_domain": _bool_or_none(row.get("own_domain")),
                "position": _num(row.get("citation_position"), integer=True),
                "title": row.get("source_title"),
            })
        _store_observations(
            db,
            domain="",
            project_id=project_id,
            rows=list(grouped.values()),
            source_export_id=export.id,
            run_id=run.id,
            source_kind=source_kind,
            methodology_version=methodology_version,
            prompt_set_version=hashlib.sha256(
                canonical_json([item["prompt_id"] for item in grouped.values()]).encode()
            ).hexdigest()[:16],
            competitor_set_version="unversioned",
        )

    elif module == "tasks":
        for row in rows:
            if not row.get("task_id"):
                raise VisbyModuleCsvError("Task ID is required on every tasks row")
            db.add(VisbyTask(
                project_id=project_id,
                task_id=row["task_id"],
                title=row.get("title"),
                description=row.get("description"),
                status=row.get("status"),
                priority=row.get("priority"),
                priority_rank=_rank(row.get("priority")),
                impact=row.get("impact"),
                category=row.get("category"),
                page_url=row.get("page_url"),
                due_at=_dt(row.get("due_at")),
                source_export_id=export.id, sync_run_id=run.id, **dict(prov),
            ))

    elif module == "content":
        for row in rows:
            if not row.get("content_id"):
                raise VisbyModuleCsvError("Content ID is required on every content row")
            db.add(VisbyContent(
                project_id=project_id,
                content_id=row["content_id"],
                title=row.get("title"),
                status=row.get("status"),
                brief_id=row.get("brief_id"),
                url=row.get("url"),
                funnel_stage=row.get("funnel_stage"),
                created_at=_dt(row.get("created_at")),
                updated_at=_dt(row.get("updated_at")),
                source_export_id=export.id, sync_run_id=run.id, **dict(prov),
            ))

    elif module == "gap_analysis":
        for row in rows:
            if not row.get("gap_id"):
                raise VisbyModuleCsvError("Gap ID is required on every gap_analysis row")
            db.add(VisbyGapAnalysis(
                project_id=project_id,
                gap_id=row["gap_id"],
                prompt=row.get("prompt"),
                competitor=row.get("competitor"),
                gap_type=row.get("gap_type"),
                opportunity_score=_num(row.get("opportunity_score")),
                funnel_stage=row.get("funnel_stage"),
                recommended_task_id=row.get("recommended_task_id"),
                recommended_content_id=row.get("recommended_content_id"),
                source_export_id=export.id, sync_run_id=run.id, **dict(prov),
            ))

    elif module == "reviews":
        for row in rows:
            if not row.get("review_id"):
                raise VisbyModuleCsvError("Review ID is required on every reviews row")
            # No free-text/review-body column exists or is accepted: metadata only.
            db.add(VisbyReview(
                project_id=project_id,
                review_id=row["review_id"],
                platform=row.get("platform"),
                rating=_num(row.get("rating")),
                sentiment=row.get("sentiment"),
                reviewed_at=_dt(row.get("reviewed_at")),
                source_url=row.get("source_url"),
                source_export_id=export.id, sync_run_id=run.id, **dict(prov),
            ))

    else:
        raise VisbyModuleCsvError(f"Unsupported Visby module: {module}")
    return len(rows)


def import_module_csv(
    db: DBSession,
    *,
    module: str,
    domain: str,
    project_id: str,
    content: bytes,
    methodology_version: str = "unversioned",
    file_name: str | None = None,
) -> dict:
    """Strict, hash-deduped import of one official Visby module CSV."""
    if module not in MODULES:
        raise VisbyModuleCsvError(
            f"Unsupported Visby module '{module}'. Supported modules: {list(MODULES)}"
        )
    if module == "prompt_visibility":
        result = import_prompt_csv(
            db, domain=domain, project_id=project_id, content=content,
            methodology_version=methodology_version,
            file_name=file_name or "prompt-visibility.csv",
        )
        return {"module": module, **result}

    rows = _parse_csv(module, content)
    file_hash = hashlib.sha256(content).hexdigest()
    if db.query(ExternalExport).filter(ExternalExport.file_hash == file_hash).first() is not None:
        return {"module": module, "skipped": "duplicate_hash", "file_hash": file_hash}

    source_kind = SOURCE_KINDS[module]
    fingerprint = request_fingerprint("visby", source_kind, {
        "file_hash": file_hash, "domain": domain, "project_id": project_id,
    })
    run = start_run(
        db, source="visby", operation=source_kind,
        params={"file_hash": file_hash, "domain": domain, "project_id": project_id},
        endpoint="upload", property_ref=domain,
    )
    try:
        export = _export(
            db, run_id=run.id, fingerprint=fingerprint, domain=domain,
            file_hash=file_hash, source_kind=source_kind, rows=len(rows),
            file_name=file_name or f"{module}.csv",
            metadata={"module": module, "methodology_version": methodology_version},
        )
        export.raw_payload = {"module": module, "vendor_methodology": "visby", "estimate_only": True}
        _ensure_project(
            db, domain=domain, project_id=project_id, snapshot={"brand": domain},
            source_export_id=export.id, run_id=run.id, source_kind=source_kind,
            methodology_version=methodology_version,
        )
        stored = _store_module_rows(
            db, module=module, project_id=project_id, rows=rows, export=export,
            run=run, methodology_version=methodology_version, source_kind=source_kind,
        )
        finish_run(db, run, rows=stored, metadata={"module": module})
        db.commit()
        return {
            "module": module, "imported": stored, "file_hash": file_hash,
            "source_kind": source_kind, "methodology_version": methodology_version,
            "note": NOTE,
        }
    except Exception as exc:
        fail_run(db, run, error=str(exc), error_code=getattr(exc, "error_code", type(exc).__name__))
        db.commit()
        raise


def _iso(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None


def _row_provenance(row) -> dict[str, Any]:
    return {
        "provenance_source": row.provenance_source,
        "import_method": row.import_method,
        "capture_method": row.capture_method,
        "source_kind": row.source_kind,
        "methodology_version": row.methodology_version,
        "is_estimate": bool(row.is_estimate),
        "signal_family": row.signal_family,
        "request_fingerprint": row.request_fingerprint,
        "data_as_of": _iso(row.data_as_of),
        "observed_at": _iso(row.observed_at),
    }


def _scoped(db, model, domain):
    return (
        db.query(model)
        .join(VisbyProject, VisbyProject.project_id == model.project_id)
        .filter(VisbyProject.domain == domain)
    )


SNAPSHOT_SOURCE_KIND = "mcp_summary_insights"
SNAPSHOT_MODULES = frozenset({
    "prompt_visibility", "competitors", "citations", "tasks", "content",
    "gap_analysis", "reviews",
})
NATURAL_IDS = {
    "tasks": "task_id",
    "content": "content_id",
    "gap_analysis": "gap_id",
    "reviews": "review_id",
}


def _dt_safe(value: Any) -> datetime | None:
    try:
        return _dt(value)
    except (TypeError, ValueError):
        return None


def _sort_time(value: Any) -> float:
    parsed = _dt_safe(value)
    return -parsed.timestamp() if parsed else float("inf")


def _snapshot_provenance(export, observed_at: datetime | None) -> dict[str, Any]:
    metadata = export.sync_metadata if isinstance(export.sync_metadata, dict) else {}
    return {
        "provenance_source": export.provenance_source or "visby",
        "import_method": export.import_method or "api",
        "capture_method": SNAPSHOT_SOURCE_KIND,
        "source_kind": SNAPSHOT_SOURCE_KIND,
        "methodology_version": metadata.get("methodology_version") or "unversioned",
        "is_estimate": bool(export.is_estimate) if export.is_estimate is not None else True,
        "signal_family": export.signal_family or "visby_simulated_visibility",
        "request_fingerprint": export.request_fingerprint,
        "data_as_of": _iso(export.data_as_of),
        "observed_at": _iso(observed_at) or _iso(export.exported_at),
        "snapshot_exported_at": _iso(export.exported_at),
    }


def _snapshot_insights(payload: Any) -> list[dict[str, Any]]:
    """Read either top-level or legacy `data.insights` snapshot payloads."""
    if not isinstance(payload, dict):
        return []
    insights = payload.get("insights")
    if insights is None and isinstance(payload.get("data"), dict):
        insights = payload["data"].get("insights")
    return [item for item in insights or [] if isinstance(item, dict)]


def _first_prompt(gap: dict[str, Any]) -> dict[str, Any]:
    prompts = gap.get("affectedPrompts") or []
    return prompts[0] if prompts and isinstance(prompts[0], dict) else {}


def _snapshot_insight_rows(db: DBSession, *, module: str, domain: str) -> list[dict[str, Any]]:
    """Derive sanctioned module rows from official MCP snapshot insight payloads.

    The raw payload is append-only and already carries provenance. Only explicit
    vendor fields are read; absent values remain None and free-text review bodies
    are never copied out of the snapshot. The three visibility modules are partial
    when derived here because the snapshot does not carry their full CSV metrics.
    """
    if module not in SNAPSHOT_MODULES:
        return []
    project = db.query(VisbyProject).filter(VisbyProject.domain == domain).first()
    if project is None:
        return []
    exports = (
        db.query(ExternalExport)
        .filter(ExternalExport.domain == domain, ExternalExport.provider == "visby")
        .order_by(ExternalExport.exported_at.desc())
        .all()
    )
    result: list[dict[str, Any]] = []
    for export in exports:
        for insight in _snapshot_insights(export.raw_payload):
            if str(insight.get("projectId") or "") != project.project_id:
                continue
            values = insight.get("insightValues")
            if not isinstance(values, dict):
                continue
            insight_time = _dt_safe(insight.get("updatedAt") or insight.get("createdAt"))
            provenance = _snapshot_provenance(export, insight_time)
            kind = insight.get("insightType")
            if module == "tasks":
                for index, task in enumerate(insight.get("tasks") or []):
                    if not isinstance(task, dict) or not task.get("_id"):
                        continue
                    observed = _dt_safe(task.get("updatedAt") or task.get("createdAt")) or insight_time
                    result.append({
                        "task_id": task["_id"], "title": task.get("title"),
                        "description": task.get("description"), "status": task.get("status"),
                        "priority": task.get("priority"), "priority_rank": _rank(task.get("priority")),
                        "impact": None, "category": task.get("category"),
                        "page_url": task.get("page_url") or task.get("pageUrl"),
                        "due_at": None,
                        **provenance, "observed_at": _iso(observed) or provenance["observed_at"],
                        "_source_order": index,
                    })
            elif module == "reviews" and kind == "REVIEW_ANALYSIS":
                for index, review in enumerate(values.get("reviews") or []):
                    if not isinstance(review, dict):
                        continue
                    raw_key = "|".join(str(review.get(key) or "") for key in ("sourcePlatform", "url", "date"))
                    observed = _dt_safe(review.get("date")) or insight_time
                    result.append({
                        "review_id": hashlib.sha256(raw_key.encode()).hexdigest()[:24],
                        "platform": review.get("sourcePlatform"),
                        "rating": _num(review.get("rating")),
                        "sentiment": review.get("sentiment"),
                        "reviewed_at": _iso(observed), "source_url": review.get("url"),
                        **provenance, "observed_at": _iso(observed) or provenance["observed_at"],
                        "_source_order": index,
                    })
            elif module == "gap_analysis" and kind == "CITATION_CONTENT_GAP":
                for index, gap in enumerate(values.get("gaps") or []):
                    if not isinstance(gap, dict) or not gap.get("gapId"):
                        continue
                    first_prompt = _first_prompt(gap)
                    result.append({
                        "gap_id": gap["gapId"], "prompt": first_prompt.get("prompt"),
                        "competitor": gap.get("citedDomain"), "gap_type": gap.get("gapType"),
                        "opportunity_score": _num(gap.get("opportunityScore")),
                        "funnel_stage": first_prompt.get("funnelType"),
                        "recommended_task_id": None, "recommended_content_id": None,
                        **provenance, "_source_order": index,
                    })
            elif module == "content" and kind == "CONTENT_BRIEF_GENERATION":
                brief = values.get("brief")
                if not isinstance(brief, dict) or not brief.get("contentId"):
                    continue
                result.append({
                    "content_id": brief["contentId"], "title": brief.get("title"),
                    "status": None, "brief_id": insight.get("_id"), "url": None,
                    "funnel_stage": None, "created_at": _iso(_dt_safe(insight.get("createdAt"))),
                    "updated_at": _iso(_dt_safe(insight.get("updatedAt"))),
                    **provenance, "_source_order": 0,
                })
            elif module == "competitors" and kind == "CITATION_CONTENT_GAP":
                seen: set[str] = set()
                for index, gap in enumerate(values.get("gaps") or []):
                    if not isinstance(gap, dict):
                        continue
                    competitor = gap.get("citedDomain")
                    if not competitor or competitor in seen:
                        continue
                    seen.add(competitor)
                    first_prompt = _first_prompt(gap)
                    result.append({
                        "project_id": project.project_id,
                        "competitor_id": competitor, "competitor": competitor,
                        "engine": None, "share_of_voice": None, "mention_rate": None,
                        "avg_position": None, "visibility_score": None,
                        "funnel_stage": first_prompt.get("funnelType"),
                        "competitor_set_version": None,
                        **provenance,
                        "_row_uid": f"competitor:{project.project_id}:{competitor}",
                        "_source_order": index,
                    })
            elif module == "citations":
                seen_urls: set[str] = set()
                if kind == "CITATION_CONTENT_GAP":
                    for index, gap in enumerate(values.get("gaps") or []):
                        if not isinstance(gap, dict) or not gap.get("citedUrl"):
                            continue
                        url = gap["citedUrl"]
                        if url in seen_urls:
                            continue
                        seen_urls.add(url)
                        first_prompt = _first_prompt(gap)
                        result.append({
                            "prompt": first_prompt.get("prompt"),
                            "prompt_text": first_prompt.get("prompt"),
                            "engine": None, "prompt_id": first_prompt.get("promptId"),
                            "cited_url": url, "cited_domain": gap.get("citedDomain"),
                            "is_own_domain": None, "position": None, "citation_position": None,
                            "source_title": gap.get("citedTitle"),
                            **provenance,
                            "_row_uid": f"citation:{project.project_id}:{url}",
                            "_source_order": index,
                        })
                elif kind == "UNLIST_REASONS_ANALYSIS":
                    for index, citation in enumerate(values.get("citations") or []):
                        if not isinstance(citation, dict) or not citation.get("url"):
                            continue
                        url = citation["url"]
                        if url in seen_urls:
                            continue
                        seen_urls.add(url)
                        result.append({
                            "prompt": None, "prompt_text": None,
                            "engine": None, "prompt_id": None,
                            "cited_url": url, "cited_domain": citation.get("domain"),
                            "is_own_domain": None, "position": None, "citation_position": None,
                            "source_title": citation.get("title"),
                            **provenance,
                            "_row_uid": f"citation:{project.project_id}:{url}",
                            "_source_order": index,
                        })
            elif module == "prompt_visibility" and kind == "CITATION_CONTENT_GAP":
                for index, gap in enumerate(values.get("gaps") or []):
                    if not isinstance(gap, dict):
                        continue
                    for prompt in gap.get("affectedPrompts") or []:
                        if not isinstance(prompt, dict):
                            continue
                        prompt_id = prompt.get("promptId")
                        prompt_text = prompt.get("prompt")
                        if not prompt_id and not prompt_text:
                            continue
                        result.append({
                            "project_id": project.project_id,
                            "prompt_id": prompt_id, "prompt": prompt_text,
                            "prompt_text": prompt_text, "engine": None,
                            "visibility_score": None,
                            "mentioned": prompt.get("yourBrandMentioned"),
                            "mention_count": None, "position": None,
                            "answers_analyzed": None,
                            **provenance,
                            "_row_uid": f"prompt:{project.project_id}:{prompt_id or prompt_text}",
                            "_source_order": index,
                        })
    return result


def _finalize_rows(module: str, rows: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    """Dedupe by natural id per source, then apply the explicit read ordering."""
    natural_id = NATURAL_IDS.get(module)
    seen: set[Any] = set()
    unique: list[dict[str, Any]] = []
    for row in rows:
        key = row.get("_row_uid") or (
            row.get(natural_id) if natural_id else row.get("_source_order"),
            row.get("source_kind"), row.get("observed_at"),
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
    if module == "tasks":
        unique.sort(key=lambda row: (
            0 if isinstance(row.get("priority_rank"), int) else 1,
            -(row["priority_rank"]) if isinstance(row.get("priority_rank"), int) else 0,
            _sort_time(row.get("observed_at")),
            row.get("_source_order") or 0,
        ))
    else:
        unique.sort(key=lambda row: (_sort_time(row.get("observed_at")), row.get("_source_order") or 0))
    for row in unique:
        row.pop("_source_order", None)
        row.pop("_row_uid", None)
    return unique[:limit]


def module_rows(db: DBSession, *, module: str, domain: str, limit: int = 50) -> list[dict[str, Any]]:
    """Read one module by domain, with provenance and no credential fields."""
    if module not in MODULES:
        raise VisbyModuleCsvError(f"Unsupported Visby module: {module}")
    limit = min(max(int(limit), 1), 200)

    if module == "prompt_visibility":
        rows = (
            db.query(VisbyObservation, VisbyPrompt.text)
            .join(VisbyProject, VisbyProject.project_id == VisbyObservation.project_id)
            .outerjoin(
                VisbyPrompt,
                and_(VisbyPrompt.project_id == VisbyObservation.project_id,
                     VisbyPrompt.prompt_id == VisbyObservation.prompt_id),
            )
            .filter(VisbyProject.domain == domain)
            .order_by(VisbyObservation.observed_at.desc(), VisbyObservation.id)
            .limit(limit).all()
        )
        stored = [
            {
                "project_id": row.project_id, "prompt_id": row.prompt_id,
                "prompt": prompt_text, "prompt_text": prompt_text,
                "engine": row.engine, "visibility_score": row.visibility_score,
                "mentioned": row.mentioned, "mention_count": row.mention_count,
                "position": row.position, "answers_analyzed": row.answers_analyzed,
                **_row_provenance(row), "_source_order": index,
            }
            for index, (row, prompt_text) in enumerate(rows)
        ]
        return _finalize_rows(
            module, stored + _snapshot_insight_rows(db, module=module, domain=domain), limit
        )

    if module == "competitors":
        rows = (
            _scoped(db, VisbyCompetitorBenchmark, domain)
            .order_by(VisbyCompetitorBenchmark.observed_at.desc(), VisbyCompetitorBenchmark.id)
            .limit(limit).all()
        )
        stored = [
            {
                "project_id": row.project_id, "competitor_id": row.competitor_id,
                "competitor": row.competitor_id,
                "engine": row.engine, "share_of_voice": row.share_of_voice,
                "mention_rate": row.mention_rate, "avg_position": row.avg_position,
                "visibility_score": row.visibility_score, "funnel_stage": row.funnel_stage,
                "competitor_set_version": row.competitor_set_version,
                **_row_provenance(row), "_source_order": index,
            }
            for index, row in enumerate(rows)
        ]
        return _finalize_rows(
            module, stored + _snapshot_insight_rows(db, module=module, domain=domain), limit
        )

    if module == "citations":
        rows = (
            db.query(VisbyCitation, VisbyObservation.engine, VisbyObservation.prompt_id, VisbyPrompt.text)
            .join(VisbyObservation, VisbyCitation.observation_id == VisbyObservation.id)
            .join(VisbyProject, VisbyProject.project_id == VisbyObservation.project_id)
            .outerjoin(
                VisbyPrompt,
                and_(VisbyPrompt.project_id == VisbyObservation.project_id,
                     VisbyPrompt.prompt_id == VisbyObservation.prompt_id),
            )
            .filter(VisbyProject.domain == domain)
            .order_by(VisbyCitation.observed_at.desc(), VisbyCitation.id)
            .limit(limit).all()
        )
        stored = [
            {
                "prompt": prompt_text, "prompt_text": prompt_text,
                "engine": engine, "prompt_id": prompt_id,
                "cited_url": row.cited_url, "cited_domain": row.cited_domain,
                "is_own_domain": row.is_own_domain,
                "position": row.citation_position, "citation_position": row.citation_position,
                "source_title": row.source_title, **_row_provenance(row), "_source_order": index,
            }
            for index, (row, engine, prompt_id, prompt_text) in enumerate(rows)
        ]
        return _finalize_rows(
            module, stored + _snapshot_insight_rows(db, module=module, domain=domain), limit
        )

    if module == "tasks":
        priority_order = case(
            (func.lower(VisbyTask.priority) == "high", 3),
            (func.lower(VisbyTask.priority) == "medium", 2),
            (func.lower(VisbyTask.priority) == "low", 1),
            else_=VisbyTask.priority_rank,
        )
        rows = (
            _scoped(db, VisbyTask, domain)
            .order_by(
                priority_order.desc().nullslast(),
                VisbyTask.observed_at.desc(), VisbyTask.id,
            )
            .limit(limit).all()
        )
        stored = [
            {
                "task_id": row.task_id, "title": row.title, "description": row.description,
                "status": row.status, "priority": row.priority, "priority_rank": row.priority_rank,
                "impact": row.impact, "category": row.category, "page_url": row.page_url,
                "due_at": _iso(row.due_at), **_row_provenance(row),
            }
            for row in rows
        ]
        return _finalize_rows(
            module, stored + _snapshot_insight_rows(db, module=module, domain=domain), limit
        )

    model, fields = {
        "content": (VisbyContent, (
            "content_id", "title", "status", "brief_id", "url", "funnel_stage",
            "created_at", "updated_at",
        )),
        "gap_analysis": (VisbyGapAnalysis, (
            "gap_id", "prompt", "competitor", "gap_type", "opportunity_score",
            "funnel_stage", "recommended_task_id", "recommended_content_id",
        )),
        "reviews": (VisbyReview, (
            "review_id", "platform", "rating", "sentiment", "reviewed_at", "source_url",
        )),
    }[module]
    rows = (
        _scoped(db, model, domain)
        .order_by(model.observed_at.desc(), model.id)
        .limit(limit).all()
    )
    result = []
    for row in rows:
        item = {"project_id": row.project_id}
        for field in fields:
            item[field] = (
                _iso(getattr(row, field))
                if field in ("reviewed_at", "created_at", "updated_at")
                else getattr(row, field)
            )
        item.update(_row_provenance(row))
        result.append(item)
    return _finalize_rows(
        module, result + _snapshot_insight_rows(db, module=module, domain=domain), limit
    )
