"""Ahrefs API v3 snapshots. All values are vendor estimates, never GSC/GA4 KPIs."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, Date, DateTime, Float, ForeignKey, Integer, String, Uuid

from app.database import Base
from app.models.external import ProvenanceMixin


def _now():
    return datetime.now(UTC)


class _AhrefsMixin(ProvenanceMixin):
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sync_run_id = Column(
        Uuid(as_uuid=True), ForeignKey("api_sync_runs.id", ondelete="SET NULL"), index=True
    )
    domain = Column(String(255), nullable=False, index=True)
    target = Column(String(500), nullable=False, index=True)
    country = Column(String(10))
    snapshot_date = Column(Date, nullable=False, index=True)
    units_cost = Column(Integer, nullable=False, default=0)
    mode = Column(String(30))


class AhrefsUsage(_AhrefsMixin, Base):
    __tablename__ = "ahrefs_api_usage"

    endpoint = Column(String(200), nullable=False, index=True)
    rows = Column(Integer, nullable=False, default=0)
    cache = Column(String(20))
    quota_remaining = Column(Integer)


class AhrefsRankSnapshot(_AhrefsMixin, Base):
    __tablename__ = "ahrefs_rank_snapshots"

    keyword = Column(String(500), nullable=False, index=True)
    device = Column(String(20), nullable=False, default="desktop")
    position = Column(Float)
    url = Column(String(1000))


class AhrefsRefDomain(_AhrefsMixin, Base):
    __tablename__ = "ahrefs_refdomains"

    ref_domain = Column(String(500), nullable=False, index=True)
    domain_rating = Column(Float)
    url_rating = Column(Float)
    first_seen = Column(Date)
    last_seen = Column(Date)
    is_spam = Column(String(20))
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)
