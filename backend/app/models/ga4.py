"""GA4 Data API registry, daily metrics and isolated realtime snapshots.

Legacy ``GA4Event`` rows produced by the CSV importer are untouched. Realtime
snapshots are deliberately kept out of ``metric_observations`` so they can
never be mistaken for historical KPIs.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
    false,
)

from app.database import Base
from app.models.external import ProvenanceMixin


def _now():
    return datetime.now(UTC)


class Ga4Connection(Base):
    __tablename__ = "ga4_connections"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    property_id = Column(String(50), nullable=False, unique=True, index=True)
    domain = Column(String(255), nullable=False, index=True)
    credential_ref = Column(String(255))
    enabled = Column(Boolean, nullable=False, default=False, server_default=false())
    is_canonical = Column(Boolean, nullable=False, default=False, server_default=false())
    time_zone = Column(String(64))
    currency = Column(String(10))
    last_success_at = Column(DateTime(timezone=True))
    last_error = Column(String(2000))
    # "metadata" is reserved on declarative classes.
    sync_metadata = Column("metadata", JSON)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)


class Ga4DailyMetric(ProvenanceMixin, Base):
    __tablename__ = "ga4_daily_metrics"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sync_run_id = Column(
        Uuid(as_uuid=True), ForeignKey("api_sync_runs.id", ondelete="SET NULL"), index=True
    )
    property_id = Column(
        Uuid(as_uuid=True), ForeignKey("ga4_connections.id", ondelete="SET NULL"), index=True
    )
    property_ref = Column(String(50), nullable=False, index=True)
    domain = Column(String(255), nullable=False, index=True)
    day = Column(Date, nullable=False, index=True)
    data_state = Column(String(20), nullable=False, default="final", server_default="final")
    is_provisional = Column(Boolean, nullable=False, default=False, server_default=false())
    sessions = Column(Integer, nullable=False, default=0)
    total_users = Column(Integer, nullable=False, default=0)
    screen_page_views = Column(Integer, nullable=False, default=0)
    event_count = Column(Integer, nullable=False, default=0)
    # Key events are recorded as an event metric, never auto-mapped to leads.
    key_events = Column(Integer, nullable=False, default=0)
    currency = Column(String(10))
    time_zone = Column(String(64))
    sampled = Column(Boolean, nullable=False, default=False, server_default=false())
    thresholded = Column(Boolean, nullable=False, default=False, server_default=false())
    has_other_row = Column(Boolean, nullable=False, default=False, server_default=false())
    row_count = Column(Integer, nullable=False, default=0)
    dimension_keys = Column(JSON)
    metric_keys = Column(JSON)
    quota_snapshot = Column(JSON)

    __table_args__ = (Index("ix_ga4_daily_property_day_state", "property_ref", "day", "data_state"),)


class Ga4RealtimeSnapshot(ProvenanceMixin, Base):
    __tablename__ = "ga4_realtime_snapshots"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sync_run_id = Column(
        Uuid(as_uuid=True), ForeignKey("api_sync_runs.id", ondelete="SET NULL"), index=True
    )
    property_id = Column(
        Uuid(as_uuid=True), ForeignKey("ga4_connections.id", ondelete="SET NULL"), index=True
    )
    property_ref = Column(String(50), nullable=False, index=True)
    domain = Column(String(255), nullable=False, index=True)
    captured_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    timespan = Column(String(20))
    active_users = Column(Integer, nullable=False, default=0)
    event_count = Column(Integer, nullable=False, default=0)
    sampled = Column(Boolean, nullable=False, default=False, server_default=false())
    thresholded = Column(Boolean, nullable=False, default=False, server_default=false())
    has_other_row = Column(Boolean, nullable=False, default=False, server_default=false())
    quota_snapshot = Column(JSON)
