from datetime import date
from uuid import UUID

from sqlalchemy.orm import Session as DBSession

from app.models.calendar import ContentCalendarEntry
from app.models.job import AgentJob
from app.models.learning import ContentPublication
from app.models.user import User
from app.schemas.calendar import CALENDAR_PRIORITIES, CALENDAR_STATUSES
from app.services.orchestrator import create_job


def _parse_uuid(value: str | None, label: str) -> UUID | None:
    if value is None:
        return None
    try:
        return UUID(value)
    except ValueError as e:
        raise ValueError(f"Invalid {label}") from e


def _validate_status(status: str | None) -> str | None:
    if status is None:
        return None
    if status not in CALENDAR_STATUSES:
        raise ValueError(f"Invalid status: {status}")
    return status


def _validate_priority(priority: str | None) -> str | None:
    if priority is None:
        return None
    if priority not in CALENDAR_PRIORITIES:
        raise ValueError(f"Invalid priority: {priority}")
    return priority


def get_entry(db: DBSession, entry_id: UUID) -> ContentCalendarEntry | None:
    return db.query(ContentCalendarEntry).filter(ContentCalendarEntry.id == entry_id).first()


def list_entries(
    db: DBSession,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    brand: str | None = None,
    status: str | None = None,
    content_type: str | None = None,
) -> list[ContentCalendarEntry]:
    query = db.query(ContentCalendarEntry)
    if date_from:
        query = query.filter(ContentCalendarEntry.planned_date >= date_from)
    if date_to:
        query = query.filter(ContentCalendarEntry.planned_date <= date_to)
    if brand:
        query = query.filter(ContentCalendarEntry.brand == brand)
    if status:
        query = query.filter(ContentCalendarEntry.status == status)
    if content_type:
        query = query.filter(ContentCalendarEntry.content_type == content_type)
    return (
        query.order_by(
            ContentCalendarEntry.planned_date.asc().nulls_last(),
            ContentCalendarEntry.created_at.desc(),
        )
        .limit(500)
        .all()
    )


def create_entry(db: DBSession, *, created_by: UUID, data: dict) -> ContentCalendarEntry:
    status = _validate_status(data.get("status") or "planned") or "planned"
    priority = _validate_priority(data.get("priority") or "normal") or "normal"
    owner_user_id = _parse_uuid(data.get("owner_user_id"), "owner_user_id")
    if owner_user_id:
        owner = db.query(User).filter(User.id == owner_user_id).first()
        if not owner:
            raise ValueError("Owner user not found")

    entry = ContentCalendarEntry(
        title=data["title"].strip(),
        brief=(data.get("brief") or "").strip() or None,
        brand=(data.get("brand") or "").strip() or None,
        content_type=(data.get("content_type") or "").strip() or None,
        target_keyword=(data.get("target_keyword") or "").strip() or None,
        planned_date=data.get("planned_date"),
        due_date=data.get("due_date"),
        status=status,
        priority=priority,
        owner_user_id=owner_user_id,
        created_by=created_by,
        notes=(data.get("notes") or "").strip() or None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def update_entry(db: DBSession, entry: ContentCalendarEntry, data: dict) -> ContentCalendarEntry:
    if "status" in data and data["status"] is not None:
        entry.status = _validate_status(data["status"]) or entry.status
    if "priority" in data and data["priority"] is not None:
        entry.priority = _validate_priority(data["priority"]) or entry.priority
    if "owner_user_id" in data:
        owner_user_id = _parse_uuid(data.get("owner_user_id"), "owner_user_id")
        if owner_user_id:
            owner = db.query(User).filter(User.id == owner_user_id).first()
            if not owner:
                raise ValueError("Owner user not found")
        entry.owner_user_id = owner_user_id

    for field in ["title", "brief", "brand", "content_type", "target_keyword", "notes"]:
        if field in data and data[field] is not None:
            value = data[field]
            if isinstance(value, str):
                value = value.strip() or None
            setattr(entry, field, value)
    for field in ["planned_date", "due_date"]:
        if field in data:
            setattr(entry, field, data[field])

    db.commit()
    db.refresh(entry)
    return entry


def create_job_from_entry(db: DBSession, entry: ContentCalendarEntry, *, user_id: UUID) -> AgentJob:
    if entry.job_id:
        existing = db.query(AgentJob).filter(AgentJob.id == entry.job_id).first()
        if existing and existing.status in ("running", "awaiting_approval"):
            raise ValueError("Calendar entry already has an active linked job")
    request_parts = [entry.title]
    if entry.brief:
        request_parts.append(entry.brief)
    if entry.target_keyword:
        request_parts.append(f"Target keyword: {entry.target_keyword}")
    if entry.notes:
        request_parts.append(f"Notes: {entry.notes}")
    request = "\n\n".join(request_parts).strip()

    job = create_job(
        db=db,
        created_by=user_id,
        request=request,
        title=entry.title,
        brand=entry.brand,
        content_type=entry.content_type,
    )
    entry.job_id = job.id
    entry.status = "in_progress"
    db.commit()
    db.refresh(entry)
    return job


def serialize_entry(db: DBSession, entry: ContentCalendarEntry) -> dict:
    owner = db.query(User).filter(User.id == entry.owner_user_id).first() if entry.owner_user_id else None
    job = db.query(AgentJob).filter(AgentJob.id == entry.job_id).first() if entry.job_id else None
    publication = (
        db.query(ContentPublication).filter(ContentPublication.id == entry.publication_id).first()
        if entry.publication_id
        else None
    )
    return {
        "id": str(entry.id),
        "title": entry.title,
        "brief": entry.brief,
        "brand": entry.brand,
        "content_type": entry.content_type,
        "target_keyword": entry.target_keyword,
        "planned_date": entry.planned_date.isoformat() if entry.planned_date else None,
        "due_date": entry.due_date.isoformat() if entry.due_date else None,
        "status": entry.status,
        "priority": entry.priority,
        "owner_user_id": str(entry.owner_user_id) if entry.owner_user_id else None,
        "owner_username": owner.username if owner else None,
        "created_by": str(entry.created_by) if entry.created_by else None,
        "job_id": str(entry.job_id) if entry.job_id else None,
        "job_status": job.status if job else None,
        "publication_id": str(entry.publication_id) if entry.publication_id else None,
        "publication_url": publication.publish_url if publication else None,
        "notes": entry.notes,
        "created_at": entry.created_at.isoformat() if entry.created_at else "",
        "updated_at": entry.updated_at.isoformat() if entry.updated_at else "",
    }
