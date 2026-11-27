"""Admin-only Visby endpoints: CSV import, five-tool MCP summary, fusion read."""

from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from app.celery_app import celery_app
from app.config import get_settings
from app.database import get_db
from app.dependencies import require_admin
from app.models.user import User
from app.models.visby import VisbyObservation
from app.services.audit import log_audit
from app.services.visby_sync import VisbyEngineError, VisbyCsvError, fusion_rows, import_prompt_csv

router = APIRouter()


class SummaryRequest(BaseModel):
    domain: str
    project_id: str


def _status() -> dict:
    settings = get_settings()
    return {
        "enabled": settings.source_enabled("visby"),
        "approved": settings.source_approved("visby"),
        "mcp_configured": bool(settings.visby_mcp_url),
        "visibility_engines": settings.visby_visibility_engine_list,
        "tool_count": 5,
        "note": (
            "Official Prompt Visibility CSV + five sanctioned MCP tools. No REST API, "
            "no browser/2FA/CAPTCHA bypass. Sampled estimates are kept separate from GSC/GA4 facts."
        ),
    }


@router.get("/visby/status")
def status(user: User = Depends(require_admin)):
    return _status()


@router.post("/visby/summary", status_code=202)
def queue_summary(
    body: SummaryRequest,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    state = _status()
    if not (state["enabled"] and state["approved"] and state["mcp_configured"]):
        raise HTTPException(status_code=409, detail="Visby MCP is disabled or approval is not recorded")
    result = celery_app.send_task("visby.summary_sync", args=[body.domain, body.project_id])
    log_audit(db, user=user, action="visby.summary_queued", route="/api/visby/summary", detail=body.domain)
    db.commit()
    return {"queued": True, "task_id": result.id}


@router.post("/visby/csv")
async def upload_csv(
    domain: str = Form(...),
    project_id: str = Form(...),
    methodology_version: str = Form("unversioned"),
    file: UploadFile = File(...),
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    state = _status()
    if not (state["enabled"] and state["approved"]):
        raise HTTPException(status_code=409, detail="Visby is disabled or storage approval is not recorded")
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV exceeds the 20 MB upload limit")
    try:
        result = import_prompt_csv(
            db, domain=domain, project_id=project_id, content=content,
            methodology_version=methodology_version,
            file_name=file.filename or "prompt-visibility.csv",
        )
    except (VisbyCsvError, VisbyEngineError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    log_audit(db, user=user, action="visby.csv_imported", route="/api/visby/csv", detail=domain)
    db.commit()
    return result


@router.get("/visby/snapshots")
def list_snapshots(
    limit: int = 50,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    rows = (
        db.query(VisbyObservation)
        .order_by(VisbyObservation.observed_at.desc())
        .limit(min(max(limit, 1), 200))
        .all()
    )
    return {
        "note": "Sampled Visby estimates; never GSC impressions or GA4 sessions.",
        "snapshots": [
            {
                "project_id": row.project_id,
                "prompt_id": row.prompt_id,
                "engine": row.engine,
                "visibility_score": row.visibility_score,
                "answers_analyzed": row.answers_analyzed,
                "methodology_version": row.methodology_version,
                "source_kind": row.source_kind,
                "is_estimate": row.is_estimate,
                "observed_at": row.observed_at.isoformat(),
            }
            for row in rows
        ],
    }


@router.get("/visby/fusion/daily")
def fusion_daily(
    domain: str,
    day: date,
    user: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    return {
        "domain": domain,
        "day": day.isoformat(),
        "note": "Signals are side by side with provenance; they are never summed into one KPI.",
        "rows": fusion_rows(db, domain=domain, day=day),
    }
