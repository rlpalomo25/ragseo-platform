"""Admin-only Ahrefs API v3 status and task queue (approval-gated)."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from app.celery_app import celery_app
from app.config import get_settings
from app.database import get_db
from app.dependencies import require_admin
from app.models.ahrefs import AhrefsRankSnapshot, AhrefsUsage
from app.models.user import User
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
