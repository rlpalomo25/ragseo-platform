"""GA4 sync orchestration: daily facts are measured, realtime stays operational.

Every pull is one bounded, fingerprinted ``ApiSyncRun``. D-3 is final; D-2/D-1
are provisional and stored with a separate ``data_state``. Realtime snapshots
go to their own table and are never written to ``metric_observations``.
"""

import hashlib
from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.external import ExternalExport
from app.models.ga4 import Ga4Connection, Ga4DailyMetric, Ga4RealtimeSnapshot
from app.services.ga4_client import (
    EVENT_METRICS,
    OPTIONAL_METRICS,
    TOTALS_METRICS,
    Ga4Client,
    Ga4Error,
)
from app.services.source_limits import source_lock
from app.services.source_runs import (
    fail_run,
    find_completed_run,
    finish_run,
    record_observation,
    request_fingerprint,
    start_run,
)

METRIC_LABELS = {
    "sessions": "sessions",
    "totalUsers": "total_users",
    "screenPageViews": "screen_page_views",
    "eventCount": "event_count",
    "keyEvents": "key_events",
    "activeUsers": "active_users",
}


def ensure_connections(db: DBSession) -> list[Ga4Connection]:
    """Seed numeric property IDs from config; credentials stay on the backend."""
    settings = get_settings()
    domains = settings.ga4_domain_map_dict
    rows: list[Ga4Connection] = []
    for property_id in settings.ga4_property_id_list:
        if not property_id.isdigit():
            raise ValueError(f"GA4 property ID must be numeric: {property_id!r}")
        row = (
            db.query(Ga4Connection).filter(Ga4Connection.property_id == property_id).one_or_none()
        )
        if row is None:
            row = Ga4Connection(
                property_id=property_id,
                domain=domains.get(property_id, property_id),
                credential_ref=settings.ga4_credentials_path or None,
                enabled=True,
                is_canonical=True,
            )
            db.add(row)
            db.flush()
        elif property_id in domains and row.domain == property_id:
            row.domain = domains[property_id]
        rows.append(row)
    db.commit()
    return rows


def _as_of(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time(), tzinfo=UTC)


def _synthetic_hash(fingerprint: str, run_id) -> str:
    return hashlib.sha256(f"{fingerprint}:{run_id}".encode()).hexdigest()


def _metric_values(result: dict, names: list[str]) -> dict[str, float]:
    """Parse present metrics only; absent values must not become zeroes here."""
    if not result["rows"]:
        return {}
    values = result["rows"][0]["metrics"]
    parsed: dict[str, float] = {}
    for name, raw in zip(result["metrics"], values, strict=False):
        if raw is None:
            continue
        try:
            parsed[name] = float(raw)
        except (TypeError, ValueError):
            continue
    return parsed


def _legacy_int(values: dict[str, float], name: str) -> int:
    """Explicit zero-fill for the legacy non-nullable daily/realtime integer columns."""
    value = values.get(name)
    return int(value) if value is not None else 0


def _quality(results: list[dict]) -> dict:
    return {
        "sampled": any(result["sampled"] for result in results),
        "thresholded": any(result["thresholded"] for result in results),
        "has_other_row": any(result["has_other_row"] for result in results),
        "currency": next((result["currency"] for result in results if result["currency"]), None),
        "time_zone": next((result["time_zone"] for result in results if result["time_zone"]), None),
        "quota": results[0]["quota"] if results else {},
    }


def _export_row(db: DBSession, *, source_type: str, fingerprint: str, run_id, connection: Ga4Connection,
                day: date | None, captured_at: datetime, data_state: str, rows: int,
                quality: dict, signal_family: str, metadata: dict | None = None) -> ExternalExport:
    export = ExternalExport(
        source_type=source_type,
        domain=connection.domain,
        brand=None,
        file_name=f"ga4-api:{connection.property_id}:{day.isoformat() if day else captured_at.isoformat()}:{data_state}",
        file_hash=_synthetic_hash(fingerprint, run_id),
        period_from=_as_of(day) if day else captured_at,
        period_to=_as_of(day) if day else captured_at,
        exported_at=datetime.now(UTC),
        row_count=rows,
        status="api",
        provider="google",
        provenance_source="ga4",
        import_method="api",
        capture_method="run_report" if day else "runRealtimeReport",
        request_fingerprint=fingerprint,
        data_as_of=_as_of(day) if day else captured_at,
        is_estimate=False,
        signal_family=signal_family,
        source_tool="analytics-data-v1beta",
        property_ref=connection.property_id,
        data_state=data_state,
        completeness=data_state,
        rows_returned=rows,
        sync_metadata={
            "sampled": quality["sampled"],
            "thresholded": quality["thresholded"],
            "has_other_row": quality["has_other_row"],
            "quota": quality["quota"],
            **(metadata or {}),
        },
        sync_run_id=run_id,
    )
    db.add(export)
    db.flush()
    return export


def sync_ga4_day(
    db: DBSession,
    *,
    property_id: str,
    day: date,
    provisional: bool = False,
    client: Ga4Client | None = None,
    force: bool = False,
) -> dict:
    settings = get_settings()
    if not settings.source_enabled("ga4"):
        return {"skipped": "disabled", "property_id": property_id, "day": day.isoformat()}

    connection = (
        db.query(Ga4Connection).filter(Ga4Connection.property_id == str(property_id)).one_or_none()
    )
    if connection is None or not connection.enabled:
        return {"skipped": "property_not_enabled", "property_id": property_id, "day": day.isoformat()}

    data_state = "provisional" if provisional else "final"
    params = {
        "property_id": str(property_id),
        "day": day.isoformat(),
        "data_state": data_state,
    }
    fingerprint = request_fingerprint("ga4", "daily", params)
    with source_lock("ga4", f"{property_id}:{day}:{data_state}", ttl_seconds=300) as acquired:
        if not acquired:
            return {"skipped": "locked", "property_id": property_id, "day": day.isoformat()}

        if not force and find_completed_run(
            db, source="ga4", operation="daily", params=params, max_age=timedelta(hours=6)
        ):
            return {"skipped": "already_synced", "property_id": property_id, "day": day.isoformat()}

        run = start_run(
            db,
            source="ga4",
            operation="daily",
            params=params,
            endpoint="properties.runReport",
            property_ref=str(property_id),
        )
        client = client or Ga4Client(property_id)
        try:
            supported = client.supported_metrics()
            totals_metrics = [name for name in TOTALS_METRICS if name in supported] or list(TOTALS_METRICS)
            optional = [name for name in OPTIONAL_METRICS if name in supported]
            totals = client.run_report(
                start_date=day, end_date=day, dimensions=[], metrics=totals_metrics + optional
            )
            detail = client.run_report(
                start_date=day,
                end_date=day,
                dimensions=["date", "eventName"],
                metrics=list(EVENT_METRICS),
                row_limit=settings.ga4_row_limit,
            )
            quality = _quality([totals, detail])
            values = _metric_values(totals, totals["metrics"])
            detail_rows = detail["rows"]
            row_count = 1 + len(detail_rows)

            export = _export_row(
                db,
                source_type="ga4_api",
                fingerprint=fingerprint,
                run_id=run.id,
                connection=connection,
                day=day,
                captured_at=datetime.now(UTC),
                data_state=data_state,
                rows=row_count,
                quality=quality,
                signal_family="measured",
                metadata={"metrics_requested": totals["metrics"], "detail_metrics": detail["metrics"]},
            )

            suffix = "provisional" if provisional else "final"
            for metric, value in values.items():
                record_observation(
                    db,
                    source="ga4",
                    subject_type="property",
                    subject=str(property_id),
                    metric=f"ga4.{METRIC_LABELS.get(metric, metric)}.{suffix}",
                    value=value,
                    unit="count",
                    signal_family="measured",
                    source_ref=str(property_id),
                    data_as_of=_as_of(day),
                    raw_payload={
                        "data_state": data_state,
                        "sampled": quality["sampled"],
                        "thresholded": quality["thresholded"],
                        "note": "Key events are not mapped to leads." if metric == "keyEvents" else None,
                    },
                )

            for row in detail_rows:
                event_name = row["dimensions"][1] if len(row["dimensions"]) > 1 else ""
                if not event_name:
                    continue
                event_values = dict(zip(detail["metrics"], row["metrics"], strict=False))
                raw_event_count = event_values.get("eventCount")
                if raw_event_count is None:
                    continue
                try:
                    event_count = float(raw_event_count)
                except (TypeError, ValueError):
                    continue
                record_observation(
                    db,
                    source="ga4",
                    subject_type="event",
                    subject=event_name,
                    metric=f"ga4.event_count.{suffix}",
                    value=event_count,
                    unit="count",
                    signal_family="measured",
                    source_ref=str(property_id),
                    data_as_of=_as_of(day),
                    raw_payload={"data_state": data_state, "currency": quality["currency"]},
                )

            exists = (
                db.query(Ga4DailyMetric)
                .filter(
                    Ga4DailyMetric.property_ref == str(property_id),
                    Ga4DailyMetric.day == day,
                    Ga4DailyMetric.data_state == data_state,
                )
                .first()
            )
            if exists is None:
                db.add(
                    Ga4DailyMetric(
                        export_id=export.id,
                        sync_run_id=run.id,
                        property_id=connection.id,
                        property_ref=str(property_id),
                        domain=connection.domain,
                        day=day,
                        data_state=data_state,
                        is_provisional=provisional,
                        sessions=_legacy_int(values, "sessions"),
                        total_users=_legacy_int(values, "totalUsers"),
                        screen_page_views=_legacy_int(values, "screenPageViews"),
                        event_count=_legacy_int(values, "eventCount"),
                        key_events=_legacy_int(values, "keyEvents"),
                        currency=quality["currency"],
                        time_zone=quality["time_zone"],
                        sampled=quality["sampled"],
                        thresholded=quality["thresholded"],
                        has_other_row=quality["has_other_row"],
                        row_count=row_count,
                        dimension_keys=[],
                        metric_keys=list(totals["metrics"]),
                        quota_snapshot=quality["quota"],
                        provenance_source="ga4",
                        import_method="api",
                        capture_method="run_report",
                        request_fingerprint=fingerprint,
                        data_as_of=_as_of(day),
                        is_estimate=False,
                        signal_family="measured",
                        raw_payload=totals,
                    )
                )

            finish_run(db, run, rows=row_count, metadata={"data_state": data_state, "quality": quality})
            if quality["currency"]:
                connection.currency = quality["currency"]
            if quality["time_zone"]:
                connection.time_zone = quality["time_zone"]
            connection.last_success_at = datetime.now(UTC)
            connection.last_error = None
            db.commit()
            return {
                "property_id": str(property_id),
                "day": day.isoformat(),
                "data_state": data_state,
                "rows": row_count,
                "sampled": quality["sampled"],
                "thresholded": quality["thresholded"],
                "has_other_row": quality["has_other_row"],
                "run_id": str(run.id),
            }
        except Exception as exc:
            code = exc.error_code if isinstance(exc, Ga4Error) else type(exc).__name__
            fail_run(db, run, error=str(exc), error_code=code)
            connection.last_error = str(exc)[:2000]
            db.commit()
            raise


def capture_realtime(
    db: DBSession,
    *,
    property_id: str,
    client: Ga4Client | None = None,
) -> dict:
    """Operational snapshot. Never writes ``metric_observations`` or KPI rows."""
    settings = get_settings()
    if not settings.source_enabled("ga4"):
        return {"skipped": "disabled", "property_id": str(property_id)}

    connection = (
        db.query(Ga4Connection).filter(Ga4Connection.property_id == str(property_id)).one_or_none()
    )
    if connection is None or not connection.enabled:
        return {"skipped": "property_not_enabled", "property_id": str(property_id)}

    captured_at = datetime.now(UTC)
    params = {"property_id": str(property_id), "captured_minute": captured_at.strftime("%Y%m%d%H%M")}
    fingerprint = request_fingerprint("ga4", "realtime", params)
    with source_lock("ga4", f"{property_id}:realtime:{params['captured_minute']}", ttl_seconds=120) as acquired:
        if not acquired:
            return {"skipped": "locked", "property_id": str(property_id)}

        run = start_run(
            db,
            source="ga4",
            operation="realtime",
            params=params,
            endpoint="properties.runRealtimeReport",
            property_ref=str(property_id),
        )
        client = client or Ga4Client(property_id)
        try:
            result = client.run_realtime_report(
                dimensions=[], metrics=["activeUsers", "eventCount"]
            )
            quality = _quality([result])
            values = _metric_values(result, result["metrics"])
            export = _export_row(
                db,
                source_type="ga4_realtime_api",
                fingerprint=fingerprint,
                run_id=run.id,
                connection=connection,
                day=None,
                captured_at=captured_at,
                data_state="realtime",
                rows=1,
                quality=quality,
                signal_family="operational",
            )
            db.add(
                Ga4RealtimeSnapshot(
                    export_id=export.id,
                    sync_run_id=run.id,
                    property_id=connection.id,
                    property_ref=str(property_id),
                    domain=connection.domain,
                    captured_at=captured_at,
                    timespan="30m",
                    active_users=_legacy_int(values, "activeUsers"),
                    event_count=_legacy_int(values, "eventCount"),
                    sampled=quality["sampled"],
                    thresholded=quality["thresholded"],
                    has_other_row=quality["has_other_row"],
                    quota_snapshot=quality["quota"],
                    provenance_source="ga4",
                    import_method="api",
                    capture_method="runRealtimeReport",
                    request_fingerprint=fingerprint,
                    data_as_of=captured_at,
                    is_estimate=False,
                    signal_family="operational",
                    raw_payload=result,
                )
            )
            finish_run(db, run, rows=1, metadata={"realtime": True})
            db.commit()
            return {
                "property_id": str(property_id),
                "captured_at": captured_at.isoformat(),
                "active_users": _legacy_int(values, "activeUsers"),
                "sampled": quality["sampled"],
                "thresholded": quality["thresholded"],
                "run_id": str(run.id),
            }
        except Exception as exc:
            code = exc.error_code if isinstance(exc, Ga4Error) else type(exc).__name__
            fail_run(db, run, error=str(exc), error_code=code)
            db.commit()
            raise


def get_ga4_summary(db: DBSession, *, property_id: str, day: date) -> dict:
    rows = (
        db.query(Ga4DailyMetric)
        .filter(Ga4DailyMetric.property_ref == str(property_id), Ga4DailyMetric.day == day)
        .all()
    )
    return {
        "property_id": str(property_id),
        "day": day.isoformat(),
        "finalized": _daily_dict(next((row for row in rows if row.data_state == "final"), None)),
        "provisional": _daily_dict(next((row for row in rows if row.data_state == "provisional"), None)),
        "note": "Realtime snapshots are operational and never counted as historical KPIs.",
    }


def _daily_dict(row: Ga4DailyMetric | None) -> dict | None:
    if row is None:
        return None
    return {
        "sessions": row.sessions,
        "total_users": row.total_users,
        "screen_page_views": row.screen_page_views,
        "event_count": row.event_count,
        "key_events": row.key_events,
        "data_state": row.data_state,
        "is_provisional": row.is_provisional,
        "sampled": row.sampled,
        "thresholded": row.thresholded,
        "has_other_row": row.has_other_row,
        "currency": row.currency,
        "time_zone": row.time_zone,
        "is_estimate": row.is_estimate,
        "signal_family": row.signal_family,
    }


def stale_connections(db: DBSession, *, max_age_hours: int = 48) -> list[Ga4Connection]:
    cutoff = datetime.now(UTC) - timedelta(hours=max_age_hours)
    return (
        db.query(Ga4Connection)
        .filter(
            Ga4Connection.enabled.is_(True),
            (Ga4Connection.last_success_at.is_(None)) | (Ga4Connection.last_success_at < cutoff),
        )
        .all()
    )
