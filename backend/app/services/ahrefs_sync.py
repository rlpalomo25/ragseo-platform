"""Ahrefs orchestration: bounded, estimated snapshots behind approval gates."""

import hashlib
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.ahrefs import AhrefsRankSnapshot, AhrefsRefDomain, AhrefsUsage
from app.models.external import ExternalExport
from app.services.ahrefs_client import AhrefsClient
from app.services.source_limits import source_lock
from app.services.source_runs import (
    fail_run,
    finish_run,
    record_observation,
    request_fingerprint,
    start_run,
)


def _guard(settings):
    return settings.source_enabled("ahrefs") and settings.source_approved("ahrefs")


def _export(db: DBSession, *, run_id, fingerprint: str, domain: str, day: date, rows: int,
            units: int, endpoint: str) -> ExternalExport:
    export = ExternalExport(
        source_type="ahrefs_api",
        domain=domain,
        file_name=f"ahrefs-api:{domain}:{day.isoformat()}:{endpoint.rsplit('/', 1)[-1]}",
        file_hash=hashlib.sha256(f"{fingerprint}:{run_id}".encode()).hexdigest(),
        period_from=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
        period_to=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
        exported_at=datetime.now(UTC),
        row_count=rows,
        status="api",
        provider="ahrefs",
        provenance_source="ahrefs",
        import_method="api",
        capture_method="ahrefs_api_v3",
        request_fingerprint=fingerprint,
        data_as_of=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
        is_estimate=True,
        signal_family="estimated",
        source_tool="ahrefs-api-v3",
        quota_units=units,
        completeness="snapshot",
        sync_run_id=run_id,
    )
    db.add(export)
    db.flush()
    return export


def sync_rank_snapshot(
    db: DBSession,
    *,
    domain: str,
    day: date | None = None,
    client: AhrefsClient | None = None,
    force: bool = False,
) -> dict:
    """One free Rank Tracker overview per target; no cost unless approved."""
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved", "domain": domain}
    day = day or datetime.now(UTC).date()
    params = {"domain": domain, "day": day.isoformat(), "operation": "rank"}
    fingerprint = request_fingerprint("ahrefs", "rank", params)
    with source_lock("ahrefs", f"rank:{domain}:{day}", ttl_seconds=300) as acquired:
        if not acquired:
            return {"skipped": "locked", "domain": domain}
        run = start_run(
            db,
            source="ahrefs",
            operation="rank_snapshot",
            params=params,
            endpoint="/v3/rank-tracker/overview",
            property_ref=domain,
        )
        client = client or AhrefsClient()
        try:
            result = client.get(
                "/v3/rank-tracker/overview",
                {"target": domain, "device": "desktop", "date": day.isoformat()},
            )
            items = list(result["data"].get("data", []))
            export = _export(
                db, run_id=run.id, fingerprint=fingerprint, domain=domain, day=day,
                rows=len(items), units=result["units_cost"], endpoint="/v3/rank-tracker/overview",
            )
            for item in items:
                keyword = str(item.get("keyword", ""))
                if not keyword:
                    continue
                position = item.get("position")
                db.add(
                    AhrefsRankSnapshot(
                        export_id=export.id,
                        sync_run_id=run.id,
                        domain=domain,
                        target=domain,
                        country=item.get("country"),
                        snapshot_date=day,
                        units_cost=result["units_cost"],
                        mode="rank_tracker",
                        keyword=keyword,
                        device=item.get("device", "desktop"),
                        position=float(position) if position is not None else None,
                        url=item.get("url"),
                        provenance_source="ahrefs",
                        import_method="api",
                        capture_method="ahrefs_api_v3",
                        request_fingerprint=fingerprint,
                        data_as_of=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
                        is_estimate=True,
                        signal_family="estimated",
                        raw_payload=item,
                    )
                )
                if position is not None:
                    record_observation(
                        db,
                        source="ahrefs",
                        subject_type="keyword",
                        subject=keyword,
                        metric="ahrefs.position",
                        value=float(position),
                        is_estimate=True,
                        signal_family="estimated",
                        source_ref=domain,
                        lang=item.get("language"),
                        loc_id=item.get("country"),
                        data_as_of=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
                        raw_payload={"source_tool": "ahrefs-api-v3", "attribution": "Data by Ahrefs"},
                    )
            finish_run(db, run, rows=len(items), units_cost=result["units_cost"])
            db.commit()
            return {
                "domain": domain,
                "day": day.isoformat(),
                "rows": len(items),
                "units_cost": result["units_cost"],
                "attribution": "Data by Ahrefs",
            }
        except Exception as exc:
            fail_run(db, run, error=str(exc), error_code=getattr(exc, "error_code", type(exc).__name__))
            db.commit()
            raise


def sync_refdomains(
    db: DBSession,
    *,
    domain: str,
    day: date | None = None,
    client: AhrefsClient | None = None,
) -> dict:
    """Incremental refdomain snapshot. Cost is charged and capped by AhrefsClient."""
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved", "domain": domain}
    day = day or datetime.now(UTC).date()
    # PAYG stays off by default; even enabled, the client fails closed at the cap.
    params = {"domain": domain, "day": day.isoformat(), "operation": "refdomains"}
    fingerprint = request_fingerprint("ahrefs", "refdomains", params)
    with source_lock("ahrefs", f"refdomains:{domain}:{day}", ttl_seconds=600) as acquired:
        if not acquired:
            return {"skipped": "locked", "domain": domain}
        run = start_run(
            db, source="ahrefs", operation="refdomains", params=params,
            endpoint="/v3/site-explorer/refdomains", property_ref=domain,
        )
        client = client or AhrefsClient()
        try:
            result = client.paged(
                "/v3/site-explorer/refdomains",
                params={
                    "target": domain,
                    "select": ["ref_domain", "domain_rating_source", "url_rating_source", "first_seen", "last_seen", "is_spam"],
                    "order_by": ["ref_domain", "asc"],
                    "limit": 100,
                },
                order_field="ref_domain",
            )
            items = result["rows"]
            export = _export(
                db, run_id=run.id, fingerprint=fingerprint, domain=domain, day=day,
                rows=len(items), units=result["units_cost"], endpoint="/v3/site-explorer/refdomains",
            )
            for item in items:
                db.add(
                    AhrefsRefDomain(
                        export_id=export.id,
                        sync_run_id=run.id,
                        domain=domain,
                        target=domain,
                        country=item.get("country"),
                        snapshot_date=day,
                        units_cost=result["units_cost"],
                        mode="incremental",
                        ref_domain=str(item.get("ref_domain", "")),
                        domain_rating=_float_or_none(item.get("domain_rating_source")),
                        url_rating=_float_or_none(item.get("url_rating_source")),
                        first_seen=_date_or_none(item.get("first_seen")),
                        last_seen=_date_or_none(item.get("last_seen")),
                        # Ahrefs has no numeric spam score: keep is_spam as text.
                        is_spam=str(item["is_spam"]) if item.get("is_spam") is not None else None,
                        provenance_source="ahrefs",
                        import_method="api",
                        capture_method="ahrefs_api_v3",
                        request_fingerprint=fingerprint,
                        data_as_of=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
                        is_estimate=True,
                        signal_family="estimated",
                        raw_payload=item,
                    )
                )
            finish_run(db, run, rows=len(items), units_cost=result["units_cost"])
            db.commit()
            return {"domain": domain, "rows": len(items), "units_cost": result["units_cost"]}
        except Exception as exc:
            fail_run(db, run, error=str(exc), error_code=getattr(exc, "error_code", type(exc).__name__))
            db.commit()
            raise


def check_usage(db: DBSession, *, client: AhrefsClient | None = None) -> dict:
    """Free quota guard; writes an append-only usage row."""
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved"}
    client = client or AhrefsClient()
    endpoint = "/v3/subscription-info/limits-and-usage"
    result = client.get(endpoint, {})
    day = datetime.now(UTC).date()
    fingerprint = request_fingerprint("ahrefs", "usage", {"day": day.isoformat()})
    run = start_run(db, source="ahrefs", operation="usage", params={"day": day.isoformat()}, endpoint=endpoint)
    export = _export(
        db, run_id=run.id, fingerprint=fingerprint, domain="ahrefs-account", day=day,
        rows=0, units=result["units_cost"], endpoint=endpoint,
    )
    db.add(
        AhrefsUsage(
            export_id=export.id,
            sync_run_id=run.id,
            domain="ahrefs-account",
            target="subscription",
            snapshot_date=day,
            units_cost=result["units_cost"],
            endpoint=endpoint,
            rows=result["rows"],
            cache=result["cache"],
            provenance_source="ahrefs",
            import_method="api",
            capture_method="ahrefs_api_v3",
            request_fingerprint=fingerprint,
            data_as_of=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
            is_estimate=True,
            signal_family="estimated",
            raw_payload=result["data"],
        )
    )
    finish_run(db, run, units_cost=result["units_cost"])
    db.commit()
    return {"endpoint": endpoint, "cache": result["cache"], "units_cost": result["units_cost"]}


def _float_or_none(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _date_or_none(value):
    from datetime import date as _date

    try:
        return _date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None
