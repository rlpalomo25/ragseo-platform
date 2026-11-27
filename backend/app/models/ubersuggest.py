"""Ubersuggest estimates from the official MCP server or paid CSV exports.

Every row is a vendor estimate. DA/PA/Spam Score are Moz-derived (per NP Digital
ToS §6.9) and must never be presented as measured GSC/GA4 KPIs.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, Date, DateTime, Float, ForeignKey, Integer, String, Uuid

from app.database import Base
from app.models.external import ProvenanceMixin


def _now():
    return datetime.now(UTC)


class _UbersuggestMixin(ProvenanceMixin):
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sync_run_id = Column(
        Uuid(as_uuid=True), ForeignKey("api_sync_runs.id", ondelete="SET NULL"), index=True
    )
    domain = Column(String(255), nullable=False, index=True)
    lang = Column(String(20))
    loc_id = Column(String(20))
    observed_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    source_tool = Column(String(50), index=True)


class UbersuggestKeyword(_UbersuggestMixin, Base):
    __tablename__ = "ubersuggest_keywords"

    keyword = Column(String(500), nullable=False, index=True)
    scope = Column(String(20), nullable=False, default="seed")  # seed | domain
    volume = Column(Integer)  # NULL stays NULL, never coerced to zero
    difficulty = Column(Float)
    cpc = Column(Float)
    position = Column(Float)
    est_visits = Column(Float)
    ranking_url = Column(String(1000))


class UbersuggestBacklink(_UbersuggestMixin, Base):
    __tablename__ = "ubersuggest_backlinks"

    source_url = Column(String(1000), nullable=False, index=True)
    target_url = Column(String(1000))
    anchor_text = Column(String(500))
    domain_authority = Column(Float)  # Moz DA
    page_authority = Column(Float)  # Moz PA
    spam_score = Column(Float)  # Moz Spam Score
    first_seen = Column(Date)
    last_seen = Column(Date)
    link_type = Column(String(20))
    metric_provider = Column(String(20), nullable=False, default="moz")


class UbersuggestTopPage(_UbersuggestMixin, Base):
    __tablename__ = "ubersuggest_top_pages"

    url = Column(String(1000), nullable=False, index=True)
    title = Column(String(500))
    est_visits = Column(Float)
    backlinks = Column(Integer)
