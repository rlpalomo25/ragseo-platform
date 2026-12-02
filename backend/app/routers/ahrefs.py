"""Ahrefs API v3: admin task queue plus a live reader report.

The stored-snapshot endpoints stay admin-only and approval-gated. The report
endpoints below are read-only and in-memory: any signed-in user may view the
latest parsed response, and only an admin can force a rebuild.
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from app.celery_app import celery_app
from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models.ahrefs import AhrefsRankSnapshot, AhrefsUsage
from app.models.user import User
from app.services import ahrefs_report
from app.services.ahrefs_client import (
    AhrefsApiError,
    AhrefsBudgetExhausted,
    AhrefsError,
    AhrefsNotReady,
)
from app.services.audit import log_audit

router = APIRouter()


class AhrefsQueueRequest(BaseModel):
    domain: str
    day: date | None = None


class AhrefsUsageRequest(BaseModel):
    pass


def _status() -> dict:
    settings = get_settings()
    return {
        "enabled": settings.source_enabled("ahrefs"),
        "approved": settings.source_approved("ahrefs"),
        "monthly_unit_cap": settings.ahrefs_monthly_unit_cap,
        "payg_enabled": settings.ahrefs_payg_enabled,
        "attribution": "Data by Ahrefs",
        "note": "DR/UR are official names; there is no numeric spam_score field.",
    }


@router.get("/ahrefs/status")
def status(user: User = Depends(require_admin)):
    return _status()


def _report_error(exc: Exception) -> HTTPException:
    if isinstance(exc, AhrefsNotReady):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, AhrefsBudgetExhausted):
        return HTTPException(status_code=429, detail=str(exc))
    if isinstance(exc, AhrefsApiError):
        if exc.status in (401, 403):
            return HTTPException(
                status_code=502,
                detail=(
                    "Ahrefs rejected the configured API key for data endpoints. "
                    "Use a key with API v3 data access."
                ),
            )
        return HTTPException(status_code=502, detail=str(exc))
    if isinstance(exc, AhrefsError):
        return HTTPException(status_code=502, detail=str(exc))
    return HTTPException(status_code=502, detail="The Ahrefs report could not be built.")


@router.get("/ahrefs/report/status")
def report_status(user: User = Depends(get_current_user)):
    """Kill-switch and credential state for the report, without calling Ahrefs."""
    settings = get_settings()
    return {
        "enabled": settings.source_enabled("ahrefs"),
        "configured": bool(settings.ahrefs_api_key),
        "approved": settings.source_approved("ahrefs"),
        "country": settings.ahrefs_country,
        "domains": settings.ahrefs_domain_list,
        "include_drive_keywords": settings.ahrefs_include_drive_keywords,
        "max_keywords": settings.ahrefs_max_keywords,
        "attribution": "Data by Ahrefs",
        "estimate_note": (
            "Ahrefs values are estimates. They are kept separate from measured GSC/GA4 KPIs."
        ),
    }


@router.get("/ahrefs/report")
def report(user: User = Depends(get_current_user)):
    """Live Ahrefs SERP and keyword metrics for the configured keyword set."""
    try:
        return ahrefs_report.build_report()
    except AhrefsError as exc:
        raise _report_error(exc) from exc


@router.post("/ahrefs/report/refresh")
def refresh_report(user: User = Depends(require_admin)):
    """Admin-only: bypass the short-lived report cache and reread Ahrefs."""
    try:
        return {**ahrefs_report.build_report(force=True), "refreshed": True}
    except AhrefsError as exc:
        raise _report_error(exc) from exc


@router.post("/ahrefs/rank", status_code=202)
def queue_rank(
    body: AhrefsQueueRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    state = _status()
    if not state["enabled"] or not state["approved"]:
        raise HTTPException(status_code=409, detail="Ahrefs is disabled or mirror approval is not recorded")
    result = celery_app.send_task(
        "ahrefs.rank_snapshot", args=[body.domain, body.day.isoformat() if body.day else None]
    )
    log_audit(db, user=user, action="ahrefs.rank_queued", route="/api/ahrefs/rank", detail=body.domain)
    db.commit()
    return {"queued": True, "task_id": result.id}


@router.post("/ahrefs/refdomains", status_code=202)
def queue_refdomains(
    body: AhrefsQueueRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    state = _status()
    if not state["enabled"] or not state["approved"]:
        raise HTTPException(status_code=409, detail="Ahrefs is disabled or mirror approval is not recorded")
    result = celery_app.send_task(
        "ahrefs.refdomains", args=[body.domain, body.day.isoformat() if body.day else None]
    )
    log_audit(db, user=user, action="ahrefs.refdomains_queued", route="/api/ahrefs/refdomains", detail=body.domain)
    db.commit()
    return {"queued": True, "task_id": result.id}


@router.post("/ahrefs/usage", status_code=202)
def queue_usage(
    body: AhrefsUsageRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    state = _status()
    if not state["enabled"] or not state["approved"]:
        raise HTTPException(status_code=409, detail="Ahrefs is disabled or mirror approval is not recorded")
    result = celery_app.send_task("ahrefs.usage_check")
    log_audit(db, user=user, action="ahrefs.usage_queued", route="/api/ahrefs/usage", detail="")
    db.commit()
    return {"queued": True, "task_id": result.id}


@router.get("/ahrefs/snapshots")
def list_snapshots(
    limit: int = 50,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    rows = (
        db.query(AhrefsRankSnapshot)
        .order_by(AhrefsRankSnapshot.snapshot_date.desc())
        .limit(min(max(limit, 1), 200))
        .all()
    )
    return {
        "attribution": "Data by Ahrefs",
        "snapshots": [
            {
                "domain": row.domain,
                "keyword": row.keyword,
                "position": row.position,
                "snapshot_date": row.snapshot_date.isoformat(),
                "is_estimate": row.is_estimate,
            }
            for row in rows
        ],
    }


@router.get("/ahrefs/usage-log")
def list_usage(
    limit: int = 50,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    rows = (
        db.query(AhrefsUsage)
        .order_by(AhrefsUsage.snapshot_date.desc())
        .limit(min(max(limit, 1), 200))
        .all()
    )
    return {
        "rows": [
            {
                "endpoint": row.endpoint,
                "units_cost": row.units_cost,
                "cache": row.cache,
                "snapshot_date": row.snapshot_date.isoformat(),
            }
            for row in rows
        ]
    }
