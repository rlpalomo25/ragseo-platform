"""Admin-only AnswerThePublic beta endpoints (approval-gated)."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from app.celery_app import celery_app
from app.config import get_settings
from app.database import get_db
from app.dependencies import require_admin
from app.models.atp import AtpParentSearch, KeywordIdeaObservation
from app.models.user import User
from app.services.audit import log_audit

router = APIRouter()


class AtpSearchRequest(BaseModel):
    keyword: str
    language: str = "en"
    region: str = "us"
    provider: str = "gweb"


class AtpReportRequest(BaseModel):
    parent_search_id: str


def _status() -> dict:
    settings = get_settings()
    return {
        "enabled": settings.source_enabled("atp"),
        "approved": settings.source_approved("atp"),
        "workspace_id": settings.atp_workspace_id,
        "note": "Beta API: null volume/CPC is preserved; withheld rows are surfaced as warnings.",
    }


@router.get("/atp/status")
def status(user: User = Depends(require_admin)):
    return _status()


@router.post("/atp/workspace/check", status_code=202)
def queue_workspace_check(
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    if not (_status()["enabled"] and _status()["approved"]):
        raise HTTPException(status_code=409, detail="ATP is disabled or storage approval is not recorded")
    result = celery_app.send_task("atp.workspace_check")
    log_audit(db, user=user, action="atp.workspace_queued", route="/api/atp/workspace/check", detail="")
    db.commit()
    return {"queued": True, "task_id": result.id}


@router.post("/atp/search", status_code=202)
def queue_search(
    body: AtpSearchRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    if not (_status()["enabled"] and _status()["approved"]):
        raise HTTPException(status_code=409, detail="ATP is disabled or storage approval is not recorded")
    result = celery_app.send_task(
        "atp.search", args=[body.keyword, body.language, body.region, body.provider]
    )
    log_audit(db, user=user, action="atp.search_queued", route="/api/atp/search", detail=body.keyword)
    db.commit()
    return {"queued": True, "task_id": result.id}


@router.post("/atp/report", status_code=202)
def queue_report(
    body: AtpReportRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    if not (_status()["enabled"] and _status()["approved"]):
        raise HTTPException(status_code=409, detail="ATP is disabled or storage approval is not recorded")
    result = celery_app.send_task("atp.report", args=[body.parent_search_id])
    log_audit(db, user=user, action="atp.report_queued", route="/api/atp/report", detail=body.parent_search_id)
    db.commit()
    return {"queued": True, "task_id": result.id}


@router.get("/atp/searches")
def list_searches(
    limit: int = 50,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    rows = (
        db.query(AtpParentSearch)
        .order_by(AtpParentSearch.requested_at.desc())
        .limit(min(max(limit, 1), 200))
        .all()
    )
    return {
        "searches": [
            {
                "parent_search_id": row.parent_search_id,
                "keyword": row.keyword,
                "status": row.status,
                "requested_at": row.requested_at.isoformat(),
            }
            for row in rows
        ]
    }


@router.get("/atp/ideas")
def list_ideas(
    limit: int = 50,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    rows = (
        db.query(KeywordIdeaObservation)
        .order_by(KeywordIdeaObservation.observed_at.desc())
        .limit(min(max(limit, 1), 200))
        .all()
    )
    return {
        "note": "Volume and CPC may be null; null is never zero.",
        "ideas": [
            {
                "parent_search_id": row.parent_search_id,
                "search_volume": row.search_volume,
                "cost_per_click": row.cost_per_click,
                "is_estimate": row.is_estimate,
                "observed_at": row.observed_at.isoformat(),
            }
            for row in rows
        ],
    }
