"""SERP reporting backed by a read-only Google Drive folder.

SERP exports are produced outside the platform and dropped into one shared
folder. The backend reads that folder with the existing server-side Google
credential; it never writes to Drive and never exposes file contents to the
browser beyond the parsed report. Reads are available to signed-in users and
cache invalidation is restricted to admins.
"""

import os

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.config import get_settings
from app.dependencies import get_current_user, require_admin
from app.models.user import User
from app.services.google_drive import DriveClient, DriveError
from app.services.serp_report import build_report, find_run, public_report

router = APIRouter()

FOLDER_URL = "https://drive.google.com/drive/folders/"


class SerpCollectRequest(BaseModel):
    """Keywords to hand to the external SERP data-collection webhook."""

    keywords: list[str]


def _normalise_keywords(raw: list[str] | None) -> list[str]:
    keywords: list[str] = []
    for item in raw or []:
        text = str(item).strip()
        if text and text not in keywords:
            keywords.append(text)
    return keywords


def _trigger_serp_webhook(url: str, keywords: list[str]) -> None:
    response = httpx.post(url, json={"keywords": keywords}, timeout=10.0)
    response.raise_for_status()


def _drive_error(exc: DriveError) -> HTTPException:
    text = str(exc)
    if "scope" in text.lower() or "credential" in text.lower():
        return HTTPException(status_code=409, detail=text)
    return HTTPException(status_code=502, detail=text)


def _require_enabled() -> None:
    settings = get_settings()
    if not settings.source_enabled("serp"):
        raise HTTPException(status_code=409, detail="SERP source is disabled by kill switch")


@router.get("/serp/status")
def serp_status(user: User = Depends(get_current_user)):
    """Configuration and kill-switch state without touching Drive."""
    settings = get_settings()
    folder_id = settings.serp_drive_folder_id
    credentials_path = settings.serp_credentials_path
    return {
        "enabled": settings.source_enabled("serp"),
        "configured": bool(credentials_path) and os.path.exists(credentials_path),
        "folder_id": folder_id,
        "folder_url": settings.serp_drive_folder_url
        or (f"{FOLDER_URL}{folder_id}" if folder_id else None),
    }


@router.get("/serp/report")
def serp_report(user: User = Depends(get_current_user)):
    """Normalised keyword runs, newest first, with a bounded summary payload."""
    _require_enabled()
    try:
        report = build_report()
    except DriveError as exc:
        raise _drive_error(exc) from exc
    return public_report(report)


@router.get("/serp/runs/{run_id}")
def serp_run(run_id: str, user: User = Depends(get_current_user)):
    """Full detail for one keyword run, read from the cached report."""
    _require_enabled()
    try:
        report = build_report()
    except DriveError as exc:
        raise _drive_error(exc) from exc
    run = find_run(report, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="SERP run not found")
    return run


@router.get("/serp/files")
def serp_files(user: User = Depends(get_current_user)):
    """List the Drive folder so the import surface can show what is available."""
    _require_enabled()
    try:
        client = DriveClient()
        folder_name = client.folder_name()
        files = client.list_folder()
    except DriveError as exc:
        raise _drive_error(exc) from exc
    settings = get_settings()
    return {
        "folder": {
            "id": client.folder_id,
            "name": folder_name,
            "url": settings.serp_drive_folder_url or f"{FOLDER_URL}{client.folder_id}",
        },
        "files": [
            {
                "id": item.id,
                "name": item.name,
                "path": item.path,
                "folder": item.folder,
                "mime_type": item.mime_type,
                "size": item.size,
                "modified_time": item.modified_time,
            }
            for item in files
        ],
    }


@router.post("/serp/refresh")
def serp_refresh(user: User = Depends(require_admin)):
    """Rebuild the parsed report from Drive, bypassing the in-process cache."""
    _require_enabled()
    try:
        report = build_report(force=True)
    except DriveError as exc:
        raise _drive_error(exc) from exc
    return {**public_report(report), "refreshed": True}


@router.post("/serp/collect")
def serp_collect(payload: SerpCollectRequest, user: User = Depends(require_admin)):
    """Dispatch the submitted keywords to the configured n8n SERP collection webhook."""
    keywords = _normalise_keywords(payload.keywords)
    if not keywords:
        raise HTTPException(status_code=422, detail="At least one keyword is required")
    settings = get_settings()
    try:
        _trigger_serp_webhook(settings.serp_webhook_url, keywords)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"SERP collection webhook failed: {exc}") from exc
    return {"delivered": True, "keywords": keywords}
