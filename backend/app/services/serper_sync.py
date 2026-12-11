"""Serper query-intelligence orchestration and append-only persistence."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.serper import SerperResult, SerperSearch
from app.services.serper_client import SerperClient
from app.services.source_limits import allow_request, source_lock
from app.services.source_runs import (
    canonical_json,
    fail_run,
    finish_run,
    record_observation,
    start_run,
)

DEDUPE_WINDOW = timedelta(hours=24)


def _guard(settings) -> bool:
    return settings.source_enabled("serper") and settings.source_approved("serper")


def _checksum(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def _dedupe_key(query: str, language: str, region: str) -> str:
    return _checksum({"query": query, "language": language, "region": region})


def _result_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, item in enumerate(payload.get("peopleAlsoAsk") or [], start=1):
        question = str(item.get("question") or "").strip()
        if not question:
            continue
        rows.append(
            {
                "result_type": "people_also_ask",
                "question": question,
                "answer_excerpt": item.get("snippet"),
                "source_url": item.get("link"),
                "source_title": item.get("title"),
                "rank": index,
                "raw_payload": item,
            }
        )
    for index, item in enumerate(payload.get("relatedSearches") or [], start=1):
        query = str(item.get("query") or "").strip()
        if not query:
            continue
        rows.append(
            {
                "result_type": "related_search",
                "question": query,
                "answer_excerpt": None,
                "source_url": None,
                "source_title": None,
                "rank": index,
                "raw_payload": item,
            }
        )
    return rows


def run_search(
    db: DBSession,
    *,
    query: str,
    language: str | None = None,
    region: str | None = None,
    client: SerperClient | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    clean_query = str(query or "").strip()
    if not _guard(settings):
        return {"skipped": "not_approved", "query": clean_query}
    if not clean_query:
        return {"skipped": "no_query"}

    language = language or settings.serper_language
    region = region or settings.serper_region
    dedupe_key = _dedupe_key(clean_query, language, region)
    recent = (
        db.query(SerperSearch)
        .filter(
            SerperSearch.request_fingerprint == dedupe_key,
            SerperSearch.requested_at >= datetime.now(UTC) - DEDUPE_WINDOW,
        )
        .order_by(SerperSearch.requested_at.desc())
        .first()
    )
    if recent is not None:
        return {
            "skipped": "deduplicated",
            "search_id": str(recent.id),
            "result_count": recent.result_count,
        }

    with source_lock("serper", f"search:{dedupe_key}", ttl_seconds=900) as acquired:
        if not acquired:
            return {"skipped": "locked", "query": clean_query}
        if not allow_request(
            "serper",
            limit=settings.serper_rate_limit_per_minute,
            scope="search",
        ):
            return {"skipped": "rate_limited", "query": clean_query}
        params = {"query": clean_query, "language": language, "region": region}
        run = start_run(
            db,
            source="serper",
            operation="search",
            params=params,
            endpoint="/search",
            property_ref=clean_query[:500],
        )
        owns_client = client is None
        client = client or SerperClient(settings)
        try:
            payload = client.search(
                clean_query,
                language=language,
                region=region,
                num=settings.serper_result_count,
            )
            rows = _result_rows(payload)
            checksum = _checksum(payload)
            search = SerperSearch(
                query=clean_query,
                language=language,
                region=region,
                status="completed",
                requested_at=datetime.now(UTC),
                completed_at=datetime.now(UTC),
                result_count=len(rows),
                checksum=checksum,
                provenance_source="serper",
                import_method="api",
                capture_method="serper_api",
                request_fingerprint=dedupe_key,
                data_as_of=datetime.now(UTC),
                is_estimate=False,
                signal_family="measured",
                raw_payload=payload,
            )
            db.add(search)
            db.flush()
            for row in rows:
                db.add(
                    SerperResult(
                        search_id=search.id,
                        sync_run_id=run.id,
                        provenance_source="serper",
                        import_method="api",
                        capture_method="serper_api",
                        request_fingerprint=dedupe_key,
                        data_as_of=datetime.now(UTC),
                        is_estimate=False,
                        signal_family="measured",
                        **row,
                    )
                )
            record_observation(
                db,
                source="serper",
                subject_type="keyword",
                subject=clean_query,
                metric="serper.result_count",
                value=float(len(rows)),
                is_estimate=False,
                signal_family="measured",
                lang=language,
                loc_id=region,
                raw_payload={"search_id": str(search.id), "checksum": checksum},
            )
            finish_run(db, run, rows=len(rows), metadata={"checksum": checksum})
            db.commit()
            return {
                "search_id": str(search.id),
                "status": search.status,
                "query": clean_query,
                "result_count": len(rows),
                "checksum": checksum,
            }
        except Exception as exc:
            fail_run(db, run, error=str(exc), error_code=getattr(exc, "error_code", type(exc).__name__))
            db.commit()
            raise
        finally:
            if owns_client:
                client.close()
