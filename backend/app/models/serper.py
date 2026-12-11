"""Serper query-intelligence snapshots.

Serper returns live Google SERP evidence, not search volume. Questions and
related searches are therefore stored as measured observations with explicit
provider and retrieval provenance.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, Uuid

from app.database import Base
from app.models.external import ProvenanceMixin


def _now():
    return datetime.now(UTC)


class SerperSearch(ProvenanceMixin, Base):
    __tablename__ = "serper_searches"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sync_run_id = Column(Uuid(as_uuid=True), ForeignKey("api_sync_runs.id", ondelete="SET NULL"), index=True)
    query = Column(String(500), nullable=False, index=True)
    language = Column(String(20), nullable=False, default="en")
    region = Column(String(20), nullable=False, default="us")
    status = Column(String(30), nullable=False, default="completed")
    requested_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    completed_at = Column(DateTime(timezone=True))
    result_count = Column(Integer, nullable=False, default=0)
    checksum = Column(String(64), nullable=False, index=True)


class SerperResult(ProvenanceMixin, Base):
    __tablename__ = "serper_results"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sync_run_id = Column(Uuid(as_uuid=True), ForeignKey("api_sync_runs.id", ondelete="SET NULL"), index=True)
    search_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("serper_searches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    result_type = Column(String(30), nullable=False, index=True)
    question = Column(Text)
    answer_excerpt = Column(Text)
    source_url = Column(Text)
    source_title = Column(Text)
    rank = Column(Integer)
    observed_at = Column(DateTime(timezone=True), default=_now, nullable=False)
