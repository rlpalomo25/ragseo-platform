"""Editorial content calendar entries.

An entry is planning intent (what/when/for whom). Execution lives in AgentJob;
measured live content lives in ContentPublication. The calendar links them but
does not replace their state machines.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, Date, DateTime, ForeignKey, Index, String, Text, Uuid

from app.database import Base


def _now():
    return datetime.now(UTC)


class ContentCalendarEntry(Base):
    __tablename__ = "content_calendar_entries"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(500), nullable=False)
    brief = Column(Text)
    brand = Column(String(50), index=True)
    content_type = Column(String(100))
    target_keyword = Column(String(500))
    planned_date = Column(Date, index=True)
    due_date = Column(Date)
    status = Column(String(30), nullable=False, default="planned", index=True)
    priority = Column(String(20), nullable=False, default="normal")
    owner_user_id = Column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_by = Column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True)
    job_id = Column(Uuid(as_uuid=True), ForeignKey("agent_jobs.id", ondelete="SET NULL"), index=True)
    publication_id = Column(
        Uuid(as_uuid=True), ForeignKey("content_publications.id", ondelete="SET NULL"), index=True
    )
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), default=_now)
    updated_at = Column(DateTime(timezone=True), default=_now, onupdate=_now)

    __table_args__ = (Index("ix_calendar_planned_brand", "planned_date", "brand"),)
