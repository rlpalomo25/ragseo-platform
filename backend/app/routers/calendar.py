from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session as DBSession

from app.database import get_db
from app.dependencies import require_writer
from app.models.user import User
from app.schemas.calendar import (
    CalendarCreateJobResponse,
    CalendarEntryCreate,
    CalendarEntryResponse,
    CalendarEntryUpdate,
    CalendarListResponse,
)
from app.services import calendar as calendar_service
from app.services.audit import log_audit

router = APIRouter()


def _get_or_404(db: DBSession, entry_id: UUID):
    entry = calendar_service.get_entry(db, entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Calendar entry not found")
    return entry


@router.get("/calendar", response_model=CalendarListResponse)
def list_calendar_entries(
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    brand: str | None = None,
    status: str | None = None,
    content_type: str | None = None,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    entries = calendar_service.list_entries(
        db,
        date_from=from_date,
        date_to=to_date,
        brand=brand,
        status=status,
        content_type=content_type,
    )
    return CalendarListResponse(
        entries=[CalendarEntryResponse(**calendar_service.serialize_entry(db, e)) for e in entries]
    )


@router.post("/calendar", response_model=CalendarEntryResponse, status_code=201)
def create_calendar_entry(
    body: CalendarEntryCreate,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    try:
        entry = calendar_service.create_entry(db, created_by=user.id, data=body.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    log_audit(db, user=user, action="calendar.create", route="/api/calendar", detail=f"entry={entry.id}")
    db.commit()
    return CalendarEntryResponse(**calendar_service.serialize_entry(db, entry))


@router.get("/calendar/{entry_id}", response_model=CalendarEntryResponse)
def get_calendar_entry(
    entry_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    entry = _get_or_404(db, entry_id)
    return CalendarEntryResponse(**calendar_service.serialize_entry(db, entry))


@router.patch("/calendar/{entry_id}", response_model=CalendarEntryResponse)
def update_calendar_entry(
    entry_id: UUID,
    body: CalendarEntryUpdate,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    entry = _get_or_404(db, entry_id)
    try:
        entry = calendar_service.update_entry(db, entry, body.model_dump(exclude_unset=True))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    log_audit(
        db,
        user=user,
        action="calendar.update",
        route=f"/api/calendar/{entry_id}",
        detail=f"entry={entry.id} status={entry.status}",
    )
    db.commit()
    return CalendarEntryResponse(**calendar_service.serialize_entry(db, entry))


@router.post("/calendar/{entry_id}/create-job", response_model=CalendarCreateJobResponse)
def create_job_from_calendar_entry(
    entry_id: UUID,
    user: User = Depends(require_writer),
    db: DBSession = Depends(get_db),
):
    entry = _get_or_404(db, entry_id)
    try:
        job = calendar_service.create_job_from_entry(db, entry, user_id=user.id)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    log_audit(
        db,
        user=user,
        action="calendar.create_job",
        route=f"/api/calendar/{entry_id}/create-job",
        detail=f"entry={entry.id} job={job.id}",
    )
    db.commit()
    db.refresh(entry)
    return CalendarCreateJobResponse(
        entry=CalendarEntryResponse(**calendar_service.serialize_entry(db, entry)),
        job_id=str(job.id),
    )
