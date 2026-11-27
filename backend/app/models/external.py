"""External market data: GSC, AI-Overview, Ubersuggest, GA4, calls, leads.

All rows hang off an ``external_exports`` row that records which weekly export
file they came from (unique by file hash) so re-imports are idempotent and
every number keeps provenance (Doc 329/C17-style) for agent decisions.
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
    Text,
    UniqueConstraint,
    Uuid,
    false,
)

from app.database import Base
from app.models.gsc import GscDetailMixin


def _now():
    return datetime.now(UTC)


class ProvenanceMixin:
    """Columns shared by every externally-sourced observation row.

    ``provenance_source``/``import_method``/``capture_method`` answer where a
    number came from and how it arrived; ``request_fingerprint`` and
    ``data_as_of`` make a rerun idempotent and label its freshness;
    ``is_estimate`` and ``signal_family`` keep vendor estimates out of measured
    GSC/GA4 KPIs. The name is not simply ``source`` because call_tracking has a
    business-level ``source`` column (the referring channel of a phone call).
    """

    provenance_source = Column(
        "provenance_source", String(50), nullable=False, default="file", server_default="file"
    )
    import_method = Column(String(30), nullable=False, default="file", server_default="file")
    capture_method = Column(String(30), nullable=False, default="file", server_default="file")
    request_fingerprint = Column(String(64), index=True)
    data_as_of = Column(DateTime(timezone=True))
    is_estimate = Column(Boolean, nullable=False, default=False, server_default=false())
    signal_family = Column(String(30), nullable=False, default="measured", server_default="measured")
    raw_payload = Column(JSON)


class ExternalExport(Base):
    __tablename__ = "external_exports"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_type = Column(String(50), nullable=False, index=True)
    domain = Column(String(255), nullable=False, index=True)
    brand = Column(String(50), index=True)
    file_name = Column(String(500), nullable=False)
    file_hash = Column(String(64), nullable=False, unique=True)
    period_from = Column(DateTime(timezone=True))
    period_to = Column(DateTime(timezone=True))
    exported_at = Column(DateTime(timezone=True))
    row_count = Column(Integer, nullable=False, default=0)
    status = Column(String(20), nullable=False, default="imported")
    error = Column(Text)
    imported_at = Column(DateTime(timezone=True), default=_now)

    # API-sync provenance. The file-based importer keeps the defaults below, so
    # old CSV rows remain distinguishable from new API observations.
    provider = Column(String(50), index=True)
    provenance_source = Column(
        "provenance_source", String(50), nullable=False, default="file", server_default="file"
    )
    import_method = Column(String(30), nullable=False, default="file", server_default="file")
    capture_method = Column(String(30), nullable=False, default="file", server_default="file")
    request_fingerprint = Column(String(64), index=True)
    data_as_of = Column(DateTime(timezone=True))
    is_estimate = Column(Boolean, nullable=False, default=False, server_default=false())
    signal_family = Column(String(30), nullable=False, default="measured", server_default="measured")
    raw_payload = Column(JSON)
    source_tool = Column(String(50))
    tool_manifest_hash = Column(String(64))
    property_ref = Column(String(500))
    search_type = Column(String(30))
    data_state = Column(String(20))
    dimensions = Column(JSON)
    start_row = Column(Integer, nullable=False, default=0, server_default="0")
    rows_returned = Column(Integer, nullable=False, default=0, server_default="0")
    attempt = Column(Integer, nullable=False, default=1, server_default="1")
    quota_units = Column(Integer)
    completeness = Column(String(20))
    # "metadata" is reserved on declarative classes; keep the DB column name.
    sync_metadata = Column("metadata", JSON)
    sync_run_id = Column(
        Uuid(as_uuid=True), ForeignKey("api_sync_runs.id", ondelete="SET NULL"), index=True
    )


class SearchConsoleDim(ProvenanceMixin, GscDetailMixin, Base):
    """GSC top queries / pages / countries / devices / search appearance."""

    __tablename__ = "search_console_dims"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), nullable=False)
    dim_type = Column(String(20), nullable=False)
    key = Column(String(500), nullable=False)
    clicks = Column(Integer, nullable=False, default=0)
    impressions = Column(Integer, nullable=False, default=0)
    ctr = Column(Float)
    position = Column(Float)

    __table_args__ = (Index("ix_sc_dim_domain_type", "domain", "dim_type"),)


class SearchConsoleDaily(ProvenanceMixin, GscDetailMixin, Base):
    __tablename__ = "search_console_daily"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), nullable=False)
    day = Column(Date, nullable=False)
    clicks = Column(Integer, nullable=False, default=0)
    impressions = Column(Integer, nullable=False, default=0)
    ctr = Column(Float)
    position = Column(Float)


class AIOverviewImpressions(ProvenanceMixin, Base):
    __tablename__ = "ai_overview_impressions"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), nullable=False)
    dim_type = Column(String(20), nullable=False)
    key = Column(String(255))
    day = Column(Date)
    impressions = Column(Integer, nullable=False, default=0)


class KeywordEstimate(ProvenanceMixin, Base):
    """Ubersuggest KBT keyword tables."""

    __tablename__ = "keyword_estimates"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), nullable=False)
    keyword = Column(String(500), nullable=False)
    volume = Column(Integer)
    position = Column(Float)
    est_visits = Column(Integer)
    difficulty = Column(Float)
    cpc = Column(Float)
    ranking_url = Column(Text)

    __table_args__ = (Index("ix_kw_est_domain_kw", "domain", "keyword"),)


class Backlink(ProvenanceMixin, Base):
    __tablename__ = "backlinks"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), nullable=False)
    source_title = Column(Text)
    source_url = Column(Text)
    target_url = Column(Text)
    domain_authority = Column(Integer)
    page_authority = Column(Integer)
    spam_score = Column(Float)
    anchor_text = Column(Text)
    first_seen = Column(Date)
    last_seen = Column(Date)


class TopPage(ProvenanceMixin, Base):
    __tablename__ = "top_pages"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), nullable=False)
    url = Column(Text)
    title = Column(Text)
    est_visits = Column(Integer)
    backlinks = Column(Integer)


class CallTracking(ProvenanceMixin, Base):
    __tablename__ = "call_tracking"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), nullable=False)
    name = Column(String(255))
    customer_number = Column(String(50))
    source = Column(String(100))
    status = Column(String(50))
    search_query = Column(Text)
    referral = Column(Text)
    page = Column(Text)
    last_url = Column(Text)
    likelihood = Column(Float)
    message_body = Column(Text)
    duration_seconds = Column(Integer)
    ring_time_seconds = Column(Integer)
    call_date = Column(Date)


class LeadSummary(ProvenanceMixin, Base):
    __tablename__ = "lead_summaries"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), nullable=False)
    week_start = Column(Date)
    week_end = Column(Date)
    form_fills = Column(Integer, nullable=False, default=0)
    vapi_calls = Column(Integer, nullable=False, default=0)


class GA4Event(ProvenanceMixin, Base):
    __tablename__ = "ga4_events"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), nullable=False)
    event_name = Column(String(100), nullable=False)
    event_count = Column(Integer, nullable=False, default=0)
    total_users = Column(Integer, nullable=False, default=0)
    events_per_user = Column(Float)
    total_revenue = Column(Float, nullable=False, default=0.0)
    start_date = Column(Date)
    end_date = Column(Date)


class DomainReport(ProvenanceMixin, Base):
    """Ubersuggest PDF reports exported as markdown (traffic / backlink overviews)."""

    __tablename__ = "domain_reports"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), nullable=False)
    report_type = Column(String(20), nullable=False)
    source_file = Column(String(500))
    raw_text = Column(Text, nullable=False)


class DomainMetric(ProvenanceMixin, Base):
    """Key-value metrics mined from report markdown (DA, backlinks, ref domains, visits)."""

    __tablename__ = "domain_metrics"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), nullable=False, index=True)
    metric = Column(String(50), nullable=False)
    value = Column(Float)


class ApiSyncRun(Base):
    """One bounded vendor pull. Append-only: retries are new rows, never rewrites.

    ``params_hash`` plus ``request_fingerprint`` identify the *logical* request;
    the run ledger lets a restart resume without duplicating rows, and keeps a
    dated audit of units spent (Ahrefs) or quota consumed (Google).
    """

    __tablename__ = "api_sync_runs"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(50), nullable=False, index=True)
    operation = Column(String(100), nullable=False)
    endpoint = Column(String(255))
    params_hash = Column(String(64), nullable=False, index=True)
    request_fingerprint = Column(String(64), nullable=False, index=True)
    property_ref = Column(String(500))
    status = Column(String(20), nullable=False, default="running", server_default="running")
    rows = Column(Integer, nullable=False, default=0, server_default="0")
    units_cost = Column(Integer)
    error_code = Column(String(50))
    error = Column(Text)
    started_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    finished_at = Column(DateTime(timezone=True))
    # "metadata" is reserved on declarative classes; keep the DB column name.
    sync_metadata = Column("metadata", JSON)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    __table_args__ = (
        Index("ix_api_sync_runs_lookup", "source", "operation", "request_fingerprint"),
    )


class SourceConnection(Base):
    """A vendor property/account the platform is allowed to read.

    Credentials themselves are held as a reference path in the backend, never
    as a value in this table or in any API response.
    """

    __tablename__ = "source_connections"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(50), nullable=False)
    external_ref = Column(String(500), nullable=False)
    domain = Column(String(255))
    brand = Column(String(50))
    credential_ref = Column(String(255))
    enabled = Column(Boolean, nullable=False, default=False, server_default=false())
    last_success_at = Column(DateTime(timezone=True))
    last_error = Column(Text)
    quota_snapshot = Column(JSON)
    # "metadata" is reserved on declarative classes; keep the DB column name.
    sync_metadata = Column("metadata", JSON)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("source", "external_ref", name="uq_source_connection_ref"),
    )


class SourceQuotaLedger(Base):
    """Shared request/unit counters so several workers cannot overspend a vendor."""

    __tablename__ = "source_quota_ledger"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(50), nullable=False)
    connection_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("source_connections.id", ondelete="CASCADE"),
        index=True,
    )
    scope = Column(String(20), nullable=False)  # "minute" | "day" | "month"
    window_start = Column(DateTime(timezone=True), nullable=False)
    requests = Column(Integer, nullable=False, default=0, server_default="0")
    units_consumed = Column(Integer, nullable=False, default=0, server_default="0")
    units_remaining = Column(Integer)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("source", "connection_id", "scope", "window_start", name="uq_source_quota_window"),
    )


class MetricObservation(Base):
    """Append-only fact table with a stable dedupe key and an estimate flag.

    Measured GSC/GA4 facts and third-party estimates share the shape but never
    the ``signal_family`` or ``is_estimate`` values. The ``v_measured_metrics``
    and ``v_estimated_metrics`` views are the only curated read surfaces.
    """

    __tablename__ = "metric_observations"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(50), nullable=False, index=True)
    source_ref = Column(String(500))
    subject_type = Column(String(50), nullable=False)
    subject = Column(String(500), nullable=False)
    metric = Column(String(100), nullable=False)
    value = Column(Float)
    value_text = Column(Text)
    unit = Column(String(30))
    is_estimate = Column(Boolean, nullable=False, default=False, server_default=false())
    signal_family = Column(String(30), nullable=False, default="measured", server_default="measured")
    lang = Column(String(20))
    loc_id = Column(String(20))
    observed_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    data_as_of = Column(DateTime(timezone=True))
    fingerprint = Column(String(64), nullable=False, unique=True, index=True)
    raw_payload = Column(JSON)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    __table_args__ = (
        Index("ix_metric_obs_subject", "subject_type", "subject", "metric"),
    )
