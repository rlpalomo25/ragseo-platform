"""Admin-only Ubersuggest endpoints: official MCP queue + paid CSV upload."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from app.celery_app import celery_app
from app.config import get_settings
from app.database import get_db
from app.dependencies import require_admin
from app.models.ubersuggest import UbersuggestKeyword
from app.models.user import User
from app.services.audit import log_audit
from app.services.ubersuggest_sync import UbersuggestCsvError, import_csv

router = APIRouter()


class McpReportRequest(BaseModel):
    domain: str
    report_type: str
    lang: str = "en"
    loc_id: str = "2840"


def _status() -> dict:
    settings = get_settings()
    return {
        "enabled": settings.source_enabled("ubersuggest"),
        "approved": settings.source_approved("ubersuggest"),
        "mcp_configured": bool(settings.ubersuggest_mcp_url),
        "daily_searches": settings.ubersuggest_daily_searches,
        "monthly_credits": settings.ubersuggest_monthly_credits,
        "tool_count": 12,
        "note": (
            "Official MCP only. No REST API or internal endpoints; browser automation, "
            "CAPTCHA/2FA bypass and credential sharing are prohibited. All values are estimates."
        ),
    }


@router.get("/ubersuggest/status")
def status(user: User = Depends(require_admin)):
    return _status()


@router.post("/ubersuggest/report", status_code=202)
def queue_report(
    body: McpReportRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    state = _status()
    if not (state["enabled"] and state["approved"] and state["mcp_configured"]):
        raise HTTPException(status_code=409, detail="Ubersuggest MCP is disabled or approval is not recorded")
    result = celery_app.send_task(
        "ubersuggest.mcp_report",
        args=[body.domain, body.report_type, body.lang, body.loc_id],
    )
    log_audit(db, user=user, action="ubersuggest.report_queued", route="/api/ubersuggest/report", detail=body.domain)
    db.commit()
    return {"queued": True, "task_id": result.id}


@router.post("/ubersuggest/csv")
async def upload_csv(
    domain: str = Form(...),
    report_type: str = Form(...),
    lang: str = Form("en"),
    loc_id: str = Form("2840"),
    file: UploadFile = File(...),
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    state = _status()
    if not (state["enabled"] and state["approved"]):
        raise HTTPException(status_code=409, detail="Ubersuggest is disabled or approval is not recorded")
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV exceeds the 20 MB upload limit")
    try:
        result = import_csv(
            db, domain=domain, report_type=report_type, content=content,
            file_name=file.filename or "export.csv", lang=lang, loc_id=loc_id,
        )
    except UbersuggestCsvError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    log_audit(db, user=user, action="ubersuggest.csv_imported", route="/api/ubersuggest/csv", detail=domain)
    db.commit()
    return result


@router.get("/ubersuggest/keywords")
def list_keywords(
    limit: int = 50,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    rows = (
        db.query(UbersuggestKeyword)
        .order_by(UbersuggestKeyword.observed_at.desc())
        .limit(min(max(limit, 1), 200))
        .all()
    )
    return {
        "note": "Vendor estimates only; never a measured KPI.",
        "keywords": [
            {
                "keyword": row.keyword,
                "domain": row.domain,
                "volume": row.volume,
                "scope": row.scope,
                "lang": row.lang,
                "loc_id": row.loc_id,
                "is_estimate": row.is_estimate,
                "observed_at": row.observed_at.isoformat(),
            }
            for row in rows
        ],
    }
