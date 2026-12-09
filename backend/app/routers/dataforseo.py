"""DataForSEO keyword report (replaces Ubersuggest).

Reads come from the newest stored snapshot and are free; any signed-in user
may view them. Only an admin refresh calls the paid API.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models.user import User
from app.services import dataforseo_report
from app.services.audit import log_audit
from app.services.dataforseo_client import (
    DataForSeoApiError,
    DataForSeoBudgetExhausted,
    DataForSeoError,
    DataForSeoNotReady,
    readiness,
)

router = APIRouter()


@router.get("/dataforseo/report/status")
def report_status(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    """Kill-switch and credential state, without calling DataForSEO."""
    settings = get_settings()
    ready, reason = readiness(settings)
    snapshot = dataforseo_report.latest_snapshot(db)
    return {
        "enabled": settings.source_enabled("dataforseo"),
        "configured": bool(settings.dataforseo_login and settings.dataforseo_password),
        "ready": ready,
        "reason": reason,
        "domains": settings.dataforseo_domain_list,
        "keywords": settings.dataforseo_keyword_list,
        "location_code": settings.dataforseo_location_code,
        "language_code": settings.dataforseo_language_code,
        "ranked_limit": settings.dataforseo_ranked_limit,
        "max_cost_per_refresh": settings.dataforseo_max_cost_per_refresh,
        "latest_collected_at": dataforseo_report.serialize(snapshot)["collected_at"] if snapshot else None,
        "attribution": dataforseo_report.ATTRIBUTION,
        "estimate_note": dataforseo_report.ESTIMATE_NOTE,
    }


@router.get("/dataforseo/report")
def report(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    """Newest stored DataForSEO snapshot."""
    snapshot = dataforseo_report.latest(db)
    if snapshot is None:
        raise HTTPException(
            status_code=404,
            detail="No DataForSEO data has been pulled yet. An admin can run a refresh.",
        )
    return snapshot


@router.get("/dataforseo/report/history")
def report_history(
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    return {"snapshots": dataforseo_report.history(db, limit)}


@router.get("/dataforseo/keyword-history")
def keyword_history(
    keyword: str = Query(..., min_length=2, max_length=200),
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """One keyword's metrics across stored pulls (oldest first)."""
    return {"keyword": keyword, "points": dataforseo_report.keyword_history(db, keyword)}


@router.post("/dataforseo/report/refresh")
def refresh_report(user: User = Depends(require_admin), db: DBSession = Depends(get_db)):
    """Admin-only: call DataForSEO (spends money) and store a new snapshot."""
    try:
        snapshot = dataforseo_report.refresh(db, created_by=user.username)
    except DataForSeoNotReady as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except DataForSeoBudgetExhausted as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except DataForSeoApiError as exc:
        if exc.auth_failed:
            detail = (
                "DataForSEO rejected the credentials. Use the API login and API password "
                "from app.dataforseo.com/api-access."
            )
        elif exc.out_of_funds:
            detail = "The DataForSEO account balance is too low. Add funds and refresh again."
        else:
            detail = str(exc)
        raise HTTPException(status_code=502, detail=detail) from exc
    except DataForSeoError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    log_audit(
        db,
        user=user,
        action="dataforseo_refresh",
        route="/api/dataforseo/report/refresh",
        detail=f"{snapshot['summary']['keywords']} keywords, ${snapshot['cost_usd']:.4f}",
        status_code=200,
        commit=True,
    )
    return {**snapshot, "refreshed": True}
