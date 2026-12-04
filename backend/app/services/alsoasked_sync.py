"""AlsoAsked orchestration: dedupe, bounded polling and append-only questions."""

import hashlib
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.alsoasked import AlsoAskedQuestion, AlsoAskedSearch
from app.models.external import ExternalExport
from app.services.alsoasked_client import (
    COMPLETE_STATUSES,
    AlsoAskedClient,
)
from app.services.source_limits import source_lock
from app.services.source_runs import (
    canonical_json,
    fail_run,
    finish_run,
    record_observation,
    request_fingerprint,
    start_run,
)

DEDUPE_WINDOW = timedelta(hours=24)


def _guard(settings) -> bool:
    return settings.source_enabled("alsoasked") and settings.source_approved("alsoasked")


def _checksum(value) -> str:
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def _terms_key(terms: list[str], language: str, region: str, depth: int, fresh: bool) -> str:
    return _checksum(
        {
            "terms": terms,
            "language": language,
            "region": region,
            "depth": depth,
            "fresh": fresh,
        }
    )


def check_account(*, client: AlsoAskedClient | None = None) -> dict:
    """Read the live account and credits. No rows are written and no credits spent."""
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved"}
    owns_client = client is None
    client = client or AlsoAskedClient()
    try:
        return {"ok": True, "account": client.account()}
    except Exception as exc:  # the UI needs the vendor's reason
        return {
            "ok": False,
            "status": getattr(exc, "error_code", type(exc).__name__),
            "message": str(exc),
        }
    finally:
        if owns_client:
            client.close()


def run_search(
    db: DBSession,
    *,
    terms: list[str],
    language: str | None = None,
    region: str | None = None,
    depth: int | None = None,
    fresh: bool = False,
    client: AlsoAskedClient | None = None,
) -> dict:
    """Search one or more terms, poll, then persist the flat PAA results.

    Repeating the same terms/language/region/depth within 24 hours reuses the
    stored search unless ``fresh`` is true (which is billed by AlsoAsked).
    """
    settings = get_settings()
    if not _guard(settings):
        return {"skipped": "not_approved", "terms": terms}

    clean_terms = []
    seen: set[str] = set()
    for term in terms:
        text = str(term).strip()
        if not text or text in seen:
            continue
        seen.add(text)
        clean_terms.append(text)
    if not clean_terms:
        return {"skipped": "no_terms"}

    language = language or settings.alsoasked_language
    region = region or settings.alsoasked_region
    depth = depth if depth is not None else settings.alsoasked_depth
    if depth not in (1, 2, 3):
        depth = settings.alsoasked_depth

    terms_key = _terms_key(clean_terms, language, region, depth, fresh)
    if not fresh:
        recent = (
            db.query(AlsoAskedSearch)
            .filter(
                AlsoAskedSearch.terms_key == terms_key,
                AlsoAskedSearch.requested_at >= datetime.now(UTC) - DEDUPE_WINDOW,
            )
            .order_by(AlsoAskedSearch.requested_at.desc())
            .first()
        )
        if recent is not None:
            return {
                "skipped": "deduplicated",
                "search_id": recent.search_id,
                "question_count": recent.question_count,
            }

    with source_lock("alsoasked", f"search:{terms_key}", ttl_seconds=900) as acquired:
        if not acquired:
            return {"skipped": "locked", "terms": clean_terms}

        params = {
            "terms": clean_terms,
            "language": language,
            "region": region,
            "depth": depth,
            "fresh": fresh,
        }
        run = start_run(
            db,
            source="alsoasked",
            operation="search",
            params=params,
            endpoint="/search",
            property_ref=",".join(clean_terms)[:500],
        )
        owns_client = client is None
        client = client or AlsoAskedClient()
        try:
            created = client.search(
                clean_terms,
                language=language,
                region=region,
                depth=depth,
                fresh=fresh,
                is_async=True,
            )
            search_id = str(created.get("id") or "")
            if not search_id:
                raise RuntimeError("AlsoAsked search returned no id")

            if created.get("status") in COMPLETE_STATUSES:
                completed = client.get_search(search_id, results_format="flat")
            else:
                completed = client.poll_search(search_id, results_format="flat")

            checksum = _checksum(completed)

            # A repeated stored search can return the same vendor id. Replace
            # its snapshot rather than violating the unique search_id.
            existing = (
                db.query(AlsoAskedSearch)
                .filter(AlsoAskedSearch.search_id == search_id)
                .one_or_none()
            )
            if existing is not None:
                db.query(AlsoAskedQuestion).filter(
                    AlsoAskedQuestion.search_id == search_id
                ).delete(synchronize_session=False)
                db.delete(existing)
                db.flush()

            question_count, ai_overview_count = _store_questions(
                db, run_id=run.id, search_id=search_id, payload=completed, checksum=checksum
            )
            export = _export(
                db,
                run_id=run.id,
                search_id=search_id,
                checksum=checksum,
                terms=clean_terms,
                rows=question_count,
                payload=completed,
            )
            search = AlsoAskedSearch(
                search_id=search_id,
                terms=clean_terms,
                terms_key=terms_key,
                language=language,
                region=region,
                depth=depth,
                status=str(completed.get("status") or "unknown"),
                cached=completed.get("cached"),
                cached_at=_parse_dt(completed.get("cached_at")),
                credits_remaining=_int_or_none(completed.get("credits_remaining")),
                question_count=question_count,
                ai_overview_count=ai_overview_count,
                requested_at=datetime.now(UTC),
                completed_at=datetime.now(UTC),
                checksum=checksum,
                sync_run_id=run.id,
                provenance_source="alsoasked",
                import_method="api",
                capture_method="alsoasked_api_v1_1",
                request_fingerprint=request_fingerprint("alsoasked", "search", params),
                data_as_of=datetime.now(UTC),
                is_estimate=False,
                signal_family="measured",
                raw_payload=completed,
            )
            db.add(search)
            db.flush()

            # An export-backed row is the provenance anchor for every question.
            for question in db.query(AlsoAskedQuestion).filter(
                AlsoAskedQuestion.search_id == search_id
            ):
                question.raw_payload = {**dict(question.raw_payload or {}), "export_id": str(export.id)}

            for term in clean_terms:
                count = (
                    db.query(AlsoAskedQuestion)
                    .filter(
                        AlsoAskedQuestion.search_id == search_id,
                        AlsoAskedQuestion.term == term,
                    )
                    .count()
                )
                if count and len(term) <= 500:
                    record_observation(
                        db,
                        source="alsoasked",
                        subject_type="keyword",
                        subject=term,
                        metric="alsoasked.question_count",
                        value=float(count),
                        is_estimate=False,
                        signal_family="measured",
                        lang=language,
                        loc_id=region,
                        raw_payload={"search_id": search_id, "checksum": checksum},
                    )

            finish_run(db, run, rows=question_count, metadata={"checksum": checksum})
            db.commit()
            return {
                "search_id": search_id,
                "status": search.status,
                "terms": clean_terms,
                "question_count": question_count,
                "ai_overview_count": ai_overview_count,
                "checksum": checksum,
            }
        except Exception as exc:
            fail_run(db, run, error=str(exc), error_code=getattr(exc, "error_code", type(exc).__name__))
            db.commit()
            raise
        finally:
            if owns_client:
                client.close()


def _store_questions(
    db: DBSession,
    *,
    run_id,
    search_id: str,
    payload: dict,
    checksum: str,
) -> tuple[int, int]:
    count = 0
    ai_count = 0
    for query in payload.get("queries") or []:
        term = str(query.get("term") or "").strip()
        query_status = query.get("status")
        for result in query.get("results") or []:
            question = str(result.get("question") or "").strip()
            if not question or not term:
                continue
            position = result.get("position") or []
            key = hashlib.sha256(
                canonical_json(
                    {
                        "search_id": search_id,
                        "term": term,
                        "question": question,
                        "position": position,
                    }
                ).encode()
            ).hexdigest()
            existing = (
                db.query(AlsoAskedQuestion)
                .filter(AlsoAskedQuestion.question_key == key)
                .one_or_none()
            )
            if existing is not None:
                continue
            ai_overview = bool(result.get("ai_overview"))
            db.add(
                AlsoAskedQuestion(
                    search_id=search_id,
                    term=term,
                    question=question,
                    question_key=key,
                    position=position,
                    level=len(position) if isinstance(position, list) and position else 1,
                    answer_excerpt=result.get("answer_excerpt"),
                    answer_href=result.get("answer_href"),
                    answer_page_title=result.get("answer_page_title"),
                    ai_overview=ai_overview,
                    ai_overview_hrefs=result.get("ai_overview_hrefs"),
                    ai_overview_page_titles=result.get("ai_overview_page_titles"),
                    query_status=query_status,
                    language_fallback=query.get("language_fallback"),
                    region_fallback=query.get("region_fallback"),
                    observed_at=datetime.now(UTC),
                    checksum=checksum,
                    sync_run_id=run_id,
                    provenance_source="alsoasked",
                    import_method="api",
                    capture_method="alsoasked_api_v1_1",
                    is_estimate=False,
                    signal_family="measured",
                    raw_payload=result,
                )
            )
            count += 1
            if ai_overview:
                ai_count += 1
    db.flush()
    return count, ai_count


def _export(db: DBSession, *, run_id, search_id, checksum, terms, rows, payload) -> ExternalExport:
    day = datetime.now(UTC).date()
    export = ExternalExport(
        source_type="alsoasked_api",
        domain="alsoasked",
        file_name=f"alsoasked-api:{search_id}:{day.isoformat()}",
        file_hash=hashlib.sha256(
            f"alsoasked:{run_id}:{search_id}:{checksum}".encode()
        ).hexdigest(),
        period_from=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
        period_to=datetime.combine(day, datetime.min.time(), tzinfo=UTC),
        exported_at=datetime.now(UTC),
        row_count=rows,
        status="api",
        provider="alsoasked",
        provenance_source="alsoasked",
        import_method="api",
        capture_method="alsoasked_api_v1_1",
        request_fingerprint=request_fingerprint("alsoasked", "search", {"search_id": search_id}),
        data_as_of=datetime.now(UTC),
        is_estimate=False,
        signal_family="measured",
        source_tool="alsoasked-api-v1.1",
        completeness="snapshot",
        property_ref=",".join(terms)[:500],
        sync_metadata={
            "search_id": search_id,
            "checksum": checksum,
            "terms": terms,
            "cached": payload.get("cached"),
        },
        sync_run_id=run_id,
    )
    db.add(export)
    db.flush()
    return export


def _parse_dt(value) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    except ValueError:
        return None


def _int_or_none(value) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None
