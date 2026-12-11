"""Admin Serper query-intelligence API and reader report endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from app.celery_app import celery_app
from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models.serper import SerperResult, SerperSearch
from app.models.user import User
from app.services.audit import log_audit

router = APIRouter()


class SerperSearchRequest(BaseModel):
    query: str
    language: str | None = None
    region: str | None = None


def _status() -> dict:
    settings = get_settings()
    return {
        "enabled": settings.source_enabled("serper"),
        "approved": settings.source_approved("serper"),
        "configured": bool(settings.serper_api_key),
        "language": settings.serper_language,
        "region": settings.serper_region,
        "note": (
            "Live Google SERP evidence from Serper.dev. Questions and related "
            "searches are measured retrieval results; volume and CPC are never invented."
        ),
    }


def _summary(row: SerperSearch) -> dict:
    return {
        "id": str(row.id),
        "query": row.query,
        "language": row.language,
        "region": row.region,
        "status": row.status,
        "result_count": row.result_count,
        "requested_at": row.requested_at.isoformat() if row.requested_at else None,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
        "provider": "serper",
    }


@router.get("/serper/status")
def status(user: User = Depends(get_current_user)):
    return _status()


@router.post("/serper/search", status_code=202)
def queue_search(
    body: SerperSearchRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    query = body.query.strip()
    if not query:
        raise HTTPException(status_code=422, detail="Provide a search query")
    current = _status()
    if not (current["enabled"] and current["approved"] and current["configured"]):
        raise HTTPException(status_code=409, detail="Serper is disabled, unapproved, or unconfigured")
    result = celery_app.send_task(
        "serper.search",
        args=[query, body.language, body.region],
    )
    log_audit(
        db,
        user=user,
        action="serper.search_queued",
        route="/api/serper/search",
        detail=query[:500],
    )
    db.commit()
    return {"queued": True, "task_id": result.id, "query": query}


@router.get("/serper/searches")
def list_searches(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    query = db.query(SerperSearch).order_by(SerperSearch.requested_at.desc())
    total = query.count()
    rows = query.offset(offset).limit(limit).all()
    return {
        "searches": [_summary(row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/serper/searches/{search_id}")
def get_search(
    search_id: UUID,
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    row = db.query(SerperSearch).filter(SerperSearch.id == search_id).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Serper search not found")
    results = (
        db.query(SerperResult)
        .filter(SerperResult.search_id == search_id)
        .order_by(SerperResult.result_type.asc(), SerperResult.rank.asc(), SerperResult.id.asc())
        .all()
    )
    return {
        **_summary(row),
        "results": [
            {
                "id": str(result.id),
                "result_type": result.result_type,
                "question": result.question,
                "answer_excerpt": result.answer_excerpt,
                "source_url": result.source_url,
                "source_title": result.source_title,
                "rank": result.rank,
                "provider": "serper",
                "retrieved_at": result.data_as_of.isoformat() if result.data_as_of else None,
            }
            for result in results
        ],
    }
