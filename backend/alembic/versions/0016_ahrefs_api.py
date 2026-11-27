"""Ahrefs API v3 usage and estimate snapshots.

Revision ID: 0016_ahrefs_api
Revises: 0015_ga4_api
Create Date: 2026-11-26
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0016_ahrefs_api"
down_revision = "0015_ga4_api"
branch_labels = None
depends_on = None

COMMON = (
    ("id", Uuid(as_uuid=True), {"primary_key": True}),
    ("export_id", Uuid(as_uuid=True), {"nullable": False}),
    ("sync_run_id", Uuid(as_uuid=True), {}),
    ("domain", sa.String(255), {"nullable": False}),
    ("target", sa.String(500), {"nullable": False}),
    ("country", sa.String(10), {}),
    ("snapshot_date", sa.Date(), {"nullable": False}),
    ("units_cost", sa.Integer(), {"nullable": False, "server_default": "0"}),
    ("mode", sa.String(30), {}),
)

PROVENANCE = (
    ("provenance_source", sa.String(50), {"nullable": False, "server_default": "ahrefs"}),
    ("import_method", sa.String(30), {"nullable": False, "server_default": "api"}),
    ("capture_method", sa.String(30), {"nullable": False, "server_default": "ahrefs_api_v3"}),
    ("request_fingerprint", sa.String(64), {}),
    ("data_as_of", sa.DateTime(timezone=True), {}),
    ("is_estimate", sa.Boolean(), {"nullable": False, "server_default": sa.true()}),
    ("signal_family", sa.String(30), {"nullable": False, "server_default": "estimated"}),
    ("raw_payload", sa.JSON(), {}),
)


def _columns(extra):
    return [sa.Column(name, type_, **kwargs) for name, type_, kwargs in [*COMMON, *extra, *PROVENANCE]]


def upgrade() -> None:
    op.create_table(
        "ahrefs_api_usage",
        *_columns(
            [
                ("endpoint", sa.String(200), {"nullable": False}),
                ("rows", sa.Integer(), {"nullable": False, "server_default": "0"}),
                ("cache", sa.String(20), {}),
                ("quota_remaining", sa.Integer(), {}),
            ]
        ),
        sa.ForeignKeyConstraint(["export_id"], ["external_exports.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sync_run_id"], ["api_sync_runs.id"], ondelete="SET NULL"),
    )
    op.create_table(
        "ahrefs_rank_snapshots",
        *_columns(
            [
                ("keyword", sa.String(500), {"nullable": False}),
                ("device", sa.String(20), {"nullable": False, "server_default": "desktop"}),
                ("position", sa.Float(), {}),
                ("url", sa.String(1000), {}),
            ]
        ),
        sa.ForeignKeyConstraint(["export_id"], ["external_exports.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sync_run_id"], ["api_sync_runs.id"], ondelete="SET NULL"),
    )
    op.create_table(
        "ahrefs_refdomains",
        *_columns(
            [
                ("ref_domain", sa.String(500), {"nullable": False}),
                ("domain_rating", sa.Float(), {}),
                ("url_rating", sa.Float(), {}),
                ("first_seen", sa.Date(), {}),
                ("last_seen", sa.Date(), {}),
                ("is_spam", sa.String(20), {}),
                ("created_at", sa.DateTime(timezone=True), {"nullable": False, "server_default": sa.func.now()}),
            ]
        ),
        sa.ForeignKeyConstraint(["export_id"], ["external_exports.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sync_run_id"], ["api_sync_runs.id"], ondelete="SET NULL"),
    )
    for table in ("ahrefs_api_usage", "ahrefs_rank_snapshots", "ahrefs_refdomains"):
        op.create_index(f"ix_{table}_domain", table, ["domain"])
        op.create_index(f"ix_{table}_target", table, ["target"])
        op.create_index(f"ix_{table}_snapshot_date", table, ["snapshot_date"])
        op.create_index(f"ix_{table}_sync_run_id", table, ["sync_run_id"])
        op.create_index(f"ix_{table}_request_fingerprint", table, ["request_fingerprint"])


def downgrade() -> None:
    for table in ("ahrefs_refdomains", "ahrefs_rank_snapshots", "ahrefs_api_usage"):
        op.drop_table(table)
