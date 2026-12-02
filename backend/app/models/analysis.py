"""Analysis phase models: runs, keyword signals, and doctrine context."""

from datetime import datetime
from enum import Enum
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, declarative_base, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

Base = declarative_base()


class SourceStatus(str, Enum):
    """Status of a data source in an analysis run."""

    OK = "ok"
    EMPTY = "empty"
    DISABLED = "disabled"
    BLOCKED = "blocked"
    ERROR = "error"


class RevenueSignal(str, Enum):
    """Revenue signal assessment from Doc 300."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    CONFLICTING = "conflicting"


class DataConfidence(str, Enum):
    """Data confidence level from Doc 300."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class AnalysisRun(Base):
    """One analysis run: collects data, scores keywords, generates Intel Packs."""

    __tablename__ = "analysis_runs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued, running, completed, failed
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_by: Mapped[str] = mapped_column(String(255))  # "admin" or "weekly_schedule"
    summary: Mapped[str | None] = mapped_column(String, nullable=True)  # human-readable: "X keywords, Y high-revenue, Z flagged"
    error_message: Mapped[str | None] = mapped_column(String, nullable=True)
    source_coverage: Mapped[dict[str, Any]] = mapped_column(JSON, default={})  # {source: {status, period, count, note}}
    context_snapshot_id: Mapped[str | None] = mapped_column(UUID(as_uuid=True), nullable=True)  # FK to analysis_context

    # Cached counts for quick access
    keyword_count: Mapped[int] = mapped_column(Integer, default=0)
    high_revenue_count: Mapped[int] = mapped_column(Integer, default=0)
    near_page1_count: Mapped[int] = mapped_column(Integer, default=0)
    requires_review_count: Mapped[int] = mapped_column(Integer, default=0)

    # Relationship
    signals: Mapped[list["AnalysisKeywordSignal"]] = relationship("AnalysisKeywordSignal", cascade="all, delete-orphan")


class AnalysisKeywordSignal(Base):
    """One keyword's data and scores from one analysis run."""

    __tablename__ = "analysis_keyword_signals"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    run_id: Mapped[str] = mapped_column(UUID(as_uuid=True), ForeignKey("analysis_runs.id", ondelete="CASCADE"))
    keyword: Mapped[str] = mapped_column(String(1024))  # normalized: lowercase, trimmed
    domain: Mapped[str] = mapped_column(String(255))  # e.g., "mastershield.com"
    brand: Mapped[str] = mapped_column(String(50))  # e.g., "mastershield"

    # GSC (28 days)
    gsc_clicks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gsc_impressions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gsc_ctr: Mapped[float | None] = mapped_column(Float, nullable=True)
    gsc_position: Mapped[float | None] = mapped_column(Float, nullable=True)
    gsc_pages: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)  # list of ranking pages
    gsc_provenance: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # GA4 (7 days)
    ga4_sessions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ga4_conversions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ga4_conversion_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    ga4_landing_pages: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    ga4_provenance: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # SERP (Drive export)
    serp_page_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    serp_ai_overview: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    serp_our_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    serp_top_competitor: Mapped[str | None] = mapped_column(String(255), nullable=True)
    serp_content_gaps: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    serp_question_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    serp_provenance: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Ahrefs
    ahrefs_volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ahrefs_difficulty: Mapped[float | None] = mapped_column(Float, nullable=True)
    ahrefs_traffic_potential: Mapped[float | None] = mapped_column(Float, nullable=True)
    ahrefs_trend: Mapped[str | None] = mapped_column(String(50), nullable=True)
    ahrefs_provenance: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Ubersuggest
    ubersuggest_volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ubersuggest_difficulty: Mapped[float | None] = mapped_column(Float, nullable=True)
    ubersuggest_trend: Mapped[str | None] = mapped_column(String(50), nullable=True)
    ubersuggest_provenance: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Visby
    visby_ai_visibility: Mapped[float | None] = mapped_column(Float, nullable=True)
    visby_citation_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    visby_provenance: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Leads & calls (7d)
    leads_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    leads_provenance: Mapped[str | None] = mapped_column(String(255), nullable=True)
    calls_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    calls_provenance: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Computed
    revenue_signal: Mapped[str] = mapped_column(String(50))  # "high", "medium", "low", "conflicting"
    revenue_signal_reason: Mapped[str] = mapped_column(String)  # Doc 300 decision tree explanation
    data_confidence: Mapped[str] = mapped_column(String(50))  # "high", "medium", "low"
    requires_human_review: Mapped[bool] = mapped_column(Boolean, default=False)

    # Opportunity flags (comma-separated)
    flags: Mapped[str | None] = mapped_column(String, nullable=True)

    # Ranking & metadata
    rank_score: Mapped[float] = mapped_column(Float, default=0.0)
    already_on_roster: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AnalysisContext(Base):
    """Current and historical doctrine context for analysis runs."""

    __tablename__ = "analysis_context"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)  # only one per version is current
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by: Mapped[str] = mapped_column(String(255))  # admin username

    # Active Roster from Doc 111
    active_roster: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=[])  # [{keyword, brand, status}]

    # Build Phase from Doc 111 §6
    build_phase: Mapped[int] = mapped_column(Integer, default=1)  # 1, 2 or 3

    # Priority snapshot
    priority_keywords: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=[])  # [{keyword, reason, priority}]
    priority_notes: Mapped[str | None] = mapped_column(String, nullable=True)
