"""AlsoAsked PAA endpoints: status, account, searches and questions."""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DBSession

from app.celery_app import celery_app
from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models.alsoasked import AlsoAskedQuestion, AlsoAskedSearch
from app.models.user import User
from app.services.alsoasked_sync import check_account
from app.services.audit import log_audit

router = APIRouter()


class AlsoAskedSearchRequest(BaseModel):
    terms: list[str] | None = Field(default=None, max_length=1000)
    keyword: str | None = None
    language: str | None = None
    region: str | None = None
    depth: int | None = None
    fresh: bool = False


def _status() -> dict:
    settings = get_settings()
    key = settings.alsoasked_api_key
    return {
        "enabled": settings.source_enabled("alsoasked"),
        "approved": settings.source_approved("alsoasked"),
        "configured": key.startswith(("aa-live-", "aa-sandbox-")),
        "sandbox": key.startswith("aa-sandbox-"),
        "language": settings.alsoasked_language,
        "region": settings.alsoasked_region,
        "depth": settings.alsoasked_depth,
        "note": (
            "Live Google People Also Ask questions, answers and AI Overview sources. "
            "AlsoAsked does not provide search volume or CPC; those values are never invented."
        ),
    }


def _summary(row: AlsoAskedSearch) -> dict:
    return {
        "id": str(row.id),
        "search_id": row.search_id,
        "terms": row.terms or [],
        "status": row.status,
        "language": row.language,
        "region": row.region,
        "depth": row.depth,
        "cached": row.cached,
        "cached_at": row.cached_at.isoformat() if row.cached_at else None,
        "credits_remaining": row.credits_remaining,
        "question_count": row.question_count,
        "ai_overview_count": row.ai_overview_count,
        "requested_at": row.requested_at.isoformat() if row.requested_at else None,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
    }


@router.get("/alsoasked/status")
def status(user: User = Depends(get_current_user)):
    return _status()


@router.get("/alsoasked/account")
def account(user: User = Depends(require_admin)):
    if not (_status()["enabled"] and _status()["approved"] and _status()["configured"]):
        raise HTTPException(status_code=409, detail="AlsoAsked is disabled, unapproved or unconfigured")
    return check_account()


@router.post("/alsoasked/search", status_code=202)
def queue_search(
    body: AlsoAskedSearchRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    if not (_status()["enabled"] and _status()["approved"]):
        raise HTTPException(
            status_code=409,
            detail="AlsoAsked is disabled or storage approval is not recorded",
        )

    terms = [str(term).strip() for term in (body.terms or []) if str(term).strip()]
    if body.keyword and body.keyword.strip():
        terms.append(body.keyword.strip())
    # Preserve order while removing exact duplicates.
    terms = list(dict.fromkeys(terms))
    if not terms:
        raise HTTPException(status_code=422, detail="Provide at least one search term")
    if len(terms) > 1000:
        raise HTTPException(status_code=422, detail="AlsoAsked accepts at most 1,000 terms per search")

    result = celery_app.send_task(
        "alsoasked.search",
        args=[terms, body.language, body.region, body.depth, body.fresh],
    )
    log_audit(
        db,
        user=user,
        action="alsoasked.search_queued",
        route="/api/alsoasked/search",
        detail=", ".join(terms)[:500],
    )
    db.commit()
    return {"queued": True, "task_id": result.id, "terms": terms}


@router.get("/alsoasked/searches")
def list_searches(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    query = db.query(AlsoAskedSearch).order_by(AlsoAskedSearch.requested_at.desc())
    total = query.count()
    rows = query.offset(offset).limit(limit).all()
    return {
        "searches": [_summary(row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/alsoasked/searches/{search_id}")
def get_search(
    search_id: str,
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    row = (
        db.query(AlsoAskedSearch)
        .filter(AlsoAskedSearch.search_id == search_id)
        .one_or_none()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="AlsoAsked search not found")
    questions = (
        db.query(AlsoAskedQuestion)
        .filter(AlsoAskedQuestion.search_id == search_id)
        .order_by(AlsoAskedQuestion.term.asc(), AlsoAskedQuestion.id.asc())
        .all()
    )
    questions.sort(key=lambda question: (question.term, question.position or []))
    return {
        **_summary(row),
        "questions": [
            {
                "id": str(question.id),
                "term": question.term,
                "question": question.question,
                "position": question.position or [],
                "level": question.level,
                "answer_excerpt": question.answer_excerpt,
                "answer_href": question.answer_href,
                "answer_page_title": question.answer_page_title,
                "ai_overview": bool(question.ai_overview),
                "ai_overview_hrefs": question.ai_overview_hrefs or [],
                "ai_overview_page_titles": question.ai_overview_page_titles or [],
            }
            for question in questions
        ],
    }
