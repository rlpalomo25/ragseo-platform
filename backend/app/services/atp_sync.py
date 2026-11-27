"""ATP orchestration: dedupe, bounded polling and estimate-only observations."""

import hashlib
import json
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.atp import (
    AtpParentSearch,
    AtpProviderSearch,
    AtpReportSnapshot,
    AtpWorkspace,
    KeywordIdea,
    KeywordIdeaObservation,
)
from app.models.external import ExternalExport
from app.services.atp_client import AtpClient
from app.services.source_limits import source_lock
from app.services.source_runs import (
    fail_run,
    finish_run,
    record_observation,
    request_fingerprint,
    start_run,
)
from app.services.source_runs import canonical_json

DEDUPE_WINDOW = timedelta(hours=24)


def _guard(settings):
    return settings.source_enabled("atp") and settings.source_approved("atp")


def _export(db: DBSession, *, run_id, fingerprint, keyword, rows, day, metadata) -> ExternalExport:
    export = ExternalExport(
        source_type="atp_api",
        domain="answerthepublic",
        file_name=f"atp-api:{keyword}:{day.isoformat()}",
        file_hash=hashlib.sha256(f"{fingerprint}:{run_id}".encode()).hexdigest(),
        period_from=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
        period_to=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
        exported_at=datetime.now(UTC),
        row_count=rows,
        status="api",
        provider="answerthepublic",
        provenance_source="atp",
        import_method="api",
        capture_method="atp_api_beta",
        request_fingerprint=fingerprint,
        data_as_of=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
        is_estimate=True,
        signal_family="estimated",
        source_tool="atp-api-v1beta",
        completeness="snapshot",
        sync_metadata=metadata,
        sync_run_id=run_id,
    )
    db.add(export)
    db.flush()
    return export


def check_workspace(db: DBSession, *, client: AtpClient | None = None) -> dict:
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved"}
    client = client or AtpClient()
    data = client.me()
    workspace_id = str(data.get("workspace", {}).get("id") or settings.atp_workspace_id or "unknown")
    existing = db.query(AtpWorkspace).filter(AtpWorkspace.workspace_id == workspace_id).one_or_none()
    if existing is None:
        db.add(
            AtpWorkspace(
                workspace_id=workspace_id,
                plan=data.get("plan"),
                scopes=data.get("scopes") or [],
                quota=data.get("quota") or {},
                provenance_source="atp",
                import_method="api",
                capture_method="atp_api_beta",
                is_estimate=True,
                signal_family="estimated",
                raw_payload=data,
            )
        )
    else:
        existing.quota = data.get("quota") or {}
        existing.checked_at = datetime.now(UTC)
        existing.raw_payload = data
    db.commit()
    return {"workspace_id": workspace_id, "quota": data.get("quota") or {}}


def run_search(
    db: DBSession,
    *,
    keyword: str,
    language: str = "en",
    region: str = "us",
    provider: str = "gweb",
    client: AtpClient | None = None,
) -> dict:
    """One keyword per 24h per workspace; duplicates cost zero searches."""
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved", "keyword": keyword}

    dedupe = {"keyword": keyword, "language": language, "region": region}
    dedupe_key = hashlib.sha256(canonical_json(dedupe).encode()).hexdigest()
    recent = (
        db.query(AtpParentSearch)
        .filter(
            AtpParentSearch.dedupe_key == dedupe_key,
            AtpParentSearch.requested_at >= datetime.now(UTC) - DEDUPE_WINDOW,
        )
        .order_by(AtpParentSearch.requested_at.desc())
        .first()
    )
    if recent is not None:
        return {"skipped": "deduplicated", "parent_search_id": recent.parent_search_id}

    with source_lock("atp", f"search:{dedupe_key}", ttl_seconds=900) as acquired:
        if not acquired:
            return {"skipped": "locked", "keyword": keyword}
        run = start_run(
            db,
            source="atp",
            operation="search",
            params=dedupe,
            endpoint="/searches",
            property_ref=keyword,
        )
        client = client or AtpClient()
        try:
            created = client.create_search(keyword, language=language, region=region, provider=provider)
            parent_id = str(created.get("parent_search_id") or created.get("id") or "")
            if not parent_id:
                raise RuntimeError("ATP create_search returned no parent_search_id")
            completed = client.poll_search(parent_id)
            db.add(
                AtpParentSearch(
                    parent_search_id=parent_id,
                    keyword=keyword,
                    language=language,
                    region=region,
                    provider=provider,
                    status=completed.get("status", "completed"),
                    requested_at=datetime.now(UTC),
                    completed_at=datetime.now(UTC),
                    dedupe_key=dedupe_key,
                    sync_run_id=run.id,
                    provenance_source="atp",
                    import_method="api",
                    capture_method="atp_api_beta",
                    is_estimate=True,
                    signal_family="estimated",
                    raw_payload=completed,
                )
            )
            for child in completed.get("searches", []) or []:
                db.add(
                    AtpProviderSearch(
                        parent_search_id=parent_id,
                        provider_search_id=str(child.get("id") or child.get("search_id") or ""),
                        provider=child.get("provider"),
                        status=child.get("status"),
                        data_quality=child.get("data_quality"),
                        withheld_results_count=child.get("withheld_results_count"),
                        collection_outcome=child.get("collection_outcome"),
                        sync_run_id=run.id,
                        provenance_source="atp",
                        import_method="api",
                        capture_method="atp_api_beta",
                        is_estimate=True,
                        signal_family="estimated",
                        raw_payload=child,
                    )
                )
            finish_run(db, run, rows=1)
            db.commit()
            return {"parent_search_id": parent_id, "keyword": keyword, "status": completed.get("status")}
        except Exception as exc:
            fail_run(db, run, error=str(exc), error_code=getattr(exc, "error_code", type(exc).__name__))
            db.commit()
            raise


def snapshot_report(
    db: DBSession,
    *,
    parent_search_id: str,
    client: AtpClient | None = None,
) -> dict:
    """One report fetch per refresh cycle, with null-preserving estimates."""
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved"}
    parent = (
        db.query(AtpParentSearch)
        .filter(AtpParentSearch.parent_search_id == parent_search_id)
        .one_or_none()
    )
    if parent is None:
        return {"skipped": "unknown_search"}
    run = start_run(
        db,
        source="atp",
        operation="report",
        params={"parent_search_id": parent_search_id},
        endpoint="/reports/{id}",
        property_ref=parent.keyword,
    )
    client = client or AtpClient()
    try:
        report = client.report(parent_search_id, page=1, per_page=100)
        items = list(report.get("results") or report.get("suggestions") or report.get("data") or [])
        raw = json.dumps(report, sort_keys=True, default=str)
        checksum = hashlib.sha256(raw.encode()).hexdigest()
        day = datetime.now(UTC).date()
        fingerprint = request_fingerprint("atp", "report", {"parent_search_id": parent_search_id, "checksum": checksum})
        export = _export(
            db, run_id=run.id, fingerprint=fingerprint, keyword=parent.keyword,
            rows=len(items), day=day, metadata={"checksum": checksum, "beta": True},
        )
        db.add(
            AtpReportSnapshot(
                export_id=export.id,
                sync_run_id=run.id,
                parent_search_id=parent_search_id,
                provider=report.get("provider"),
                source_name=report.get("source_name"),
                page=1,
                per_page=100,
                row_count=len(items),
                report_date=day,
                checksum=checksum,
                provenance_source="atp",
                import_method="api",
                capture_method="atp_api_beta",
                is_estimate=True,
                signal_family="estimated",
                raw_payload=report,
            )
        )
        for item in items:
            keyword_text = str(item.get("keyword") or item.get("suggestion") or "")
            if not keyword_text:
                continue
            idea = (
                db.query(KeywordIdea)
                .filter(
                    KeywordIdea.keyword == keyword_text,
                    KeywordIdea.lang == parent.language,
                    KeywordIdea.loc_id == parent.region,
                )
                .one_or_none()
            )
            if idea is None:
                idea = KeywordIdea(
                    keyword=keyword_text,
                    intent=item.get("intent"),
                    sentiment=item.get("sentiment"),
                    source_bucket=item.get("source_bucket"),
                    modifier=item.get("modifier"),
                    lang=parent.language,
                    loc_id=parent.region,
                    provenance_source="atp",
                    import_method="api",
                    capture_method="atp_api_beta",
                    is_estimate=True,
                    signal_family="estimated",
                    raw_payload=item,
                )
                db.add(idea)
                db.flush()
            volume = item.get("search_volume")
            cpc = item.get("cost_per_click")
            db.add(
                KeywordIdeaObservation(
                    export_id=export.id,
                    idea_id=idea.id,
                    parent_search_id=parent_search_id,
                    source_bucket=item.get("source_bucket"),
                    # None stays None: null != zero.
                    search_volume=int(volume) if volume is not None else None,
                    cost_per_click=float(cpc) if cpc is not None else None,
                    is_new=item.get("is_new"),
                    observed_at=datetime.now(UTC),
                    checksum=checksum,
                    provenance_source="atp",
                    import_method="api",
                    capture_method="atp_api_beta",
                    is_estimate=True,
                    signal_family="estimated",
                    raw_payload=item,
                )
            )
            if volume is not None:
                record_observation(
                    db,
                    source="atp",
                    subject_type="keyword",
                    subject=keyword_text,
                    metric="atp.search_volume",
                    value=float(volume),
                    is_estimate=True,
                    signal_family="estimated",
                    lang=parent.language,
                    loc_id=parent.region,
                    raw_payload={"volume_source": "answerthepublic", "checksum": checksum},
                )
        finish_run(db, run, rows=len(items))
        db.commit()
        return {"parent_search_id": parent_search_id, "rows": len(items), "checksum": checksum}
    except Exception as exc:
        fail_run(db, run, error=str(exc), error_code=getattr(exc, "error_code", type(exc).__name__))
        db.commit()
        raise
