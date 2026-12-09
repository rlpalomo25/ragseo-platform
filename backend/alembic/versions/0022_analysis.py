"""Analysis phase: data collection, keyword signals, and context storage.

Revision ID: 0022_analysis
Revises: 0021_visby_modules
Create Date: 2026-12-02
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0022_analysis"
down_revision = "0021_visby_modules"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # analysis_runs: one record per analysis run
    op.create_table(
        "analysis_runs",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="queued"),  # queued, running, completed, failed
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_by", sa.String(255), nullable=False),  # "admin" or "weekly_schedule"
        sa.Column("summary", sa.Text, nullable=True),  # human-readable summary: "X keywords analysed, Y high-revenue, Z flagged for review"
        sa.Column("error_message", sa.Text, nullable=True),  # if status == "failed"
        sa.Column("source_coverage", sa.JSON, nullable=False, server_default="{}"),  # {source: {status, period, count, note}}
        sa.Column("context_snapshot_id", Uuid(as_uuid=True), nullable=True),  # FK to analysis_context at the time of this run
        sa.Column("keyword_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("high_revenue_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("near_page1_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("requires_review_count", sa.Integer, nullable=False, server_default="0"),
        sa.Index("ix_analysis_runs_status", "status"),
        sa.Index("ix_analysis_runs_started_at", "started_at"),
    )

    # analysis_keyword_signals: one row per keyword per run, with all source data and scores
    op.create_table(
        "analysis_keyword_signals",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("run_id", Uuid(as_uuid=True), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("keyword", sa.String(1024), nullable=False),  # normalized: lowercase, trimmed
        sa.Column("domain", sa.String(255), nullable=False),  # e.g., "mastershield.com"
        sa.Column("brand", sa.String(50), nullable=False),  # e.g., "mastershield"
        # GSC (28d)
        sa.Column("gsc_clicks", sa.Integer, nullable=True),
        sa.Column("gsc_impressions", sa.Integer, nullable=True),
        sa.Column("gsc_ctr", sa.Float, nullable=True),
        sa.Column("gsc_position", sa.Float, nullable=True),
        sa.Column("gsc_pages", sa.JSON, nullable=True),  # list of ranking pages
        sa.Column("gsc_provenance", sa.String(255), nullable=True),  # e.g., "SearchConsoleDim (28 days)"
        # GA4 (7d)
        sa.Column("ga4_sessions", sa.Integer, nullable=True),
        sa.Column("ga4_conversions", sa.Integer, nullable=True),
        sa.Column("ga4_conversion_rate", sa.Float, nullable=True),
        sa.Column("ga4_landing_pages", sa.JSON, nullable=True),  # list of landing pages with conversion data
        sa.Column("ga4_provenance", sa.String(255), nullable=True),
        # SERP (Drive export)
        sa.Column("serp_page_type", sa.String(50), nullable=True),  # e.g., "product", "comparison"
        sa.Column("serp_ai_overview", sa.Boolean, nullable=True),  # true if AI Overview present
        sa.Column("serp_our_position", sa.Integer, nullable=True),  # our top ranking position in this SERP
        sa.Column("serp_top_competitor", sa.String(255), nullable=True),  # domain of #1 ranking result
        sa.Column("serp_content_gaps", sa.JSON, nullable=True),  # list of identified gaps
        sa.Column("serp_question_count", sa.Integer, nullable=True),  # number of questions in SERP
        sa.Column("serp_provenance", sa.String(255), nullable=True),
        # Ahrefs
        sa.Column("ahrefs_volume", sa.Integer, nullable=True),
        sa.Column("ahrefs_difficulty", sa.Float, nullable=True),
        sa.Column("ahrefs_traffic_potential", sa.Float, nullable=True),
        sa.Column("ahrefs_trend", sa.String(50), nullable=True),  # e.g., "growing"
        sa.Column("ahrefs_provenance", sa.String(255), nullable=True),
        # Ubersuggest
        sa.Column("ubersuggest_volume", sa.Integer, nullable=True),
        sa.Column("ubersuggest_difficulty", sa.Float, nullable=True),
        sa.Column("ubersuggest_trend", sa.String(50), nullable=True),
        sa.Column("ubersuggest_provenance", sa.String(255), nullable=True),
        # Visby (AI visibility)
        sa.Column("visby_ai_visibility", sa.Float, nullable=True),  # 0.0-1.0
        sa.Column("visby_citation_count", sa.Integer, nullable=True),
        sa.Column("visby_provenance", sa.String(255), nullable=True),
        # Leads & calls (7d)
        sa.Column("leads_count", sa.Integer, nullable=True),
        sa.Column("leads_provenance", sa.String(255), nullable=True),
        sa.Column("calls_count", sa.Integer, nullable=True),
        sa.Column("calls_provenance", sa.String(255), nullable=True),
        # Computed fields
        sa.Column("revenue_signal", sa.String(50), nullable=False),  # "high", "medium", "low", "conflicting"
        sa.Column("revenue_signal_reason", sa.Text, nullable=False),  # why we chose this signal (Doc 300 decision tree)
        sa.Column("data_confidence", sa.String(50), nullable=False),  # "high", "medium", "low"
        sa.Column("requires_human_review", sa.Boolean, nullable=False, server_default="false"),
        # Opportunity flags (comma-separated string for query flexibility)
        sa.Column("flags", sa.Text, nullable=True),  # "near_page_1,high_impressions_low_ctr,ai_overview_gap,competitor_cluster,content_gap,priority_keyword"
        # Ranking & metadata
        sa.Column("rank_score", sa.Float, nullable=False, server_default="0.0"),  # used for sorting in UI
        sa.Column("already_on_roster", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Index("ix_analysis_keyword_signals_run_id", "run_id"),
        sa.Index("ix_analysis_keyword_signals_keyword", "keyword"),
        sa.Index("ix_analysis_keyword_signals_domain", "domain"),
        sa.Index("ix_analysis_keyword_signals_brand", "brand"),
        sa.Index("ix_analysis_keyword_signals_revenue", "revenue_signal"),
        sa.Index("ix_analysis_keyword_signals_confidence", "data_confidence"),
        sa.Index("ix_analysis_keyword_signals_review", "requires_human_review"),
    )

    # analysis_context: current and historical doctrine context (roster, phase, priority)
    op.create_table(
        "analysis_context",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("is_current", sa.Boolean, nullable=False, server_default="true"),  # only one record per version is current
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),  # increments on each edit
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_by", sa.String(255), nullable=False),  # admin username
        # Active Roster: keywords already covered (from Doc 111)
        sa.Column("active_roster", sa.JSON, nullable=False, server_default="[]"),  # [{keyword, brand, status}]
        # Build Phase (Doc 111 §6)
        sa.Column("build_phase", sa.Integer, nullable=False, server_default="1"),  # 1, 2 or 3
        # Priority snapshot: keywords to prioritize this run
        sa.Column("priority_keywords", sa.JSON, nullable=False, server_default="[]"),  # [{keyword, reason, priority}]
        sa.Column("priority_notes", sa.Text, nullable=True),  # admin notes on current priorities
        sa.Index("ix_analysis_context_is_current", "is_current"),
        sa.Index("ix_analysis_context_updated_at", "updated_at"),
    )


def downgrade() -> None:
    op.drop_table("analysis_context")
    op.drop_table("analysis_keyword_signals")
    op.drop_table("analysis_runs")
