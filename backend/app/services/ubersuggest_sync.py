"""Ubersuggest orchestration: MCP reads and paid CSV uploads, estimate-only.

Repeat MCP calls for the same subject/day are skipped (the vendor does not
charge extra reports for them). CSV files are hashed and idempotent. Null
numbers stay null - a missing value is not a measured zero.
"""

import csv
import hashlib
import io
from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.external import ExternalExport
from app.models.ubersuggest import UbersuggestBacklink, UbersuggestKeyword, UbersuggestTopPage
from app.services.source_limits import source_lock
from app.services.source_runs import (
    canonical_json,
    fail_run,
    find_completed_run,
    finish_run,
    record_observation,
    record_quota,
    request_fingerprint,
    start_run,
)
from app.services.ubersuggest_client import (
    UbersuggestError,  # noqa: F401
    UbersuggestMcpClient,
)

DEDUPE_WINDOW = timedelta(hours=24)
REPORT_TOOL = {
    "keyword_ideas": "keyword_suggestions",
    "top_pages": "domain_top_pages",
    "backlinks": "backlinks",
    "domain_keywords": "domain_keywords",
}

# Exact headers are not published by NP Digital, so they are configured per
# report type here. An unrecognised header fails loudly: no silent coercion.
CSV_SPECS: dict[str, dict[str, str]] = {
    "keyword_ideas": {
        "Keyword": "keyword", "Volume": "volume", "Difficulty": "difficulty",
        "CPC": "cpc", "SEO Difficulty": "difficulty",
    },
    "top_pages": {
        "URL": "url", "Title": "title", "Est. Visits": "est_visits", "Backlinks": "backlinks",
    },
    "backlinks_overview": {
        "Backlink": "source_url", "DA": "domain_authority", "PA": "page_authority",
        "Spam Score": "spam_score", "Anchor": "anchor_text", "First Seen": "first_seen",
        "Last Seen": "last_seen",
    },
}

# Per-plan export caps; a short export is reported as incomplete, never silently
# treated as the whole dataset.
CSV_ROW_CAPS = {"keyword_ideas": 1000, "top_pages": 1000, "backlinks_overview": 5000}


class UbersuggestCsvError(ValueError):
    pass


def _guard(settings) -> bool:
    return settings.source_enabled("ubersuggest") and settings.source_approved("ubersuggest")


def _export(db, *, run_id, fingerprint, domain, report_type, rows, file_hash, capture_method, metadata=None):
    export = ExternalExport(
        source_type="ubersuggest_csv" if capture_method == "csv_upload" else "ubersuggest_mcp",
        domain=domain,
        file_name=f"ubersuggest:{report_type}:{domain}:{datetime.now(UTC).date().isoformat()}",
        file_hash=file_hash,
        exported_at=datetime.now(UTC),
        row_count=rows,
        status="api",
        provider="ubersuggest",
        provenance_source="ubersuggest",
        import_method="file" if capture_method == "csv_upload" else "api",
        capture_method=capture_method,
        request_fingerprint=fingerprint,
        data_as_of=datetime.now(UTC),
        is_estimate=True,
        signal_family="estimated",
        source_tool=report_type,
        completeness="snapshot",
        sync_metadata=metadata or {},
        sync_run_id=run_id,
    )
    db.add(export)
    db.flush()
    return export


def _int_or_none(value):
    text = str(value).strip().replace(",", "") if value is not None else ""
    return int(float(text)) if text not in ("", "N/A", "-") else None


def _float_or_none(value):
    text = str(value).strip().replace(",", "") if value is not None else ""
    return float(text) if text not in ("", "N/A", "-") else None


def _date_or_none(value):
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


def _provenance(**overrides):
    base = {
        "provenance_source": "ubersuggest",
        "import_method": "api",
        "capture_method": "mcp",
        "is_estimate": True,
        "signal_family": "estimated",
        "data_as_of": datetime.now(UTC),
    }
    base.update(overrides)
    return base


def _store_rows(db, *, report_type, domain, rows, export_id, run_id, fingerprint, lang, loc_id, source_tool):
    """Append-only insert of estimated rows; returns the count stored."""
    stored = 0
    for item in rows:
        common = dict(
            export_id=export_id, sync_run_id=run_id, domain=domain, lang=lang, loc_id=loc_id,
            observed_at=datetime.now(UTC), source_tool=source_tool,
            request_fingerprint=fingerprint, raw_payload=item, **_provenance(),
        )
        if report_type in {"keyword_ideas", "domain_keywords"}:
            keyword = item.get("keyword") or item.get("Keyword")
            if not keyword:
                continue
            db.add(UbersuggestKeyword(
                **common, keyword=str(keyword), scope="seed" if report_type == "keyword_ideas" else "domain",
                volume=_int_or_none(item.get("volume", item.get("Volume"))),
                difficulty=_float_or_none(item.get("difficulty", item.get("Difficulty"))),
                cpc=_float_or_none(item.get("cpc", item.get("CPC"))),
                position=_float_or_none(item.get("position", item.get("Position"))),
                est_visits=_float_or_none(item.get("est_visits", item.get("Est. Visits"))),
                ranking_url=item.get("ranking_url") or item.get("URL"),
            ))
            volume_raw = item.get("volume", item.get("Volume"))
            volume = _int_or_none(volume_raw) if volume_raw is not None and str(volume_raw).strip() else None
            if volume is not None:
                record_observation(
                    db, source="ubersuggest", subject_type="keyword", subject=str(keyword),
                    metric="ubersuggest.search_volume",
                    value=float(volume),
                    is_estimate=True, signal_family="estimated", lang=lang, loc_id=loc_id,
                    raw_payload={"volume_provider": "ubersuggest", "estimate_only": True},
                )
        elif report_type == "top_pages":
            url = item.get("url") or item.get("URL")
            if not url:
                continue
            db.add(UbersuggestTopPage(
                **common, url=str(url), title=item.get("title") or item.get("Title"),
                est_visits=_float_or_none(item.get("est_visits", item.get("Est. Visits"))),
                backlinks=_int_or_none(item.get("backlinks", item.get("Backlinks"))),
            ))
        elif report_type in {"backlinks", "backlinks_overview"}:
            source_url = item.get("source_url") or item.get("Backlink") or item.get("url_from")
            if not source_url:
                continue
            db.add(UbersuggestBacklink(
                **common, source_url=str(source_url), target_url=item.get("target_url") or item.get("url_to"),
                anchor_text=item.get("anchor_text") or item.get("Anchor"),
                domain_authority=_float_or_none(item.get("domain_authority", item.get("DA"))),
                page_authority=_float_or_none(item.get("page_authority", item.get("PA"))),
                spam_score=_float_or_none(item.get("spam_score", item.get("Spam Score"))),
                first_seen=_date_or_none(item.get("first_seen", item.get("First Seen"))),
                last_seen=_date_or_none(item.get("last_seen", item.get("Last Seen"))),
                link_type=item.get("link_type"),
            ))
        stored += 1
    return stored


def sync_mcp_report(
    db: DBSession,
    *,
    domain: str,
    report_type: str,
    day: date | None = None,
    lang: str = "en",
    loc_id: str = "2840",
    client=None,
) -> dict:
    """One allowlisted MCP tool call with same-day subject dedupe."""
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved", "domain": domain}
    tool = REPORT_TOOL.get(report_type)
    if tool is None:
        return {"skipped": "unknown_report", "report_type": report_type}
    day = day or datetime.now(UTC).date()
    params = {"domain": domain, "report_type": report_type, "day": day.isoformat(), "lang": lang, "loc_id": loc_id}
    recent = find_completed_run(db, source="ubersuggest", operation="mcp_report", params=params, max_age=DEDUPE_WINDOW)
    if recent is not None:
        return {"skipped": "already_synced", "domain": domain, "report_type": report_type}
    fingerprint = request_fingerprint("ubersuggest", "mcp_report", params)
    with source_lock("ubersuggest", f"report:{domain}:{report_type}:{day}", ttl_seconds=600) as acquired:
        if not acquired:
            return {"skipped": "locked", "domain": domain}
        run = start_run(
            db, source="ubersuggest", operation="mcp_report", params=params,
            endpoint=settings.ubersuggest_mcp_url or "mcp", property_ref=domain,
        )
        if client is None:
            from app.services.ubersuggest_oauth import ubersuggest_token_provider

            client = UbersuggestMcpClient(token_provider=ubersuggest_token_provider)
        try:
            result = client.call_tool(tool, {"domain": domain, "lang": lang, "loc_id": loc_id}, subject=domain)
            data = result["data"]
            rows = _extract_rows(data)
            file_hash = hashlib.sha256(f"{fingerprint}:{canonical_json(data)}".encode()).hexdigest()
            export = _export(
                db, run_id=run.id, fingerprint=fingerprint, domain=domain, report_type=report_type,
                rows=len(rows), file_hash=file_hash, capture_method="mcp",
                metadata={"tool": tool, "estimate_only": True},
            )
            stored = _store_rows(
                db, report_type=report_type, domain=domain, rows=rows, export_id=export.id,
                run_id=run.id, fingerprint=fingerprint, lang=lang, loc_id=loc_id, source_tool=tool,
            )
            record_quota(db, source="ubersuggest", scope="daily_report", window_start=datetime.combine(day, datetime.min.time(), tzinfo=UTC), requests=1)
            finish_run(db, run, rows=stored, metadata={"tool": tool})
            db.commit()
            return {"domain": domain, "report_type": report_type, "rows": stored, "tool": tool}
        except Exception as exc:
            fail_run(db, run, error=str(exc), error_code=getattr(exc, "error_code", type(exc).__name__))
            db.commit()
            raise


def import_csv(
    db: DBSession,
    *,
    domain: str,
    report_type: str,
    content: bytes,
    file_name: str = "export.csv",
    lang: str = "en",
    loc_id: str = "2840",
) -> dict:
    """Hash-idempotent import of a manually downloaded paid CSV export."""
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved"}
    spec = CSV_SPECS.get(report_type)
    if spec is None:
        raise UbersuggestCsvError(f"Unsupported report type: {report_type}")
    file_hash = hashlib.sha256(content).hexdigest()
    if db.query(ExternalExport).filter(ExternalExport.file_hash == file_hash).first() is not None:
        return {"skipped": "duplicate_hash", "file_hash": file_hash}
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    headers = set(reader.fieldnames or [])
    if not headers.issubset(set(spec)) or not headers:
        raise UbersuggestCsvError(
            f"Unexpected CSV headers for {report_type}: {sorted(headers)}. Update CSV_SPECS explicitly."
        )
    required = {"keyword_ideas": {"Keyword"}, "top_pages": {"URL"}, "backlinks_overview": {"Backlink"}}[report_type]
    if not required.issubset(headers):
        raise UbersuggestCsvError(f"Missing required column for {report_type}: {sorted(required - headers)}")

    rows = []
    for raw in reader:
        rows.append({spec[key]: value for key, value in raw.items() if key in spec and value != ""})
    cap = CSV_ROW_CAPS.get(report_type, len(rows))
    truncated = len(rows) >= cap
    fingerprint = request_fingerprint("ubersuggest", "csv_import", {"file_hash": file_hash, "report_type": report_type})
    run = start_run(
        db, source="ubersuggest", operation="csv_import", params={"file_hash": file_hash, "report_type": report_type},
        endpoint="upload", property_ref=domain,
    )
    export = _export(
        db, run_id=run.id, fingerprint=fingerprint, domain=domain, report_type=report_type,
        rows=len(rows), file_hash=file_hash, capture_method="csv_upload",
        metadata={"file_name": file_name, "declared_cap": cap, "truncated_candidate": truncated},
    )
    export.file_name = file_name
    stored = _store_rows(
        db, report_type=report_type, domain=domain, rows=rows, export_id=export.id,
        run_id=run.id, fingerprint=fingerprint, lang=lang, loc_id=loc_id, source_tool=report_type,
    )
    finish_run(db, run, rows=stored, metadata={"capture_method": "csv_upload", "truncated_candidate": truncated})
    db.commit()
    return {
        "imported": stored, "file_hash": file_hash, "declared_cap": cap,
        "warning": "Export may be truncated; load all pages then re-export before trusting counts." if truncated else None,
    }


def _extract_rows(data) -> list[dict]:
    if isinstance(data, list):
        return [row for row in data if isinstance(row, dict)]
    if isinstance(data, dict):
        for key in ("data", "results", "keywords", "backlinks", "pages", "suggestions"):
            value = data.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
    return []
