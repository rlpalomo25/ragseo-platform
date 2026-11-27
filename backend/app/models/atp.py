"""AnswerThePublic beta snapshots. Null volume/CPC is preserved, never zeroed."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Uuid

from app.database import Base
from app.models.external import ProvenanceMixin


def _now():
    return datetime.now(UTC)


class _AtpMixin(ProvenanceMixin):
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sync_run_id = Column(
        Uuid(as_uuid=True), ForeignKey("api_sync_runs.id", ondelete="SET NULL"), index=True
    )


class AtpWorkspace(_AtpMixin, Base):
    __tablename__ = "atp_workspaces"

    workspace_id = Column(String(100), nullable=False, unique=True, index=True)
    plan = Column(String(50))
    scopes = Column(JSON)
    quota = Column(JSON)
    checked_at = Column(DateTime(timezone=True), default=_now, nullable=False)


class AtpParentSearch(_AtpMixin, Base):
    __tablename__ = "atp_parent_searches"

    parent_search_id = Column(String(100), nullable=False, unique=True, index=True)
    keyword = Column(String(255), nullable=False, index=True)
    language = Column(String(20), nullable=False, default="en")
    region = Column(String(20), nullable=False, default="us")
    provider = Column(String(50))
    status = Column(String(30), nullable=False)
    requested_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    completed_at = Column(DateTime(timezone=True))
    dedupe_key = Column(String(500), nullable=False, index=True)


class AtpProviderSearch(_AtpMixin, Base):
    __tablename__ = "atp_provider_searches"

    parent_search_id = Column(String(100), nullable=False, index=True)
    provider_search_id = Column(String(100), nullable=False, index=True)
    provider = Column(String(50), index=True)
    status = Column(String(30))
    data_quality = Column(String(50))
    withheld_results_count = Column(Integer)
    collection_outcome = Column(String(50))


class AtpReportSnapshot(_AtpMixin, Base):
    __tablename__ = "atp_report_snapshots"

    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_search_id = Column(String(100), nullable=False, index=True)
    provider = Column(String(50), index=True)
    source_name = Column(String(50), index=True)
    page = Column(Integer, nullable=False, default=1)
    per_page = Column(Integer, nullable=False, default=100)
    row_count = Column(Integer, nullable=False, default=0)
    report_date = Column(Date)
    checksum = Column(String(64), index=True)


class KeywordIdea(_AtpMixin, Base):
    __tablename__ = "keyword_ideas"

    keyword = Column(String(500), nullable=False, index=True)
    intent = Column(String(50))
    sentiment = Column(String(50))
    source_bucket = Column(String(50))
    modifier = Column(String(100))
    lang = Column(String(20))
    loc_id = Column(String(20))


class KeywordIdeaObservation(_AtpMixin, Base):
    __tablename__ = "keyword_idea_observations"

    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    idea_id = Column(Uuid(as_uuid=True), ForeignKey("keyword_ideas.id", ondelete="CASCADE"), index=True)
    parent_search_id = Column(String(100), nullable=False, index=True)
    source_bucket = Column(String(50), index=True)
    search_volume = Column(Integer)  # NULL means unavailable, not zero
    cost_per_click = Column(Float)  # NULL means unavailable, not zero
    is_new = Column(Boolean)
    observed_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    checksum = Column(String(64), index=True)
