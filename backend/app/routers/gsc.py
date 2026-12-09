"""Admin-only Google Search Console configuration, sync and read endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DBSession

from app.celery_app import celery_app
from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models.external import ApiSyncRun
from app.models.gsc import GscProperty
from app.models.user import User
from app.services.audit import log_audit
from app.services.gsc_indexing import GscIndexingUnavailable, get_sitemaps, get_top_pages_indexing
from app.services.gsc_report import RANGES, GscReportUnavailable, get_gsc_report
from app.services.gsc_sync import ensure_properties, get_gsc_summary

router = APIRouter()


class GscSeedRequest(BaseModel):
    discover: bool = Field(default=False, description="Call sites.list to add exact property URLs")


class GscSyncRequest(BaseModel):
    site_url: str
    day: date
    provisional: bool = False
    search_type: str = "web"


def _property_dict(row: GscProperty, enabled: bool) -> dict:
    return {
        "site_url": row.site_url,
        "domain": row.domain,
        "enabled": row.enabled and enabled,
        "is_canonical": row.is_canonical,
        "last_finalized_day": row.last_finalized_day.isoformat() if row.last_finalized_day else None,
        "last_provisional_day": row.last_provisional_day.isoformat() if row.last_provisional_day else None,
        "last_success_at": row.last_success_at.isoformat() if row.last_success_at else None,
        "last_error": row.last_error,
    }


@router.get("/gsc/properties")
def list_properties(
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    enabled = get_settings().source_enabled("gsc")
    rows = db.query(GscProperty).order_by(GscProperty.site_url).all()
    return {"enabled": enabled, "properties": [_property_dict(row, enabled) for row in rows]}


@router.post("/gsc/properties/seed")
def seed_properties(
    body: GscSeedRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    rows = ensure_properties(db, discover=body.discover)
    log_audit(db, user=user, action="gsc.seed", route="/api/gsc/properties/seed", detail=f"count={len(rows)}")
    db.commit()
    enabled = get_settings().source_enabled("gsc")
    return {"seeded": len(rows), "properties": [_property_dict(row, enabled) for row in rows]}


@router.post("/gsc/sync", status_code=202)
def queue_sync(
    body: GscSyncRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    if not get_settings().source_enabled("gsc"):
        raise HTTPException(status_code=409, detail="GSC adapter is disabled by kill switch")
    row = db.query(GscProperty).filter(GscProperty.site_url == body.site_url).one_or_none()
    if row is None or not row.enabled:
        raise HTTPException(status_code=422, detail="Unknown or disabled GSC property; seed it first")
    result = celery_app.send_task(
        "gsc.daily_sync",
        args=[body.site_url, body.day.isoformat(), body.provisional, body.search_type],
    )
    log_audit(
        db,
        user=user,
        action="gsc.sync_queued",
        route="/api/gsc/sync",
        detail=f"{body.site_url} {body.day.isoformat()} provisional={body.provisional}",
    )
    db.commit()
    return {"queued": True, "task_id": result.id}


@router.get("/gsc/report/properties")
def report_properties(
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """Minimal property list for Reporting readers; no credentials or sync controls."""
    rows = (
        db.query(GscProperty)
        .filter(GscProperty.enabled.is_(True))
        .order_by(GscProperty.site_url)
        .all()
    )
    return {
        "enabled": get_settings().source_enabled("gsc"),
        "properties": [
            {"site_url": row.site_url, "domain": row.domain} for row in rows
        ],
    }


@router.get("/gsc/report")
def read_report(
    site_url: str,
    range_key: str = Query(default="30d", alias="range"),
    force: bool = False,
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """Bounded, measured reporting for a property. Any authenticated reader may view."""
    if range_key not in RANGES:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported range '{range_key}'; use one of {sorted(RANGES)}",
        )
    try:
        return get_gsc_report(db, site_url=site_url, range_key=range_key, force=force)
    except GscReportUnavailable as exc:
        status = 409 if "kill switch" in str(exc) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc


@router.get("/gsc/indexing/top-pages")
def read_indexing_top_pages(
    site_url: str,
    range_key: str = Query(default="30d", alias="range"),
    force: bool = False,
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """Per-URL index state for the top pages in the selected Performance window."""
    if range_key not in RANGES:
        raise HTTPException(status_code=422, detail=f"Unsupported range '{range_key}'")
    try:
        return get_top_pages_indexing(db, site_url=site_url, range_key=range_key, force=force)
    except GscIndexingUnavailable as exc:
        status = 409 if "kill switch" in str(exc) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc


@router.get("/gsc/indexing/sitemaps")
def read_indexing_sitemaps(
    site_url: str,
    force: bool = False,
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """Sitemap declarations and submitted/indexed counts."""
    try:
        return get_sitemaps(db, site_url=site_url, force=force)
    except GscIndexingUnavailable as exc:
        status = 409 if "kill switch" in str(exc) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc


@router.get("/gsc/summary")
def read_summary(
    site_url: str,
    day: date,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    return get_gsc_summary(db, site_url=site_url, day=day)


@router.get("/gsc/runs")
def list_runs(
    limit: int = 50,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    rows = (
        db.query(ApiSyncRun)
        .filter(ApiSyncRun.source == "gsc")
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
