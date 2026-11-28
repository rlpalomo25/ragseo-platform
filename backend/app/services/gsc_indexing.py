"""GSC Page Indexing data: top-page URL inspections and sitemap declarations.

Both reads use official Search Console APIs only. There is no public API for the
aggregate "Page Indexing" screen in the GSC UI, so this tab presents per-URL
coverage from URL Inspection plus the submitted/indexed counts reported by the
Sitemaps API. Every response is append-only, provenance-tagged and cached by
fingerprint; missing fields stay ``None`` instead of becoming zero.
"""

import hashlib
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.external import ExternalExport
from app.models.gsc import GscProperty
from app.services.gsc_client import GscClient, GscError
from app.services.gsc_report import RANGES, range_dates
from app.services.source_limits import source_lock
from app.services.source_runs import fail_run, finish_run, request_fingerprint, start_run

#: Bounded per snapshot — URL Inspection is quota-limited per property.
URL_LIMIT = 25
SITEMAP_LIMIT = 20


class GscIndexingUnavailable(RuntimeError):
    """Disabled source, unseeded property, lock or vendor rejection."""


def _pacific_today() -> date:
    return datetime.now(ZoneInfo("America/Los_Angeles")).date()


def _property(db: DBSession, site_url: str) -> GscProperty:
    if not get_settings().source_enabled("gsc"):
        raise GscIndexingUnavailable("GSC adapter is disabled by kill switch")
    row = db.query(GscProperty).filter(GscProperty.site_url == site_url).one_or_none()
    if row is None or not row.enabled:
        raise GscIndexingUnavailable("Unknown or disabled GSC property; seed it first")
    return row


def _cached(db: DBSession, fingerprint: str, source_type: str) -> ExternalExport | None:
    return (
        db.query(ExternalExport)
        .filter(
            ExternalExport.source_type == source_type,
            ExternalExport.request_fingerprint == fingerprint,
        )
        .order_by(ExternalExport.exported_at.desc())
        .first()
    )


def _store(
    db: DBSession,
    *,
    run,
    property_row: GscProperty,
    site_url: str,
    source_type: str,
    fingerprint: str,
    file_name: str,
    payload: dict[str, Any],
    search_type: str,
    dimensions: list[str],
    data_as_of: datetime,
) -> ExternalExport:
    row = ExternalExport(
        source_type=source_type,
        domain=property_row.domain,
        brand=None,
        file_name=file_name,
        file_hash=hashlib.sha256(f"{source_type}:{fingerprint}:{run.id}".encode("utf-8")).hexdigest(),
        period_from=None,
        period_to=None,
        exported_at=datetime.now(UTC),
        row_count=len(payload.get("rows") or payload.get("sitemaps") or payload.get("urls") or []),
        status="api",
        provider="google",
        provenance_source="gsc",
        import_method="api",
        capture_method="search_console_api",
        request_fingerprint=fingerprint,
        data_as_of=data_as_of,
        is_estimate=False,
        signal_family="measured",
        source_tool="search-console-api-v1",
        property_ref=site_url,
        search_type=search_type,
        data_state="current",
        dimensions=dimensions,
        start_row=0,
        rows_returned=row_count_value(payload),
        attempt=int((run.sync_metadata or {}).get("attempt", 1)),
        quota_units=None,
        completeness="current",
        sync_metadata={"source_type": source_type},
        sync_run_id=run.id,
        raw_payload=payload,
    )
    db.add(row)
    return row


def row_count_value(payload: dict[str, Any]) -> int:
    for key in ("rows", "sitemaps", "urls"):
        value = payload.get(key)
        if isinstance(value, list):
            return len(value)
    return 0


def _int_or_none(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _shape_inspection(url: str, result: dict[str, Any], captured_at: str | None) -> dict[str, Any]:
    inspection = (result or {}).get("inspectionResult") or {}
    index = inspection.get("indexStatusResult") or {}
    mobile = inspection.get("mobileUsabilityResult") or {}
    rich = inspection.get("richResultsResult") or {}
    google_canonical = index.get("googleCanonical")
    user_canonical = index.get("userCanonical")
    referring = index.get("referringUrls")
    return {
        "url": url,
        "verdict": index.get("verdict") or mobile.get("verdict") or rich.get("verdict") or None,
        "coverage_state": index.get("coverageState"),
        "indexing_state": index.get("indexingState"),
        "robots_txt_state": index.get("robotsTxtState"),
        "page_fetch_state": index.get("pageFetchState"),
        "last_crawl_time": index.get("lastCrawlTime"),
        "crawled_as": index.get("crawledAs"),
        "google_canonical": google_canonical,
        "user_canonical": user_canonical,
        "canonical_match": (
            None if not google_canonical or not user_canonical else google_canonical == user_canonical
        ),
        "sitemaps": list(index.get("sitemap") or []),
        "referring_urls": len(referring) if isinstance(referring, list) else None,
        "rich_results": [
            item.get("richResultType")
            for item in (rich.get("detectedItems") or [])
            if isinstance(item, dict)
        ],
        "mobile_verdict": mobile.get("verdict"),
        "inspection_result_link": inspection.get("inspectionResultLink"),
        "captured_at": captured_at,
    }


def _fetch_inspection(
    db: DBSession,
    client: GscClient,
    *,
    property_row: GscProperty,
    site_url: str,
    url: str,
    fingerprint: str,
    day: date,
) -> dict[str, Any]:
    with source_lock("gsc", f"inspect:{site_url}:{url}", ttl_seconds=300) as acquired:
        if not acquired:
            raise GscIndexingUnavailable(f"URL inspection is locked for {url}")
        run = start_run(
            db,
            source="gsc",
            operation="url_inspection",
            params={"site_url": site_url, "url": url, "day": day.isoformat()},
            endpoint="urlInspection.index.inspect",
            property_ref=site_url,
        )
        try:
            result = client.inspect_url(site_url, url)
            export = _store(
                db,
                run=run,
                property_row=property_row,
                site_url=site_url,
                source_type="gsc_url_inspection",
                fingerprint=fingerprint,
                file_name=f"gsc-inspect:{site_url}:{url}",
                payload={"url": url, "inspectionResult": (result or {}).get("inspectionResult") or {}},
                search_type="urlInspection",
                dimensions=["url"],
                data_as_of=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
            )
            finish_run(db, run, rows=1)
            db.commit()
            return {"inspectionResult": (result or {}).get("inspectionResult") or {},
                    "captured_at": export.exported_at.isoformat()}
        except Exception as exc:
            code = exc.error_code if isinstance(exc, GscError) else type(exc).__name__
            fail_run(db, run, error=str(exc), error_code=code)
            db.commit()
            if isinstance(exc, GscIndexingUnavailable):
                raise
            raise GscIndexingUnavailable(f"URL inspection failed for {url}: {exc}") from exc


def get_top_pages_indexing(
    db: DBSession,
    *,
    site_url: str,
    range_key: str = "30d",
    client: GscClient | None = None,
    force: bool = False,
    limit: int = URL_LIMIT,
    today: date | None = None,
) -> dict[str, Any]:
    """Inspect up to 25 top pages from the same bounded window as Performance."""
    if range_key not in RANGES:
        raise ValueError(f"Unsupported range: {range_key}")
    property_row = _property(db, site_url)
    pacific_today = today or _pacific_today()
    start, end = range_dates(range_key, pacific_today)
    client = client or GscClient()
    cap = max(1, min(int(limit), URL_LIMIT))

    list_fp = request_fingerprint(
        "gsc",
        "indexing_top_pages",
        {"site_url": site_url, "range": range_key, "start": start.isoformat(),
         "end": end.isoformat(), "day": pacific_today.isoformat()},
    )
    export = _cached(db, list_fp, "gsc_indexing_top_pages")
    if export is not None and not force and export.raw_payload:
        urls = list((export.raw_payload or {}).get("urls") or [])
    else:
        run = start_run(
            db,
            source="gsc",
            operation="indexing_top_pages",
            params={"site_url": site_url, "range": range_key, "start": start.isoformat(), "end": end.isoformat()},
            endpoint="searchanalytics.query",
            property_ref=site_url,
        )
        try:
            result = client.query_range(
                site_url, start, end,
                dimensions=["page"], search_type="web", data_state="final",
                row_limit=cap, max_pages=1,
            )
            urls = [
                str(row["keys"][0])
                for row in (result.get("rows") or [])
                if row.get("keys")
            ][:cap]
            _store(
                db, run=run, property_row=property_row, site_url=site_url,
                source_type="gsc_indexing_top_pages", fingerprint=list_fp,
                file_name=f"gsc-index-pages:{site_url}:{range_key}",
                payload={"urls": urls, "start_date": start.isoformat(), "end_date": end.isoformat()},
                search_type="web", dimensions=["page"],
                data_as_of=datetime.combine(end, datetime.min.time(), tzinfo=UTC),
            )
            finish_run(db, run, rows=len(urls))
            db.commit()
        except Exception as exc:
            code = exc.error_code if isinstance(exc, GscError) else type(exc).__name__
            fail_run(db, run, error=str(exc), error_code=code)
            db.commit()
            raise GscIndexingUnavailable(f"Top-page lookup failed: {exc}") from exc

    rows: list[dict[str, Any]] = []
    cache_hits = 0
    for url in urls:
        fp = request_fingerprint(
            "gsc", "url_inspection", {"site_url": site_url, "url": url, "day": pacific_today.isoformat()}
        )
        cached = _cached(db, fp, "gsc_url_inspection")
        if cached is not None and not force:
            payload = cached.raw_payload or {}
            rows.append(_shape_inspection(url, payload, cached.exported_at.isoformat() if cached.exported_at else None))
            cache_hits += 1
        else:
            fresh = _fetch_inspection(
                db, client, property_row=property_row, site_url=site_url, url=url,
                fingerprint=fp, day=pacific_today,
            )
            rows.append(_shape_inspection(url, fresh, fresh["captured_at"]))

    by_coverage: dict[str, int] = {}
    by_verdict: dict[str, int] = {}
    for row in rows:
        state = row["coverage_state"] or "Unknown"
        verdict = row["verdict"] or "Unknown"
        by_coverage[state] = by_coverage.get(state, 0) + 1
        by_verdict[verdict] = by_verdict.get(verdict, 0) + 1

    return {
        "site_url": site_url,
        "range": range_key,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "rows": rows,
        "summary": {
            "inspected": len(rows),
            "cache_hits": cache_hits,
            "by_coverage_state": by_coverage,
            "by_verdict": by_verdict,
        },
        "is_estimate": False,
        "signal_family": "measured",
        "note": (
            "Per-URL index state from the official URL Inspection API. Google does not expose "
            "the aggregate Page Indexing UI report through its API; only inspected URLs are shown. "
            "Max 25 URLs per snapshot, cached append-only."
        ),
    }


def _shape_sitemap(entry: dict[str, Any]) -> dict[str, Any]:
    contents = []
    for item in entry.get("contents") or []:
        contents.append(
            {
                "type": item.get("type"),
                "submitted": _int_or_none(item.get("submitted")),
                "indexed": _int_or_none(item.get("indexed")),
            }
        )
    return {
        "path": entry.get("path"),
        "type": entry.get("type"),
        "is_sitemaps_index": entry.get("isSitemapsIndex"),
        "is_pending": entry.get("isPending"),
        "last_submitted": entry.get("lastSubmitted"),
        "last_downloaded": entry.get("lastDownloaded"),
        "warnings": _int_or_none(entry.get("warnings")),
        "errors": _int_or_none(entry.get("errors")),
        "contents": contents,
    }


def _sum_or_none(values: list[int | None]) -> int | None:
    """Keep unknown counts unknown; never coerce a missing value to zero."""
    if not values or any(value is None for value in values):
        return None
    return sum(value for value in values if value is not None)


def get_sitemaps(
    db: DBSession,
    *,
    site_url: str,
    client: GscClient | None = None,
    force: bool = False,
    today: date | None = None,
) -> dict[str, Any]:
    """Sitemap declarations and submitted/indexed counts from the official API."""
    property_row = _property(db, site_url)
    day = today or _pacific_today()
    client = client or GscClient()
    fingerprint = request_fingerprint("gsc", "sitemaps", {"site_url": site_url, "day": day.isoformat()})
    export = _cached(db, fingerprint, "gsc_sitemaps")

    if export is not None and not force and export.raw_payload:
        entries = list((export.raw_payload or {}).get("sitemaps") or [])
        cache_hit = True
        captured_at = export.exported_at.isoformat() if export.exported_at else None
    else:
        with source_lock("gsc", f"sitemaps:{site_url}", ttl_seconds=300) as acquired:
            if not acquired:
                raise GscIndexingUnavailable("Sitemap lookup is locked by another request")
            run = start_run(
                db, source="gsc", operation="sitemaps",
                params={"site_url": site_url, "day": day.isoformat()},
                endpoint="sitemaps.list", property_ref=site_url,
            )
            try:
                listed = client.list_sitemaps(site_url)
                declarations = list((listed or {}).get("sitemap") or [])[:SITEMAP_LIMIT]
                entries: list[dict[str, Any]] = []
                for declaration in declarations:
                    path = declaration.get("path")
                    if not path:
                        continue
                    detail = client.get_sitemap(site_url, path)
                    merged = {**declaration, **(detail or {})}
                    entries.append(_shape_sitemap(merged))
                export = _store(
                    db, run=run, property_row=property_row, site_url=site_url,
                    source_type="gsc_sitemaps", fingerprint=fingerprint,
                    file_name=f"gsc-sitemaps:{site_url}",
                    payload={"sitemaps": entries}, search_type="sitemaps", dimensions=["path"],
                    data_as_of=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
                )
                finish_run(db, run, rows=len(entries))
                db.commit()
                cache_hit = False
                captured_at = export.exported_at.isoformat() if export.exported_at else None
            except Exception as exc:
                code = exc.error_code if isinstance(exc, GscError) else type(exc).__name__
                fail_run(db, run, error=str(exc), error_code=code)
                db.commit()
                raise GscIndexingUnavailable(f"Sitemap lookup failed: {exc}") from exc

    submitted = _sum_or_none(
        [item["submitted"] for entry in entries for item in entry["contents"]]
    )
    indexed = _sum_or_none([item["indexed"] for entry in entries for item in entry["contents"]])
    return {
        "site_url": site_url,
        "sitemaps": entries,
        "summary": {
            "sitemap_count": len(entries),
            "submitted": submitted,
            "indexed": indexed,
            "cache_hit": cache_hit,
            "captured_at": captured_at,
        },
        "is_estimate": False,
        "signal_family": "measured",
        "note": (
            "Sitemap declarations from the official Sitemaps API. Submitted and indexed counts are "
            "reported by Google per sitemap and can include URL variants; they are not summed into "
            "performance metrics."
        ),
    }
