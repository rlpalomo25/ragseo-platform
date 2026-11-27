"""Shared provenance foundation for external SEO sources.

Revision ID: 0013_source_foundations
Revises: 0012_content_calendar
Create Date: 2026-11-26
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0013_source_foundations"
down_revision = "0012_content_calendar"
branch_labels = None
depends_on = None

DETAIL_TABLES = (
    "search_console_dims",
    "search_console_daily",
    "ai_overview_impressions",
    "keyword_estimates",
    "backlinks",
    "top_pages",
    "call_tracking",
    "lead_summaries",
    "ga4_events",
    "domain_reports",
    "domain_metrics",
)

PROVENANCE_COLUMNS = (
    "provenance_source",
    "import_method",
    "capture_method",
    "request_fingerprint",
    "data_as_of",
    "is_estimate",
    "signal_family",
    "raw_payload",
)

EXPORT_EXTRA_COLUMNS = (
    "provider",
    "source_tool",
    "tool_manifest_hash",
    "property_ref",
    "search_type",
    "data_state",
    "dimensions",
    "quota_units",
    "completeness",
    "metadata",
    "sync_run_id",
)


def _add_provenance(table: str) -> None:
    op.add_column(
        table, sa.Column("provenance_source", sa.String(50), nullable=False, server_default="file")
    )
    op.add_column(table, sa.Column("import_method", sa.String(30), nullable=False, server_default="file"))
    op.add_column(table, sa.Column("capture_method", sa.String(30), nullable=False, server_default="file"))
    op.add_column(table, sa.Column("request_fingerprint", sa.String(64), nullable=True))
    op.add_column(table, sa.Column("data_as_of", sa.DateTime(timezone=True), nullable=True))
    op.add_column(table, sa.Column("is_estimate", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column(
        table, sa.Column("signal_family", sa.String(30), nullable=False, server_default="measured")
    )
    op.add_column(table, sa.Column("raw_payload", sa.JSON(), nullable=True))
    op.create_index(f"ix_{table}_request_fingerprint", table, ["request_fingerprint"])


def _drop_provenance(table: str) -> None:
    op.drop_index(f"ix_{table}_request_fingerprint", table_name=table)
    for column in reversed(PROVENANCE_COLUMNS):
        op.drop_column(table, column)


def upgrade() -> None:
    # The ledger tables must exist before external_exports gains its sync_run_id FK.
    op.create_table(
        "api_sync_runs",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("operation", sa.String(100), nullable=False),
        sa.Column("endpoint", sa.String(255), nullable=True),
        sa.Column("params_hash", sa.String(64), nullable=False),
        sa.Column("request_fingerprint", sa.String(64), nullable=False),
        sa.Column("property_ref", sa.String(500), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="running"),
        sa.Column("rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("units_cost", sa.Integer(), nullable=True),
        sa.Column("error_code", sa.String(50), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_api_sync_runs_source", "api_sync_runs", ["source"])
    op.create_index("ix_api_sync_runs_params_hash", "api_sync_runs", ["params_hash"])
    op.create_index("ix_api_sync_runs_request_fingerprint", "api_sync_runs", ["request_fingerprint"])
    op.create_index(
        "ix_api_sync_runs_lookup", "api_sync_runs", ["source", "operation", "request_fingerprint"]
    )

    op.create_table(
        "source_connections",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("external_ref", sa.String(500), nullable=False),
        sa.Column("domain", sa.String(255), nullable=True),
        sa.Column("brand", sa.String(50), nullable=True),
        sa.Column("credential_ref", sa.String(255), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("quota_snapshot", sa.JSON(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("source", "external_ref", name="uq_source_connection_ref"),
    )

    op.create_table(
        "source_quota_ledger",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column(
            "connection_id",
            Uuid(as_uuid=True),
            sa.ForeignKey("source_connections.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("scope", sa.String(20), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("requests", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("units_consumed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("units_remaining", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint(
            "source", "connection_id", "scope", "window_start", name="uq_source_quota_window"
        ),
    )
    op.create_index("ix_source_quota_ledger_connection_id", "source_quota_ledger", ["connection_id"])

    op.create_table(
        "metric_observations",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("source_ref", sa.String(500), nullable=True),
        sa.Column("subject_type", sa.String(50), nullable=False),
        sa.Column("subject", sa.String(500), nullable=False),
        sa.Column("metric", sa.String(100), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column("unit", sa.String(30), nullable=True),
        sa.Column("is_estimate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("signal_family", sa.String(30), nullable=False, server_default="measured"),
        sa.Column("lang", sa.String(20), nullable=True),
        sa.Column("loc_id", sa.String(20), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("data_as_of", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_metric_observations_source", "metric_observations", ["source"])
    op.create_index("ix_metric_observations_fingerprint", "metric_observations", ["fingerprint"], unique=True)
    op.create_index("ix_metric_obs_subject", "metric_observations", ["subject_type", "subject", "metric"])

    # File-based rows keep their old meaning via the defaults above; API rows
    # set the provenance explicitly on insert.
    for table in DETAIL_TABLES:
        _add_provenance(table)

    op.add_column("external_exports", sa.Column("provider", sa.String(50), nullable=True))
    op.add_column(
        "external_exports",
        sa.Column("provenance_source", sa.String(50), nullable=False, server_default="file"),
    )
    op.add_column(
        "external_exports", sa.Column("import_method", sa.String(30), nullable=False, server_default="file")
    )
    op.add_column(
        "external_exports", sa.Column("capture_method", sa.String(30), nullable=False, server_default="file")
    )
    op.add_column("external_exports", sa.Column("request_fingerprint", sa.String(64), nullable=True))
    op.add_column("external_exports", sa.Column("data_as_of", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "external_exports", sa.Column("is_estimate", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.add_column(
        "external_exports",
        sa.Column("signal_family", sa.String(30), nullable=False, server_default="measured"),
    )
    op.add_column("external_exports", sa.Column("raw_payload", sa.JSON(), nullable=True))
    op.add_column("external_exports", sa.Column("source_tool", sa.String(50), nullable=True))
    op.add_column("external_exports", sa.Column("tool_manifest_hash", sa.String(64), nullable=True))
    op.add_column("external_exports", sa.Column("property_ref", sa.String(500), nullable=True))
    op.add_column("external_exports", sa.Column("search_type", sa.String(30), nullable=True))
    op.add_column("external_exports", sa.Column("data_state", sa.String(20), nullable=True))
    op.add_column("external_exports", sa.Column("dimensions", sa.JSON(), nullable=True))
    op.add_column(
        "external_exports", sa.Column("start_row", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column(
        "external_exports", sa.Column("rows_returned", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column(
        "external_exports", sa.Column("attempt", sa.Integer(), nullable=False, server_default="1")
    )
    op.add_column("external_exports", sa.Column("quota_units", sa.Integer(), nullable=True))
    op.add_column("external_exports", sa.Column("completeness", sa.String(20), nullable=True))
    op.add_column("external_exports", sa.Column("metadata", sa.JSON(), nullable=True))
    op.add_column(
        "external_exports",
        sa.Column(
            "sync_run_id",
            Uuid(as_uuid=True),
            sa.ForeignKey("api_sync_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_external_exports_provider", "external_exports", ["provider"])
    op.create_index("ix_external_exports_request_fingerprint", "external_exports", ["request_fingerprint"])
    op.create_index("ix_external_exports_sync_run_id", "external_exports", ["sync_run_id"])

    # Curated read surfaces: nothing downstream has to remember the estimate flag.
    op.execute(
        """
        CREATE VIEW v_measured_metrics AS
        SELECT id, source, source_ref, subject_type, subject, metric, value, value_text,
               unit, is_estimate, signal_family, lang, loc_id, observed_at, data_as_of,
               fingerprint, created_at
        FROM metric_observations
        WHERE is_estimate = false
        """
    )
    op.execute(
        """
        CREATE VIEW v_estimated_metrics AS
        SELECT id, source, source_ref, subject_type, subject, metric, value, value_text,
               unit, is_estimate, signal_family, lang, loc_id, observed_at, data_as_of,
               fingerprint, created_at
        FROM metric_observations
        WHERE is_estimate = true
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW v_estimated_metrics")
    op.execute("DROP VIEW v_measured_metrics")

    op.drop_index("ix_external_exports_sync_run_id", table_name="external_exports")
    op.drop_index("ix_external_exports_request_fingerprint", table_name="external_exports")
    op.drop_index("ix_external_exports_provider", table_name="external_exports")
    for column in reversed(
        PROVENANCE_COLUMNS + EXPORT_EXTRA_COLUMNS + ("start_row", "rows_returned", "attempt")
    ):
        op.drop_column("external_exports", column)
    # start_row/rows_returned/attempt were added after the named extras; dropping
    # in the reversed tuple above already removes them exactly once.

    for table in reversed(DETAIL_TABLES):
        _drop_provenance(table)

    op.drop_index("ix_metric_obs_subject", table_name="metric_observations")
    op.drop_index("ix_metric_observations_fingerprint", table_name="metric_observations")
    op.drop_index("ix_metric_observations_source", table_name="metric_observations")
    op.drop_table("metric_observations")
    op.drop_index("ix_source_quota_ledger_connection_id", table_name="source_quota_ledger")
    op.drop_table("source_quota_ledger")
    op.drop_table("source_connections")
    op.drop_index("ix_api_sync_runs_lookup", table_name="api_sync_runs")
    op.drop_index("ix_api_sync_runs_request_fingerprint", table_name="api_sync_runs")
    op.drop_index("ix_api_sync_runs_params_hash", table_name="api_sync_runs")
    op.drop_index("ix_api_sync_runs_source", table_name="api_sync_runs")
    op.drop_table("api_sync_runs")
