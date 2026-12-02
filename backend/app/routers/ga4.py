"""Admin-only GA4 configuration, sync and read endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DBSession

from app.celery_app import celery_app
from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models.external import ApiSyncRun
from app.models.ga4 import Ga4Connection
from app.models.user import User
from app.services.audit import log_audit
from app.services.ga4_report import RANGES, Ga4ReportUnavailable, get_ga4_report
from app.services.ga4_sync import capture_realtime, ensure_connections, get_ga4_summary

router = APIRouter()


class Ga4SeedRequest(BaseModel):
    pass


class Ga4SyncRequest(BaseModel):
    property_id: str = Field(pattern=r"^\d+$")
    day: date
    provisional: bool = False


class Ga4RealtimeRequest(BaseModel):
    property_id: str = Field(pattern=r"^\d+$")


def _connection_dict(row: Ga4Connection, enabled: bool) -> dict:
    return {
        "property_id": row.property_id,
        "domain": row.domain,
        "enabled": row.enabled and enabled,
        "is_canonical": row.is_canonical,
        "time_zone": row.time_zone,
        "currency": row.currency,
        "last_success_at": row.last_success_at.isoformat() if row.last_success_at else None,
        "last_error": row.last_error,
    }


@router.get("/ga4/connections")
def list_connections(
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    enabled = get_settings().source_enabled("ga4")
    rows = db.query(Ga4Connection).order_by(Ga4Connection.property_id).all()
    return {"enabled": enabled, "connections": [_connection_dict(row, enabled) for row in rows]}


@router.post("/ga4/connections/seed")
def seed_connections(
    body: Ga4SeedRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    rows = ensure_connections(db)
    log_audit(
        db, user=user, action="ga4.seed", route="/api/ga4/connections/seed", detail=f"count={len(rows)}"
    )
    db.commit()
    enabled = get_settings().source_enabled("ga4")
    return {"seeded": len(rows), "connections": [_connection_dict(row, enabled) for row in rows]}


@router.post("/ga4/sync", status_code=202)
def queue_sync(
    body: Ga4SyncRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    if not get_settings().source_enabled("ga4"):
        raise HTTPException(status_code=409, detail="GA4 adapter is disabled by kill switch")
    row = (
        db.query(Ga4Connection).filter(Ga4Connection.property_id == body.property_id).one_or_none()
    )
    if row is None or not row.enabled:
        raise HTTPException(status_code=422, detail="Unknown or disabled GA4 property; seed it first")
    result = celery_app.send_task(
        "ga4.daily_sync",
        args=[body.property_id, body.day.isoformat(), body.provisional],
    )
    log_audit(
        db,
        user=user,
        action="ga4.sync_queued",
        route="/api/ga4/sync",
        detail=f"{body.property_id} {body.day.isoformat()} provisional={body.provisional}",
    )
    db.commit()
    return {"queued": True, "task_id": result.id}


@router.post("/ga4/realtime", status_code=202)
def queue_realtime(
    body: Ga4RealtimeRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    if not get_settings().source_enabled("ga4"):
        raise HTTPException(status_code=409, detail="GA4 adapter is disabled by kill switch")
    row = (
        db.query(Ga4Connection).filter(Ga4Connection.property_id == body.property_id).one_or_none()
    )
    if row is None or not row.enabled:
        raise HTTPException(status_code=422, detail="Unknown or disabled GA4 property; seed it first")
    result = celery_app.send_task("ga4.realtime_snapshot", args=[body.property_id])
    log_audit(
        db,
        user=user,
        action="ga4.realtime_queued",
        route="/api/ga4/realtime",
        detail=body.property_id,
    )
    db.commit()
    return {"queued": True, "task_id": result.id, "note": "Realtime data is never a historical KPI."}


@router.get("/ga4/summary")
def read_summary(
    property_id: str,
    day: date,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    if not property_id.isdigit():
        raise HTTPException(status_code=422, detail="property_id must be numeric")
    return get_ga4_summary(db, property_id=property_id, day=day)


@router.get("/ga4/runs")
def list_runs(
    limit: int = 50,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    rows = (
        db.query(ApiSyncRun)
        .filter(ApiSyncRun.source == "ga4")
        .order_by(ApiSyncRun.started_at.desc())
        .limit(min(max(limit, 1), 200))
        .all()
    )
    return {
        "runs": [
            {
                "id": str(row.id),
                "operation": row.operation,
                "status": row.status,
                "rows": row.rows,
                "error_code": row.error_code,
                "started_at": row.started_at.isoformat(),
                "finished_at": row.finished_at.isoformat() if row.finished_at else None,
            }
            for row in rows
        ]
    }


@router.get("/ga4/report/properties")
def report_properties(
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """Minimal property list for Reporting readers; no credentials or sync controls."""
    rows = (
        db.query(Ga4Connection)
        .filter(Ga4Connection.enabled.is_(True))
        .order_by(Ga4Connection.property_id)
        .all()
    )
    return {
        "enabled": get_settings().source_enabled("ga4"),
        "properties": [
            {
                "property_id": row.property_id,
                "domain": row.domain,
                "time_zone": row.time_zone,
            }
            for row in rows
        ],
    }


@router.get("/ga4/report")
def read_report(
    property_id: str,
    range_key: str = Query(default="30d", alias="range"),
    data_state: str = "final",
    force: bool = False,
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """Bounded, measured GA4 reporting. Any authenticated reader may view."""
    if not property_id.isdigit():
        raise HTTPException(status_code=422, detail="property_id must be numeric")
    if range_key not in RANGES:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported range '{range_key}'; use one of {sorted(RANGES)}",
        )
    if data_state not in ("final", "provisional"):
        raise HTTPException(status_code=422, detail="data_state must be final or provisional")
    try:
        return get_ga4_report(
            db,
            property_id=property_id,
            range_key=range_key,
            data_state=data_state,
            force=force,
        )
    except Ga4ReportUnavailable as exc:
        status = 409 if "kill switch" in str(exc) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc
