"""On-demand GSC reporting over bounded date ranges.

Reporting reads are append-only: every panel pull is fingerprinted and stored
as an ``external_exports`` row with provenance, and a repeat request reuses the
cached payload unless ``force=True``. Totals use ``dataState=final`` and stop at
Pacific D-3 so a partial day can never appear as a measured fact. No missing
metric is coerced to zero — absent values come back as ``None``.

Google rejects ``query`` grouping for ``WEB_MULTIMODAL``, so the Queries panel
uses ``type=web`` and says so in the response. Everything else stays
multimodal as requested.
"""

import hashlib
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.external import ExternalExport
from app.models.gsc import GscProperty
from app.services.gsc_client import GscClient, GscError
from app.services.source_limits import source_lock
from app.services.source_runs import fail_run, finish_run, request_fingerprint, start_run

#: Final GSC data trails Pacific time by ~3 days; stop there for measured KPIs.
FINAL_LAG_DAYS = 3

RANGES: dict[str, dict[str, Any]] = {
    "30d": {"days": 30, "label": "Last 30 days"},
    "3mo": {"days": 90, "label": "Last 3 months"},
    "6mo": {"days": 180, "label": "Last 6 months"},
}

# name, dimension (None = totals), search type, row cap, page cap
PANELS: tuple[tuple[str, str | None, str, int, int | None], ...] = (
    ("totals", None, "webMultimodal", 1, 1),
    ("days", "date", "webMultimodal", 200, 1),
    ("pages", "page", "webMultimodal", 50, 1),
    ("devices", "device", "webMultimodal", 20, 1),
    ("queries", "query", "web", 50, 1),
)

DIMENSION_PANELS = ("days", "pages", "devices", "queries")
PANEL_SEARCH_TYPES = {panel: search_type for panel, _, search_type, _, _ in PANELS}
METRIC_KEYS = ("clicks", "impressions", "ctr", "position")


class GscReportUnavailable(RuntimeError):
    """The source is disabled, unseeded, locked or the vendor rejected a pull."""


def range_dates(range_key: str, today: date | None = None) -> tuple[date, date]:
    """Inclusive Pacific-day window ending at the last reliable final day."""
    if range_key not in RANGES:
        raise ValueError(f"Unsupported range: {range_key}")
    pacific_today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    end = (today or pacific_today) - timedelta(days=FINAL_LAG_DAYS)
    start = end - timedelta(days=RANGES[range_key]["days"] - 1)
    return start, end


def _panel_fingerprint(
    site_url: str, start: date, end: date, panel: str, dimension: str | None, search_type: str
) -> str:
    return request_fingerprint(
        "gsc",
        "report",
        {
            "site_url": site_url,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "panel": panel,
            "dimensions": [dimension] if dimension else [],
            "search_type": search_type,
            "data_state": "final",
        },
    )


def _as_of(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


def _cached(
    db: DBSession, fingerprint: str
) -> ExternalExport | None:
    return (
        db.query(ExternalExport)
        .filter(
            ExternalExport.source_type == "search_console_report_api",
            ExternalExport.request_fingerprint == fingerprint,
        )
        .order_by(ExternalExport.exported_at.desc())
        .first()
    )


def _metric_dict(row: dict[str, Any] | None, *, key: str | None = None) -> dict[str, Any]:
    """Keep absent metrics absent; never turn `null` into `0`."""
    result: dict[str, Any] = {}
    if key is not None:
        result["key"] = key
    source = row or {}
    for metric in METRIC_KEYS:
        result[metric] = source.get(metric)
    return result


def _shape_rows(rows: list[dict[str, Any]], panel: str) -> list[dict[str, Any]]:
    shaped: list[dict[str, Any]] = []
    for row in rows:
        keys = list(row.get("keys") or [])
        key = str(keys[0]) if keys else None
        shaped.append(_metric_dict(row, key=key))
    return shaped


def _fetch_panel(
    db: DBSession,
    client: GscClient,
    *,
    property_row: GscProperty,
    site_url: str,
    start: date,
    end: date,
    panel: str,
    dimension: str | None,
    search_type: str,
    row_limit: int,
    max_pages: int | None,
    fingerprint: str,
) -> dict[str, Any]:
    domain = property_row.domain
    lock_key = f"report:{site_url}:{start}:{end}:{panel}:{search_type}"
    params = {
        "site_url": site_url,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "panel": panel,
        "dimensions": [dimension] if dimension else [],
        "search_type": search_type,
        "data_state": "final",
    }
    with source_lock("gsc", lock_key, ttl_seconds=300) as acquired:
        if not acquired:
            raise GscReportUnavailable(f"GSC report panel '{panel}' is locked by another request")

        run = start_run(
            db,
            source="gsc",
            operation="report",
            params=params,
            endpoint="searchanalytics.query",
            property_ref=site_url,
        )
        try:
            result = client.query_range(
                site_url,
                start,
                end,
                dimensions=[dimension] if dimension else [],
                search_type=search_type,
                data_state="final",
                row_limit=row_limit,
                max_pages=max_pages,
            )
            rows = list(result.get("rows") or [])
            metadata = dict(result.get("metadata") or {})
            export = ExternalExport(
                source_type="search_console_report_api",
                domain=domain,
                brand=None,
                file_name=f"gsc-report:{site_url}:{start.isoformat()}:{end.isoformat()}:{panel}:{search_type}",
                # One append-only row per fetch; force=True must never overwrite a capture.
                file_hash=hashlib.sha256(f"report:{fingerprint}:{run.id}".encode("utf-8")).hexdigest(),
                period_from=_as_of(start),
                period_to=_as_of(end),
                exported_at=datetime.now(UTC),
                row_count=len(rows),
                status="api",
                provider="google",
                provenance_source="gsc",
                import_method="api",
                capture_method="search_analytics",
                request_fingerprint=fingerprint,
                data_as_of=_as_of(end),
                is_estimate=False,
                signal_family="measured",
                source_tool="search-console-api-v1",
                property_ref=site_url,
                search_type=search_type,
                data_state="final",
                dimensions=[dimension] if dimension else [],
                start_row=0,
                rows_returned=len(rows),
                attempt=int((run.sync_metadata or {}).get("attempt", 1)),
                quota_units=None,
                completeness="final",
                sync_metadata={
                    "panel": panel,
                    "range_start": start.isoformat(),
                    "range_end": end.isoformat(),
                    **metadata,
                },
                sync_run_id=run.id,
                raw_payload={"rows": rows, "metadata": metadata},
            )
            db.add(export)
            finish_run(db, run, rows=len(rows), metadata={"panel": panel})
            db.commit()
            return {"rows": rows, "metadata": metadata, "captured_at": export.exported_at}
        except Exception as exc:
            code = exc.error_code if isinstance(exc, GscError) else type(exc).__name__
            fail_run(db, run, error=str(exc), error_code=code)
            db.commit()
            if isinstance(exc, GscReportUnavailable):
                raise
            raise GscReportUnavailable(f"GSC {panel} pull failed: {exc}") from exc


def get_gsc_report(
    db: DBSession,
    *,
    site_url: str,
    range_key: str,
    client: GscClient | None = None,
    force: bool = False,
    today: date | None = None,
) -> dict[str, Any]:
    """Return a measured, provenance-tagged report for one property and range."""
    settings = get_settings()
    if not settings.source_enabled("gsc"):
        raise GscReportUnavailable("GSC adapter is disabled by kill switch")

    property_row = db.query(GscProperty).filter(GscProperty.site_url == site_url).one_or_none()
    if property_row is None or not property_row.enabled:
        raise GscReportUnavailable("Unknown or disabled GSC property; seed it first")

    start, end = range_dates(range_key, today)
    client = client or GscClient()

    payloads: dict[str, dict[str, Any]] = {}
    cache_hits: list[str] = []
    captured: list[datetime] = []

    for panel, dimension, search_type, row_limit, max_pages in PANELS:
        fingerprint = _panel_fingerprint(site_url, start, end, panel, dimension, search_type)
        export = _cached(db, fingerprint)
        if export is not None and not force and export.raw_payload:
            payload = {
                "rows": list((export.raw_payload or {}).get("rows") or []),
                "metadata": dict((export.raw_payload or {}).get("metadata") or {}),
                "captured_at": export.exported_at,
            }
            cache_hits.append(panel)
        else:
            payload = _fetch_panel(
                db,
                client,
                property_row=property_row,
                site_url=site_url,
                start=start,
                end=end,
                panel=panel,
                dimension=dimension,
                search_type=search_type,
                row_limit=row_limit,
                max_pages=max_pages,
                fingerprint=fingerprint,
            )
        payloads[panel] = payload
        if payload.get("captured_at"):
            captured.append(payload["captured_at"])

    totals_row = next(iter(payloads["totals"]["rows"]), None)
    panels: dict[str, Any] = {}
    for panel in DIMENSION_PANELS:
        payload = payloads[panel]
        panels[panel] = {
            "rows": _shape_rows(payload["rows"], panel),
            "search_type": PANEL_SEARCH_TYPES[panel],
            "truncated": bool(payload["metadata"].get("truncated")),
            "captured_at": payload["captured_at"].isoformat() if payload.get("captured_at") else None,
        }

    latest = max(captured) if captured else None
    return {
        "site_url": site_url,
        "range": range_key,
        "range_label": RANGES[range_key]["label"],
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "data_state": "final",
        "search_types": {
            "panels": "webMultimodal",
            "queries": "web",
        },
        "totals": _metric_dict(totals_row),
        "panels": panels,
        "is_estimate": False,
        "signal_family": "measured",
        "captured_at": latest.isoformat() if latest else None,
        "cache_hit": len(cache_hits) == len(PANELS),
        "note": (
            "Measured GSC totals, dataState=final through Pacific D-3. "
            "Days, Pages and Devices use webMultimodal; Queries uses web because "
            "Google rejects query grouping for webMultimodal. Detail rows are directional only."
        ),
    }
