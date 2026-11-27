"""GA4 Data API connections, daily metrics and realtime isolation.

Revision ID: 0015_ga4_api
Revises: 0014_gsc_api
Create Date: 2026-11-26
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0015_ga4_api"
down_revision = "0014_gsc_api"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ga4_connections",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("property_id", sa.String(50), nullable=False),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("credential_ref", sa.String(255), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_canonical", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("time_zone", sa.String(64), nullable=True),
        sa.Column("currency", sa.String(10), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(2000), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("property_id", name="uq_ga4_connection_property_id"),
    )
    op.create_index("ix_ga4_connections_property_id", "ga4_connections", ["property_id"], unique=True)
    op.create_index("ix_ga4_connections_domain", "ga4_connections", ["domain"])

    op.create_table(
        "ga4_daily_metrics",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "export_id", Uuid(as_uuid=True), sa.ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("sync_run_id", Uuid(as_uuid=True), sa.ForeignKey("api_sync_runs.id", ondelete="SET NULL")),
        sa.Column("property_id", Uuid(as_uuid=True), sa.ForeignKey("ga4_connections.id", ondelete="SET NULL")),
        sa.Column("property_ref", sa.String(50), nullable=False),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("data_state", sa.String(20), nullable=False, server_default="final"),
        sa.Column("is_provisional", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sessions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_users", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("screen_page_views", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("event_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("key_events", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(10), nullable=True),
        sa.Column("time_zone", sa.String(64), nullable=True),
        sa.Column("sampled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("thresholded", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("has_other_row", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("dimension_keys", sa.JSON(), nullable=True),
        sa.Column("metric_keys", sa.JSON(), nullable=True),
        sa.Column("quota_snapshot", sa.JSON(), nullable=True),
        sa.Column("provenance_source", sa.String(50), nullable=False, server_default="file"),
        sa.Column("import_method", sa.String(30), nullable=False, server_default="file"),
        sa.Column("capture_method", sa.String(30), nullable=False, server_default="file"),
        sa.Column("request_fingerprint", sa.String(64), nullable=True),
        sa.Column("data_as_of", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_estimate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("signal_family", sa.String(30), nullable=False, server_default="measured"),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
    )
    for name, columns in (
        ("ix_ga4_daily_metrics_export_id", ["export_id"]),
        ("ix_ga4_daily_metrics_sync_run_id", ["sync_run_id"]),
        ("ix_ga4_daily_metrics_property_id", ["property_id"]),
        ("ix_ga4_daily_metrics_property_ref", ["property_ref"]),
        ("ix_ga4_daily_metrics_domain", ["domain"]),
        ("ix_ga4_daily_metrics_day", ["day"]),
        ("ix_ga4_daily_property_day_state", ["property_ref", "day", "data_state"]),
        ("ix_ga4_daily_metrics_request_fingerprint", ["request_fingerprint"]),
    ):
        op.create_index(name, "ga4_daily_metrics", columns)

    op.create_table(
        "ga4_realtime_snapshots",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "export_id", Uuid(as_uuid=True), sa.ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("sync_run_id", Uuid(as_uuid=True), sa.ForeignKey("api_sync_runs.id", ondelete="SET NULL")),
        sa.Column("property_id", Uuid(as_uuid=True), sa.ForeignKey("ga4_connections.id", ondelete="SET NULL")),
        sa.Column("property_ref", sa.String(50), nullable=False),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("timespan", sa.String(20), nullable=True),
        sa.Column("active_users", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("event_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sampled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("thresholded", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("has_other_row", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("quota_snapshot", sa.JSON(), nullable=True),
        sa.Column("provenance_source", sa.String(50), nullable=False, server_default="file"),
        sa.Column("import_method", sa.String(30), nullable=False, server_default="file"),
        sa.Column("capture_method", sa.String(30), nullable=False, server_default="file"),
        sa.Column("request_fingerprint", sa.String(64), nullable=True),
        sa.Column("data_as_of", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_estimate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("signal_family", sa.String(30), nullable=False, server_default="measured"),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
    )
    for name, columns in (
        ("ix_ga4_realtime_snapshots_export_id", ["export_id"]),
        ("ix_ga4_realtime_snapshots_sync_run_id", ["sync_run_id"]),
        ("ix_ga4_realtime_snapshots_property_id", ["property_id"]),
        ("ix_ga4_realtime_snapshots_property_ref", ["property_ref"]),
        ("ix_ga4_realtime_snapshots_domain", ["domain"]),
        ("ix_ga4_realtime_snapshots_request_fingerprint", ["request_fingerprint"]),
    ):
        op.create_index(name, "ga4_realtime_snapshots", columns)


def downgrade() -> None:
    op.drop_table("ga4_realtime_snapshots")
    op.drop_table("ga4_daily_metrics")
    op.drop_index("ix_ga4_connections_domain", table_name="ga4_connections")
    op.drop_index("ix_ga4_connections_property_id", table_name="ga4_connections")
    op.drop_table("ga4_connections")
