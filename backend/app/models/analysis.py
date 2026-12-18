"""Analysis phase models: runs, keyword signals, and doctrine context."""

from datetime import datetime
from enum import Enum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, declarative_base, mapped_column, relationship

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

    # Analyst LLM output (Phase B — null when deterministic fallback used)
    analyst_summary: Mapped[str | None] = mapped_column(String, nullable=True)
    analyst_top_actions: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)

    # Relationship
    signals: Mapped[list["AnalysisKeywordSignal"]] = relationship("AnalysisKeywordSignal", cascade="all, delete-orphan")
    intel_pack_batches: Mapped[list["IntelPackBatch"]] = relationship(
        "IntelPackBatch", back_populates="run", cascade="all, delete-orphan"
    )
    strategic_directive_batches: Mapped[list["StrategicDirectiveBatch"]] = relationship(
        "StrategicDirectiveBatch", back_populates="run", cascade="all, delete-orphan"
    )
    execution_plan_batches: Mapped[list["ExecutionPlanBatch"]] = relationship(
        "ExecutionPlanBatch", back_populates="run", cascade="all, delete-orphan"
    )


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

    # DataForSEO (replaces Ubersuggest)
    dataforseo_volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dataforseo_difficulty: Mapped[float | None] = mapped_column(Float, nullable=True)
    dataforseo_cpc: Mapped[float | None] = mapped_column(Float, nullable=True)
    dataforseo_trend: Mapped[str | None] = mapped_column(String(50), nullable=True)
    dataforseo_provenance: Mapped[str | None] = mapped_column(String(255), nullable=True)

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

    # Analyst LLM output (Phase B — null when deterministic fallback used)
    analyst_recommendation: Mapped[str | None] = mapped_column(String, nullable=True)
    analyst_insight: Mapped[str | None] = mapped_column(String, nullable=True)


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


class IntelPackBatch(Base):
    """Validated Doc 300 batch generated from one analysis run."""

    __tablename__ = "intel_pack_batches"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False
    )
    batch_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    batch_priority: Mapped[str] = mapped_column(String(32), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(16), nullable=False)
    created_date: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    validation_errors: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    source_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    doctrine_provenance: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    run: Mapped["AnalysisRun"] = relationship("AnalysisRun", back_populates="intel_pack_batches")
    packs: Mapped[list["IntelPack"]] = relationship(
        "IntelPack", cascade="all, delete-orphan", order_by="IntelPack.priority_position"
    )


class IntelPack(Base):
    """One validated Intel Pack object from Doc 300."""

    __tablename__ = "intel_packs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    batch_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("intel_pack_batches.id", ondelete="CASCADE"), nullable=False
    )
    priority_position: Mapped[int] = mapped_column(Integer, nullable=False)
    intel_pack_id: Mapped[str] = mapped_column(String(96), unique=True, nullable=False)
    keyword: Mapped[str] = mapped_column(String(1024), nullable=False)
    keyword_type: Mapped[str] = mapped_column(String(32), nullable=False)
    win_vector: Mapped[str] = mapped_column(String, nullable=False)
    pillar_alignment: Mapped[str] = mapped_column(String, nullable=False)
    cluster_role: Mapped[str] = mapped_column(String(32), nullable=False)
    revenue_signal: Mapped[str] = mapped_column(String(16), nullable=False)
    revenue_justification: Mapped[str] = mapped_column(String, nullable=False)
    search_volume: Mapped[str] = mapped_column(String(64), nullable=False)
    volume_trend: Mapped[str] = mapped_column(String(16), nullable=False)
    competitive_gap: Mapped[str] = mapped_column(String, nullable=False)
    top_competitor: Mapped[str] = mapped_column(String(255), nullable=False)
    data_confidence: Mapped[str] = mapped_column(String(16), nullable=False)
    brand_deployment_recommendation: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    evidence_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    doctrine_provenance: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    created_date: Mapped[str] = mapped_column(String(10), nullable=False)


class RouterDecisionBatch(Base):
    """Validated Doc 306 routing decisions for an Intel Pack batch."""

    __tablename__ = "router_decision_batches"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False
    )
    intel_pack_batch_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("intel_pack_batches.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    validation_errors: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    doctrine_provenance: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    decisions: Mapped[list["RouterDecision"]] = relationship(
        "RouterDecision", cascade="all, delete-orphan", order_by="RouterDecision.priority_position"
    )
    strategic_directive_batches: Mapped[list["StrategicDirectiveBatch"]] = relationship(
        "StrategicDirectiveBatch", back_populates="router_batch", cascade="all, delete-orphan"
    )


class RouterDecision(Base):
    """One Doc 306 decision for one Intel Pack."""

    __tablename__ = "router_decisions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    batch_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("router_decision_batches.id", ondelete="CASCADE"), nullable=False
    )
    intel_pack_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("intel_packs.id", ondelete="CASCADE"), nullable=False
    )
    priority_position: Mapped[int] = mapped_column(Integer, nullable=False)
    keyword: Mapped[str] = mapped_column(String(1024), nullable=False)
    intent: Mapped[str] = mapped_column(String(64), nullable=False)
    # Prose fields (LLM writes sentences); varchar(64) rejected real output
    # and failed whole analysis runs. See migration 0036.
    buyer_state: Mapped[str] = mapped_column(Text, nullable=False)
    evaluation_state: Mapped[str] = mapped_column(Text, nullable=False)
    brand: Mapped[str] = mapped_column(String(64), nullable=False)
    page_type: Mapped[str] = mapped_column(String(64), nullable=False)
    deployment_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    deployment_reason: Mapped[str] = mapped_column(String, nullable=False)
    routing_signal_group: Mapped[str] = mapped_column(String(64), nullable=False)
    canonical_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    cannibalization_status: Mapped[str] = mapped_column(String(32), nullable=False)
    next_agent: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    reasoning: Mapped[str] = mapped_column(String, nullable=False)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StrategicDirectiveBatch(Base):
    """Validated Doc 304 directives generated from one Router Decision batch."""

    __tablename__ = "strategic_directive_batches"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False
    )
    router_decision_batch_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("router_decision_batches.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    validation_errors: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    doctrine_provenance: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    source_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    run: Mapped["AnalysisRun"] = relationship("AnalysisRun", back_populates="strategic_directive_batches")
    router_batch: Mapped["RouterDecisionBatch"] = relationship(
        "RouterDecisionBatch", back_populates="strategic_directive_batches"
    )
    directives: Mapped[list["StrategicDirective"]] = relationship(
        "StrategicDirective", cascade="all, delete-orphan", order_by="StrategicDirective.priority"
    )
    execution_plan_batches: Mapped[list["ExecutionPlanBatch"]] = relationship(
        "ExecutionPlanBatch", back_populates="directive_batch", cascade="all, delete-orphan"
    )


class StrategicDirective(Base):
    """One Doc 304 directive linked to one Router Decision."""

    __tablename__ = "strategic_directives"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    batch_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("strategic_directive_batches.id", ondelete="CASCADE"), nullable=False
    )
    router_decision_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("router_decisions.id", ondelete="CASCADE"), nullable=False
    )
    strategic_directive_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    keyword: Mapped[str] = mapped_column(String(1024), nullable=False)
    directive_type: Mapped[str] = mapped_column(String(32), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    business_objective: Mapped[str] = mapped_column(String, nullable=False)
    content_angle: Mapped[str] = mapped_column(String, nullable=False)
    target_audience: Mapped[str] = mapped_column(String, nullable=False)
    recommended_asset: Mapped[str] = mapped_column(String, nullable=False)
    evidence_requirements: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    prohibited_claims: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    handoff_agent: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ExecutionPlanBatch(Base):
    """Validated Doc 153 execution plans generated from one Strategic Directive batch."""

    __tablename__ = "execution_plan_batches"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False
    )
    strategic_directive_batch_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("strategic_directive_batches.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    validation_errors: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    doctrine_provenance: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    source_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    run: Mapped["AnalysisRun"] = relationship("AnalysisRun", back_populates="execution_plan_batches")
    directive_batch: Mapped["StrategicDirectiveBatch"] = relationship(
        "StrategicDirectiveBatch", back_populates="execution_plan_batches"
    )
    plans: Mapped[list["ExecutionPlanItem"]] = relationship(
        "ExecutionPlanItem", cascade="all, delete-orphan", order_by="ExecutionPlanItem.priority"
    )


class ExecutionPlanItem(Base):
    """One Doc 153 execution plan linked to one Strategic Directive."""

    __tablename__ = "execution_plans"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    batch_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("execution_plan_batches.id", ondelete="CASCADE"), nullable=False
    )
    strategic_directive_id: Mapped[str] = mapped_column(
        UUID(as_uuid=True), ForeignKey("strategic_directives.id", ondelete="CASCADE"), nullable=False
    )
    execution_plan_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    keyword: Mapped[str] = mapped_column(String(1024), nullable=False)
    plan_status: Mapped[str] = mapped_column(String(32), nullable=False)
    page_type: Mapped[str] = mapped_column(String(32), nullable=False)
    page_subtype: Mapped[str] = mapped_column(String(64), nullable=False)
    brand: Mapped[str] = mapped_column(String(64), nullable=False)
    brand_deployment_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    skeleton: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    full_plan_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    # Doc 153 Phase 2 (full plan, generated only from a skeleton_approved item).
    # Kept separate from the Phase 1 batch's validation_errors/doctrine_provenance
    # (source_snapshot/doctrine_provenance on ExecutionPlanBatch describe the
    # skeleton stage only) so a Phase 2 retry never overwrites Phase 1 history.
    full_plan_validation_errors: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    full_plan_doctrine_provenance: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    full_plan_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    human_approval_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    rejection_reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=[])
    # Page Map resolution (Doc 153 Step 0 / Step 0B). ``page_map_status`` is
    # one of matched / new_page / cannibalization_risk / review_required.
    canonical_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    page_map_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    page_map_match: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    page_map_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PageMapEntry(Base):
    """One canonical page in a client's Page Map (Doc 153 Step 0).

    Rows come from the real GSC page dimension (``SearchConsoleDim`` with
    ``dim_type='page'``) via :func:`app.services.analysis.page_map.sync_page_map`,
    or are curated manually through the API. The row records the build-queue
    status (live / next / queued / refresh / archived), the anchor keyword, the
    page type, its parent pillar, and what folds into it. Matching a directive
    keyword against this table is what resolves Doc 153 Step 0 (page selection)
    and Step 0B (existing content check).
    """

    __tablename__ = "page_map_entries"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    brand: Mapped[str | None] = mapped_column(String(64), nullable=True)
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    normalized_url: Mapped[str] = mapped_column(String(1024), nullable=False, index=True)
    url_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    title: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    anchor_keyword: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    normalized_keyword: Mapped[str | None] = mapped_column(String(1024), nullable=True, index=True)
    page_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    parent_pillar: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    # live / next / queued / refresh / archived
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="live")
    folds_in: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=[])
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="manual")
    provenance: Mapped[str | None] = mapped_column(String(255), nullable=True)
    evidence: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    clicks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    impressions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    position: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint("domain", "normalized_url", name="uq_page_map_domain_url"),
        Index("ix_page_map_domain_status", "domain", "status"),
    )


class AnalystResultCache(Base):
    """One Analyst LLM result per evidence fingerprint (cross-run reuse).

    The fingerprint hashes the keyword's full evidence dict plus domain,
    priority flag, build phase, domain context and producing model, so a
    hit means the exact same prompt inputs recur. Rows are upserted by the
    overseer after successful batches; misses take the normal LLM path.
    """

    __tablename__ = "analyst_result_cache"

    id: Mapped[str] = mapped_column(UUID(as_uuid=True), primary_key=True)
    cache_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    keyword: Mapped[str] = mapped_column(String(1024), nullable=False)
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    result: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
