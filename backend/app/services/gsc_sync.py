"""GSC sync orchestration: totals are measured KPIs, detail rows are directional.

Every pull is one bounded, fingerprinted ``ApiSyncRun``. Provisional (``all``)
and finalized (``final``) reads for the same Pacific day are distinct rows;
a finalized read never overwrites a provisional one, and neither is ever mixed
with a third-party estimate in ``v_measured_metrics``.
"""

import hashlib
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlparse

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.external import ExternalExport, SearchConsoleDaily, SearchConsoleDim
from app.models.gsc import GscProperty
from app.services.gsc_client import GscApiError, GscClient, GscError
from app.services.source_limits import source_lock
from app.services.source_runs import (
    fail_run,
    find_completed_run,
    finish_run,
    record_observation,
    request_fingerprint,
    start_run,
)

DETAIL_DIMENSIONS = ("page", "query", "country", "device")
METRICS = ("clicks", "impressions", "ctr", "position")


def domain_for_site(site_url: str) -> str:
    if site_url.startswith("sc-domain:"):
        return site_url.split(":", 1)[1].strip("/")
    host = urlparse(site_url).hostname or site_url
    return host.replace("www.", "")


def ensure_properties(db: DBSession, discover: bool = False, client: GscClient | None = None) -> list[GscProperty]:
    """Seed the registry from config; optionally add properties discovered via API.

    Only exact ``siteUrl`` strings are stored. The credential itself is never
    written to the database — only its backend path reference.
    """
    settings = get_settings()
    configured = list(settings.gsc_property_list)
    if discover:
        client = client or GscClient()
        configured.extend(client.list_properties())

    seen: set[str] = set()
    rows: list[GscProperty] = []
    for site_url in configured:
        if not site_url or site_url in seen:
            continue
        seen.add(site_url)
        row = db.query(GscProperty).filter(GscProperty.site_url == site_url).one_or_none()
        if row is None:
            row = GscProperty(
                site_url=site_url,
                domain=domain_for_site(site_url),
                credential_ref=settings.gsc_credentials_path or None,
                enabled=True,
                is_canonical=site_url.startswith("sc-domain:"),
            )
            db.add(row)
            db.flush()
        rows.append(row)
    db.commit()
    return rows


def _as_of(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time(), tzinfo=UTC)


def _base_provenance(site_url: str, day: date, data_state: str, fingerprint: str) -> dict:
    return {
        "provenance_source": "gsc",
        "import_method": "api",
        "capture_method": "search_analytics",
        "request_fingerprint": fingerprint,
        "data_as_of": _as_of(day),
        "is_estimate": False,
        "signal_family": "measured",
    }


def _export_row(db: DBSession, *, fingerprint: str, run_id, site_url: str, domain: str, day: date,
                search_type: str, data_state: str, dimensions: list[str], rows: int,
                first_incomplete, metadata: dict, attempt: int) -> ExternalExport:
    export = ExternalExport(
        source_type="search_console_api",
        domain=domain,
        brand=None,
        file_name=f"gsc-api:{site_url}:{day.isoformat()}:{data_state}",
        # A unique, synthetic hash: file-based dedupe must never collide with API pulls.
        file_hash=hashlib.sha256(f"{fingerprint}:{run_id}".encode("utf-8")).hexdigest(),
        period_from=_as_of(day),
        period_to=_as_of(day),
        exported_at=datetime.now(UTC),
        row_count=rows,
        status="api",
        provider="google",
        provenance_source="gsc",
        import_method="api",
        capture_method="search_analytics",
        request_fingerprint=fingerprint,
        data_as_of=_as_of(day),
        is_estimate=False,
        signal_family="measured",
        source_tool="search-console-api-v1",
        property_ref=site_url,
        search_type=search_type,
        data_state=data_state,
        dimensions=dimensions,
        start_row=0,
        rows_returned=rows,
        attempt=attempt,
        quota_units=None,
        completeness="final" if data_state == "final" else "provisional",
        sync_metadata={
            "first_incomplete_date": first_incomplete,
            **metadata,
        },
        sync_run_id=run_id,
    )
    db.add(export)
    db.flush()
    return export


def sync_gsc_day(
    db: DBSession,
    *,
    site_url: str,
    day: date,
    provisional: bool = False,
    search_type: str = "web",
    client: GscClient | None = None,
    force: bool = False,
) -> dict:
    settings = get_settings()
    if not settings.source_enabled("gsc"):
        return {"skipped": "disabled", "site_url": site_url, "day": day.isoformat()}

    property_row = (
        db.query(GscProperty).filter(GscProperty.site_url == site_url).one_or_none()
    )
    if property_row is None or not property_row.enabled:
        return {"skipped": "property_not_enabled", "site_url": site_url, "day": day.isoformat()}

    data_state = "all" if provisional else "final"
    params = {
        "site_url": site_url,
        "day": day.isoformat(),
        "search_type": search_type,
        "data_state": data_state,
    }
    fingerprint = request_fingerprint("gsc", "daily", params)
    with source_lock("gsc", f"{site_url}:{day}:{data_state}:{search_type}", ttl_seconds=300) as acquired:
        if not acquired:
            return {"skipped": "locked", "site_url": site_url, "day": day.isoformat()}

        if not force:
            recent = find_completed_run(
                db, source="gsc", operation="daily", params=params, max_age=timedelta(hours=6)
            )
            if recent is not None:
                return {"skipped": "already_synced", "site_url": site_url, "day": day.isoformat()}

        run = start_run(
            db,
            source="gsc",
            operation="daily",
            params=params,
            endpoint="searchanalytics.query",
            property_ref=site_url,
        )
        client = client or GscClient()
        try:
            totals = client.query(site_url, day, dimensions=[], search_type=search_type, data_state=data_state)
            total_row = (totals["rows"][0] if totals["rows"] else {})
            detail_results = {
                dim: client.query(site_url, day, dimensions=[dim], search_type=search_type, data_state=data_state)
                for dim in DETAIL_DIMENSIONS
            }
            metadata = {**totals["metadata"]}
            for result in detail_results.values():
                if result["metadata"].get("truncated"):
                    metadata["truncated"] = True
            first_incomplete = totals["first_incomplete_date"]

            detail_count = sum(len(result["rows"]) for result in detail_results.values())
            export = _export_row(
                db,
                fingerprint=fingerprint,
                run_id=run.id,
                site_url=site_url,
                domain=property_row.domain,
                day=day,
                search_type=search_type,
                data_state=data_state,
                dimensions=[],
                rows=detail_count + 1,
                first_incomplete=first_incomplete,
                metadata=metadata,
                attempt=int((run.sync_metadata or {}).get("attempt", 1)),
            )
            provenance = _base_provenance(site_url, day, data_state, fingerprint)

            # Measured KPI: totals only, never a sum of page/query rows.
            for metric in METRICS:
                suffix = "provisional" if provisional else "final"
                record_observation(
                    db,
                    source="gsc",
                    subject_type="property",
                    subject=site_url,
                    metric=f"gsc.{metric}.{suffix}",
                    value=float(total_row.get(metric, 0) or 0),
                    unit="count" if metric in ("clicks", "impressions") else None,
                    signal_family="measured",
                    source_ref=site_url,
                    data_as_of=_as_of(day),
                    raw_payload={"data_state": data_state, "search_type": search_type},
                )

            daily_exists = (
                db.query(SearchConsoleDaily)
                .filter(
                    SearchConsoleDaily.property_ref == site_url,
                    SearchConsoleDaily.data_as_of == _as_of(day),
                    SearchConsoleDaily.search_type == search_type,
                    SearchConsoleDaily.data_state == data_state,
                    SearchConsoleDaily.is_provisional.is_(provisional),
                )
                .first()
            )
            if daily_exists is None and total_row:
                db.add(
                    SearchConsoleDaily(
                        export_id=export.id,
                        domain=property_row.domain,
                        day=day,
                        clicks=int(total_row.get("clicks", 0) or 0),
                        impressions=int(total_row.get("impressions", 0) or 0),
                        ctr=float(total_row.get("ctr", 0) or 0),
                        position=float(total_row.get("position", 0) or 0),
                        property_id=property_row.id,
                        property_ref=site_url,
                        search_type=search_type,
                        aggregation_type="auto",
                        data_state=data_state,
                        is_provisional=provisional,
                        dimension_keys=["date"],
                        first_incomplete_date=(
                            date.fromisoformat(first_incomplete) if first_incomplete else None
                        ),
                        raw_payload=total_row,
                        **provenance,
                    )
                )

            for dim, result in detail_results.items():
                for row in result["rows"]:
                    keys = list(row.get("keys") or [])
                    key = str(keys[0]) if keys else ""
                    exists = (
                        db.query(SearchConsoleDim)
                        .filter(
                            SearchConsoleDim.property_ref == site_url,
                            SearchConsoleDim.data_as_of == _as_of(day),
                            SearchConsoleDim.search_type == search_type,
                            SearchConsoleDim.data_state == data_state,
                            SearchConsoleDim.is_provisional.is_(provisional),
                            SearchConsoleDim.dim_type == dim,
                            SearchConsoleDim.key == key,
                        )
                        .first()
                    )
                    if exists is not None:
                        continue
                    db.add(
                        SearchConsoleDim(
                            export_id=export.id,
                            domain=property_row.domain,
                            dim_type=dim,
                            key=key,
                            clicks=int(row.get("clicks", 0) or 0),
                            impressions=int(row.get("impressions", 0) or 0),
                            ctr=float(row.get("ctr", 0) or 0),
                            position=float(row.get("position", 0) or 0),
                            property_id=property_row.id,
                            property_ref=site_url,
                            search_type=search_type,
                            aggregation_type="auto",
                            data_state=data_state,
                            is_provisional=provisional,
                            dimension_keys=[dim],
                            first_incomplete_date=(
                                date.fromisoformat(first_incomplete) if first_incomplete else None
                            ),
                            raw_payload=row,
                            **provenance,
                        )
                    )

            finish_run(db, run, rows=detail_count + 1, metadata={"provisional": provisional})
            if provisional:
                property_row.last_provisional_day = day
            else:
                property_row.last_finalized_day = day
            property_row.last_success_at = datetime.now(UTC)
            property_row.last_error = None
            db.commit()
            return {
                "site_url": site_url,
                "day": day.isoformat(),
                "data_state": data_state,
                "rows": detail_count + 1,
                "truncated": bool(metadata.get("truncated")),
                "run_id": str(run.id),
            }
        except Exception as exc:
            code = exc.error_code if isinstance(exc, GscError) else type(exc).__name__
            fail_run(db, run, error=str(exc), error_code=code)
            property_row.last_error = str(exc)[:2000]
            db.commit()
            raise


def get_gsc_summary(db: DBSession, *, site_url: str, day: date) -> dict:
    """Admin read view. Totals come from one row per state, never from detail sums."""
    settings = get_settings()
    configured = site_url in settings.gsc_property_list
    rows = (
        db.query(SearchConsoleDaily)
        .filter(SearchConsoleDaily.property_ref == site_url, SearchConsoleDaily.day == day)
        .order_by(SearchConsoleDaily.data_state)
        .all()
    )
    return {
        "site_url": site_url,
        "day": day.isoformat(),
        "configured": configured,
        "finalized": _daily_dict(next((r for r in rows if r.data_state == "final"), None)),
        "provisional": _daily_dict(next((r for r in rows if r.data_state == "all"), None)),
        "note": "Page/query rows are directional; they are not summed into these totals.",
    }


def _daily_dict(row: SearchConsoleDaily | None) -> dict | None:
    if row is None:
        return None
    return {
        "clicks": row.clicks,
        "impressions": row.impressions,
        "ctr": row.ctr,
        "position": row.position,
        "data_state": row.data_state,
        "is_provisional": row.is_provisional,
        "search_type": row.search_type,
        "first_incomplete_date": row.first_incomplete_date.isoformat() if row.first_incomplete_date else None,
        "is_estimate": row.is_estimate,
        "signal_family": row.signal_family,
    }
