"""Append-only AlsoAsked snapshots: PAA questions, answers and provenance.

AlsoAsked returns observed Google People Also Ask results. No volume or CPC is
provided, so those columns intentionally do not exist here.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)

from app.database import Base
from app.models.external import ProvenanceMixin


def _now():
    return datetime.now(UTC)


class _AlsoAskedMixin(ProvenanceMixin):
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sync_run_id = Column(
        Uuid(as_uuid=True), ForeignKey("api_sync_runs.id", ondelete="SET NULL"), index=True
    )


class AlsoAskedSearch(_AlsoAskedMixin, Base):
    __tablename__ = "alsoasked_searches"

    search_id = Column(String(64), nullable=False, unique=True, index=True)
    terms = Column(JSON, nullable=False)
    terms_key = Column(String(64), nullable=False, index=True)
    language = Column(String(20), nullable=False, default="en")
    region = Column(String(20), nullable=False, default="us")
    depth = Column(Integer, nullable=False, default=2)
    status = Column(String(30), nullable=False)
    cached = Column(Boolean)
    cached_at = Column(DateTime(timezone=True))
    credits_remaining = Column(Integer)
    question_count = Column(Integer, nullable=False, default=0)
    ai_overview_count = Column(Integer, nullable=False, default=0)
    requested_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    completed_at = Column(DateTime(timezone=True))
    checksum = Column(String(64), index=True)

    __table_args__ = (Index("ix_alsoasked_search_terms_key", "terms_key"),)


class AlsoAskedQuestion(_AlsoAskedMixin, Base):
    __tablename__ = "alsoasked_questions"

    search_id = Column(String(64), nullable=False, index=True)
    term = Column(Text, nullable=False, index=True)
    question = Column(Text, nullable=False)
    question_key = Column(String(64), nullable=False, unique=True, index=True)
    position = Column(JSON, nullable=False)
    level = Column(Integer, nullable=False, default=1)
    answer_excerpt = Column(Text)
    answer_href = Column(Text)
    answer_page_title = Column(Text)
    ai_overview = Column(Boolean, nullable=False, default=False)
    ai_overview_hrefs = Column(JSON)
    ai_overview_page_titles = Column(JSON)
    query_status = Column(String(30))
    language_fallback = Column(Boolean)
    region_fallback = Column(Boolean)
    observed_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    checksum = Column(String(64), index=True)

    __table_args__ = (Index("ix_alsoasked_question_search_term", "search_id", "term"),)
