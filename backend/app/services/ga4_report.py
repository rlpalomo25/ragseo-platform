"""On-demand GA4 reporting over bounded date ranges.

Reporting reads are append-only: each panel pull is fingerprinted and stored as
an ``external_exports`` row with provenance, and a repeat request reuses the
cached payload unless ``force=True``. Final reports stop at D-3 in the property
timezone; provisional reports may end at D-1 but are always labelled as such.

Only dimensions and metrics returned by the property's official ``getMetadata``
response are requested. An absent metric stays ``None`` — reporting never
coerces a missing value to zero. Realtime snapshots remain outside this module.
"""

import hashlib
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.external import ExternalExport
from app.models.ga4 import Ga4Connection
from app.services.ga4_client import Ga4Client, Ga4Error
from app.services.source_limits import source_lock
from app.services.source_runs import fail_run, finish_run, request_fingerprint, start_run

FINAL_LAG_DAYS = 3
PROVISIONAL_LAG_DAYS = 1

RANGES: dict[str, dict[str, Any]] = {
    "30d": {"days": 30, "label": "Last 30 days"},
    "3mo": {"days": 90, "label": "Last 3 months"},
    "6mo": {"days": 180, "label": "Last 6 months"},
}

OVERVIEW_METRICS = (
    "sessions",
    "totalUsers",
    "newUsers",
    "engagedSessions",
    "engagementRate",
    "screenPageViews",
    "keyEvents",
)
LANDING_METRICS = (
    "sessions",
    "engagedSessions",
    "engagementRate",
    "screenPageViewsPerSession",
    "keyEvents",
)
AUDIENCE_METRICS = (
    "sessions",
    "engagedSessions",
    "engagementRate",
    "averageSessionDuration",
    "keyEvents",
)

# panel, dimensions, metrics, row cap
PANELS: tuple[tuple[str, tuple[str, ...], tuple[str, ...], int], ...] = (
    ("totals", (), OVERVIEW_METRICS, 1),
    ("days", ("date",), OVERVIEW_METRICS, 400),
    ("channels", ("sessionDefaultChannelGroup",), OVERVIEW_METRICS, 50),
    ("landing_pages", ("landingPage",), LANDING_METRICS, 500),
    ("devices", ("deviceCategory",), AUDIENCE_METRICS, 20),
    ("countries", ("country",), AUDIENCE_METRICS, 100),
)

PANEL_NAMES = tuple(panel for panel, _, _, _ in PANELS)


class Ga4ReportUnavailable(RuntimeError):
    """The source is disabled, unseeded, locked or the vendor rejected a pull."""


def _zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def range_dates(
    range_key: str,
    *,
    data_state: str,
    time_zone: str | None,
    today: date | None = None,
) -> tuple[date, date]:
    """Inclusive property-local window ending at the last reliable day."""
    if range_key not in RANGES:
        raise ValueError(f"Unsupported range: {range_key}")
    if data_state not in ("final", "provisional"):
        raise ValueError(f"Unsupported data state: {data_state}")
    local_today = today or datetime.now(_zone(time_zone)).date()
    lag = FINAL_LAG_DAYS if data_state == "final" else PROVISIONAL_LAG_DAYS
    end = local_today - timedelta(days=lag)
    start = end - timedelta(days=RANGES[range_key]["days"] - 1)
    return start, end


def _as_of(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


def _api_names(metadata: dict[str, Any], key: str) -> set[str]:
    names = set()
    for entry in metadata.get(key, []):
        name = entry.get("apiName") or entry.get("api_name")
        if name:
            names.add(name)
    return names


def _panel_fingerprint(
    property_id: str,
    start: date,
    end: date,
    panel: str,
    dimensions: tuple[str, ...],
    metrics: tuple[str, ...],
    data_state: str,
) -> str:
    return request_fingerprint(
        "ga4",
        "report",
        {
            "property_id": property_id,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "panel": panel,
            "dimensions": list(dimensions),
            "metrics": list(metrics),
            "data_state": data_state,
        },
    )


def _cached(db: DBSession, fingerprint: str) -> ExternalExport | None:
    return (
        db.query(ExternalExport)
        .filter(
            ExternalExport.source_type == "ga4_report_api",
            ExternalExport.request_fingerprint == fingerprint,
        )
        .order_by(ExternalExport.exported_at.desc())
        .first()
    )


def _parse(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _shape_rows(
    rows: list[dict[str, Any]], dimensions: tuple[str, ...], metrics: tuple[str, ...]
) -> list[dict[str, Any]]:
    shaped: list[dict[str, Any]] = []
    for row in rows:
        values = row.get("metrics") or []
        item: dict[str, Any] = {name: _parse(raw) for name, raw in zip(metrics, values, strict=False)}
        dims = [str(value) for value in (row.get("dimensions") or [])]
        if dimensions:
            item["key"] = dims[0] if dims else None
        shaped.append(item)
    return shaped


def _fetch_panel(
    db: DBSession,
    client: Ga4Client,
    *,
    connection: Ga4Connection,
    start: date,
    end: date,
    panel: str,
    dimensions: tuple[str, ...],
    metrics: tuple[str, ...],
    row_limit: int,
    data_state: str,
    fingerprint: str,
) -> dict[str, Any]:
    lock_key = f"report:{connection.property_id}:{start}:{end}:{panel}:{data_state}"
    params = {
        "property_id": connection.property_id,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "panel": panel,
        "dimensions": list(dimensions),
        "metrics": list(metrics),
        "data_state": data_state,
    }
    with source_lock("ga4", lock_key, ttl_seconds=300) as acquired:
        if not acquired:
            raise Ga4ReportUnavailable(f"GA4 report panel '{panel}' is locked by another request")

        run = start_run(
            db,
            source="ga4",
            operation="report",
            params=params,
            endpoint="properties.runReport",
            property_ref=connection.property_id,
        )
        try:
            result = client.run_report(
                start_date=start,
                end_date=end,
                dimensions=list(dimensions),
                metrics=list(metrics),
                row_limit=row_limit,
                order_bys=(
                    [{"metric": {"metric_name": metrics[0]}, "desc": True}] if dimensions else None
                ),
            )
            rows = _shape_rows(list(result.get("rows") or []), dimensions, metrics)
            metadata = dict(result.get("metadata") or {})
            quality = {
                "sampled": bool(result.get("sampled")),
                "thresholded": bool(result.get("thresholded")),
                "has_other_row": bool(result.get("has_other_row")),
                "quota": result.get("quota") or {},
                "time_zone": result.get("time_zone"),
                "currency": result.get("currency"),
            }
            export = ExternalExport(
                source_type="ga4_report_api",
                domain=connection.domain,
                brand=None,
                file_name=(
                    f"ga4-report:{connection.property_id}:{start.isoformat()}:"
                    f"{end.isoformat()}:{panel}:{data_state}"
                ),
                # Append-only: force=True must never overwrite an earlier capture.
                file_hash=hashlib.sha256(f"report:{fingerprint}:{run.id}".encode()).hexdigest(),
                period_from=_as_of(start),
                period_to=_as_of(end),
                exported_at=datetime.now(UTC),
                row_count=len(rows),
                status="api",
                provider="google",
                provenance_source="ga4",
                import_method="api",
                capture_method="run_report",
                request_fingerprint=fingerprint,
                data_as_of=_as_of(end),
                is_estimate=False,
                signal_family="measured",
                source_tool="analytics-data-v1beta",
                property_ref=connection.property_id,
                data_state=data_state,
                dimensions=list(dimensions),
                start_row=0,
                rows_returned=len(rows),
                attempt=int((run.sync_metadata or {}).get("attempt", 1)),
                quota_units=None,
                completeness=data_state,
                sync_metadata={
                    "panel": panel,
                    "range_start": start.isoformat(),
                    "range_end": end.isoformat(),
                    **quality,
                },
                sync_run_id=run.id,
                raw_payload={
                    "rows": rows,
                    "dimensions": list(dimensions),
                    "metrics": list(metrics),
                    "metadata": metadata,
                    "quality": quality,
                },
            )
            db.add(export)
            finish_run(db, run, rows=len(rows), metadata={"panel": panel})
            db.commit()
            return {
                "rows": rows,
                "dimensions": list(dimensions),
                "metrics": list(metrics),
                "sampled": quality["sampled"],
                "thresholded": quality["thresholded"],
                "has_other_row": quality["has_other_row"],
                "captured_at": export.exported_at,
            }
        except Exception as exc:
            code = exc.error_code if isinstance(exc, Ga4Error) else type(exc).__name__
            fail_run(db, run, error=str(exc), error_code=code)
            db.commit()
            if isinstance(exc, Ga4ReportUnavailable):
                raise
            raise Ga4ReportUnavailable(f"GA4 {panel} pull failed: {exc}") from exc


def get_ga4_report(
    db: DBSession,
    *,
    property_id: str,
    range_key: str,
    data_state: str = "final",
    client: Ga4Client | None = None,
    force: bool = False,
    today: date | None = None,
) -> dict[str, Any]:
    """Return a measured, provenance-tagged GA4 report for one property and range."""
    settings = get_settings()
    if not settings.source_enabled("ga4"):
        raise Ga4ReportUnavailable("GA4 adapter is disabled by kill switch")

    connection = (
        db.query(Ga4Connection).filter(Ga4Connection.property_id == str(property_id)).one_or_none()
    )
    if connection is None or not connection.enabled:
        raise Ga4ReportUnavailable("Unknown or disabled GA4 property; seed it first")

    start, end = range_dates(
        range_key,
        data_state=data_state,
        time_zone=connection.time_zone,
        today=today,
    )
    client = client or Ga4Client(property_id)
    metadata = client.get_metadata()
    supported_metrics = _api_names(metadata, "metrics")
    supported_dimensions = _api_names(metadata, "dimensions")

    payloads: dict[str, dict[str, Any]] = {}
    cache_hits: list[str] = []
    captured: list[datetime] = []

    for panel, dims, metrics, row_limit in PANELS:
        dimensions = tuple(name for name in dims if not supported_dimensions or name in supported_dimensions)
        selected = tuple(name for name in metrics if not supported_metrics or name in supported_metrics)
        if dims and not dimensions:
            raise Ga4ReportUnavailable(
                f"GA4 property does not support dimension '{dims[0]}' required by panel '{panel}'"
            )
        if not selected:
            raise Ga4ReportUnavailable(
                f"GA4 property does not support any metric required by panel '{panel}'"
            )
        fingerprint = _panel_fingerprint(
            connection.property_id, start, end, panel, dimensions, selected, data_state
        )
        export = _cached(db, fingerprint)
        if export is not None and not force and export.raw_payload:
            payload = dict(export.raw_payload or {})
            quality = payload.pop("quality", {}) or {}
            payload.update(quality)
            payload["captured_at"] = export.exported_at
            cache_hits.append(panel)
        else:
            payload = _fetch_panel(
                db,
                client,
                connection=connection,
                start=start,
                end=end,
                panel=panel,
                dimensions=dimensions,
                metrics=selected,
                row_limit=row_limit,
                data_state=data_state,
                fingerprint=fingerprint,
            )
        payloads[panel] = payload
        if payload.get("captured_at"):
            captured.append(payload["captured_at"])

    panels: dict[str, Any] = {}
    for name in PANEL_NAMES:
        payload = payloads[name]
        panels[name] = {
            "rows": payload["rows"],
            "dimensions": payload["dimensions"],
            "metrics": payload["metrics"],
            "sampled": bool(payload.get("sampled")),
            "thresholded": bool(payload.get("thresholded")),
            "has_other_row": bool(payload.get("has_other_row")),
            "captured_at": payload["captured_at"].isoformat() if payload.get("captured_at") else None,
        }

    latest = max(captured) if captured else None
    totals_rows = panels["totals"]["rows"]
    return {
        "property_id": connection.property_id,
        "domain": connection.domain,
        "time_zone": connection.time_zone or (metadata.get("time_zone") or "UTC"),
        "range": range_key,
        "range_label": RANGES[range_key]["label"],
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "data_state": data_state,
        "is_provisional": data_state == "provisional",
        "totals": totals_rows[0] if totals_rows else None,
        "panels": panels,
        "is_estimate": False,
        "signal_family": "measured",
        "captured_at": latest.isoformat() if latest else None,
        "cache_hit": len(cache_hits) == len(PANELS),
        "note": (
            "Measured GA4 Data API report. Final data stops at D-3 in the property timezone; "
            "provisional data is labelled separately. Key events are not mapped to leads. "
            "Missing metrics stay missing and are rendered as an em dash."
        ),
    }
