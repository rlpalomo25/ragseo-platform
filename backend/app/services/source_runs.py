"""Append-only run ledger and idempotency helpers for external sources.

A vendor pull is a bounded, fingerprinted request. Starting a run, recording
observations and finishing/failing it are separate commits so a restart can
resume a page without overwriting rows that already landed.
"""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session as DBSession

from app.models.external import ApiSyncRun, MetricObservation, SourceQuotaLedger


def canonical_json(value: Any) -> str:
    """Stable JSON for hashing: key order and whitespace never change a fingerprint."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


def params_hash(params: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(params).encode("utf-8")).hexdigest()


def request_fingerprint(source: str, operation: str, params: dict[str, Any]) -> str:
    """One logical request, regardless of which worker or attempt performs it."""
    return hashlib.sha256(
        canonical_json({"source": source, "operation": operation, "params": params}).encode("utf-8")
    ).hexdigest()


def start_run(
    db: DBSession,
    *,
    source: str,
    operation: str,
    params: dict[str, Any],
    endpoint: str | None = None,
    property_ref: str | None = None,
    attempt: int = 1,
) -> ApiSyncRun:
    params_digest = params_hash(params)
    run = ApiSyncRun(
        source=source,
        operation=operation,
        endpoint=endpoint,
        params_hash=params_digest,
        request_fingerprint=request_fingerprint(source, operation, params),
        property_ref=property_ref,
        status="running",
        sync_metadata={"attempt": attempt},
    )
    db.add(run)
    db.flush()
    return run


def finish_run(
    db: DBSession,
    run: ApiSyncRun,
    *,
    rows: int = 0,
    units_cost: int | None = None,
    metadata: dict[str, Any] | None = None,
) -> ApiSyncRun:
    run.status = "success"
    run.rows = rows
    run.units_cost = units_cost
    run.finished_at = datetime.now(UTC)
    if metadata:
        merged = dict(run.sync_metadata or {})
        merged.update(metadata)
        run.sync_metadata = merged
    db.flush()
    return run


def fail_run(
    db: DBSession,
    run: ApiSyncRun,
    *,
    error: str,
    error_code: str | None = None,
    rows: int = 0,
    units_cost: int | None = None,
) -> ApiSyncRun:
    run.status = "failed"
    run.error = error[:2000]
    run.error_code = error_code
    run.rows = rows
    run.units_cost = units_cost
    run.finished_at = datetime.now(UTC)
    db.flush()
    return run


def find_completed_run(
    db: DBSession,
    *,
    source: str,
    operation: str,
    params: dict[str, Any],
    max_age: timedelta | None = None,
) -> ApiSyncRun | None:
    """A previous success for this exact request, optionally only recently."""
    fingerprint = request_fingerprint(source, operation, params)
    query = db.query(ApiSyncRun).filter(
        ApiSyncRun.source == source,
        ApiSyncRun.operation == operation,
        ApiSyncRun.request_fingerprint == fingerprint,
        ApiSyncRun.status == "success",
    )
    if max_age is not None:
        query = query.filter(ApiSyncRun.started_at >= datetime.now(UTC) - max_age)
    return query.order_by(ApiSyncRun.started_at.desc()).first()


def record_observation(
    db: DBSession,
    *,
    source: str,
    subject_type: str,
    subject: str,
    metric: str,
    value: float | None = None,
    value_text: str | None = None,
    unit: str | None = None,
    is_estimate: bool = False,
    signal_family: str | None = None,
    source_ref: str | None = None,
    lang: str | None = None,
    loc_id: str | None = None,
    data_as_of: datetime | None = None,
    raw_payload: dict[str, Any] | None = None,
) -> tuple[MetricObservation, bool]:
    """Insert one observation once. Returns ``(row, created)``.

    ``fingerprint`` is the dedupe key. Nothing is ever updated in place: a
    corrected read is a new observation with a new fingerprint, and the views
    ``v_measured_metrics`` / ``v_estimated_metrics`` expose the classification.
    """
    fingerprint = hashlib.sha256(
        canonical_json(
            {
                "source": source,
                "subject_type": subject_type,
                "subject": subject,
                "metric": metric,
                "lang": lang,
                "loc_id": loc_id,
                "data_as_of": data_as_of,
                "is_estimate": is_estimate,
            }
        ).encode("utf-8")
    ).hexdigest()
    existing = db.query(MetricObservation).filter(MetricObservation.fingerprint == fingerprint).first()
    if existing is not None:
        return existing, False

    row = MetricObservation(
        source=source,
        source_ref=source_ref,
        subject_type=subject_type,
        subject=subject,
        metric=metric,
        value=value,
        value_text=value_text,
        unit=unit,
        is_estimate=is_estimate,
        signal_family=signal_family or ("estimated" if is_estimate else "measured"),
        lang=lang,
        loc_id=loc_id,
        data_as_of=data_as_of,
        fingerprint=fingerprint,
        raw_payload=raw_payload,
    )
    db.add(row)
    db.flush()
    return row, True


def record_quota(
    db: DBSession,
    *,
    source: str,
    scope: str,
    window_start: datetime,
    requests: int = 1,
    units_consumed: int = 0,
    units_remaining: int | None = None,
    connection_id=None,
) -> SourceQuotaLedger:
    """Accumulate a vendor's consumption in a unique (source, window) row."""
    row = (
        db.query(SourceQuotaLedger)
        .filter(
            SourceQuotaLedger.source == source,
            SourceQuotaLedger.connection_id == connection_id,
            SourceQuotaLedger.scope == scope,
            SourceQuotaLedger.window_start == window_start,
        )
        .first()
    )
    if row is None:
        row = SourceQuotaLedger(
            source=source,
            connection_id=connection_id,
            scope=scope,
            window_start=window_start,
            requests=0,
            units_consumed=0,
        )
        db.add(row)
    row.requests += requests
    row.units_consumed += units_consumed
    row.units_remaining = units_remaining
    db.flush()
    return row
