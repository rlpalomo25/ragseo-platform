"""Admin-only Settings API.

Reads derive source status from backend config and connection registries.
Writes are validated, audited and limited to explicit editable keys.
"""

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from app.database import get_db
from app.dependencies import require_admin
from app.models.user import User
from app.services.settings_service import (
    SECTIONS,
    SettingsValidationError,
    save_section,
    settings_document,
    source_status,
    system_status,
)

router = APIRouter()

Section = Literal["general", "reporting", "workflow", "accessibility"]


class SettingsUpdate(BaseModel):
    section: Section
    values: dict[str, Any]


@router.get("")
def read_settings(
    admin: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    return settings_document(db)


@router.patch("")
def update_settings(
    body: SettingsUpdate,
    admin: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    if body.section not in SECTIONS:
        raise HTTPException(status_code=422, detail=f"Unsupported section: {body.section}")
    try:
        values = save_section(db, section=body.section, values=body.values, admin=admin)
    except SettingsValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"section": body.section, "values": values}


@router.get("/sources")
def read_source_status(
    admin: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    return {"sources": source_status(db)}


@router.get("/system")
def read_system_status(
    admin: User = Depends(require_admin),
    db: DBSession = Depends(get_db),
):
    return system_status(db)
