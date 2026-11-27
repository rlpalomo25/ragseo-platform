"""Ubersuggest MCP/CSV estimate tables (approval-gated).

Revision ID: 0018_ubersuggest_estimates
Revises: 0017_atp_api
Create Date: 2026-11-26
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0018_ubersuggest_estimates"
down_revision = "0017_atp_api"
branch_labels = None
depends_on = None

COMMON = (
    ("id", Uuid(as_uuid=True), {"primary_key": True}),
    ("export_id", Uuid(as_uuid=True), {"nullable": False}),
    ("sync_run_id", Uuid(as_uuid=True), {}),
    ("domain", sa.String(255), {"nullable": False}),
    ("lang", sa.String(20), {}),
    ("loc_id", sa.String(20), {}),
    ("observed_at", sa.DateTime(timezone=True), {"nullable": False, "server_default": sa.func.now()}),
    ("source_tool", sa.String(50), {}),
)

PROVENANCE = (
    ("provenance_source", sa.String(50), {"nullable": False, "server_default": "ubersuggest"}),
    ("import_method", sa.String(30), {"nullable": False, "server_default": "api"}),
    ("capture_method", sa.String(30), {"nullable": False, "server_default": "mcp"}),
    ("request_fingerprint", sa.String(64), {}),
    ("data_as_of", sa.DateTime(timezone=True), {}),
    ("is_estimate", sa.Boolean(), {"nullable": False, "server_default": sa.true()}),
    ("signal_family", sa.String(30), {"nullable": False, "server_default": "estimated"}),
    ("raw_payload", sa.JSON(), {}),
)


def _cols(extra):
    return [sa.Column(n, t, **kw) for n, t, kw in [*COMMON, *extra, *PROVENANCE]]


def upgrade() -> None:
    specs = {
        "ubersuggest_keywords": [
            ("keyword", sa.String(500), {"nullable": False}),
            ("scope", sa.String(20), {"nullable": False, "server_default": "seed"}),
            ("volume", sa.Integer(), {}),
            ("difficulty", sa.Float(), {}),
            ("cpc", sa.Float(), {}),
            ("position", sa.Float(), {}),
            ("est_visits", sa.Float(), {}),
            ("ranking_url", sa.String(1000), {}),
        ],
        "ubersuggest_backlinks": [
            ("source_url", sa.String(1000), {"nullable": False}),
            ("target_url", sa.String(1000), {}),
            ("anchor_text", sa.String(500), {}),
            ("domain_authority", sa.Float(), {}),
            ("page_authority", sa.Float(), {}),
            ("spam_score", sa.Float(), {}),
            ("first_seen", sa.Date(), {}),
            ("last_seen", sa.Date(), {}),
            ("link_type", sa.String(20), {}),
            ("metric_provider", sa.String(20), {"nullable": False, "server_default": "moz"}),
        ],
        "ubersuggest_top_pages": [
            ("url", sa.String(1000), {"nullable": False}),
            ("title", sa.String(500), {}),
            ("est_visits", sa.Float(), {}),
            ("backlinks", sa.Integer(), {}),
        ],
    }
    for table, extra in specs.items():
        op.create_table(
            table,
            *_cols(extra),
            sa.ForeignKeyConstraint(["export_id"], ["external_exports.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["sync_run_id"], ["api_sync_runs.id"], ondelete="SET NULL"),
        )
        op.create_index(f"ix_{table}_domain", table, ["domain"])
        op.create_index(f"ix_{table}_observed_at", table, ["observed_at"])
        op.create_index(f"ix_{table}_request_fingerprint", table, ["request_fingerprint"])


def downgrade() -> None:
    for table in ("ubersuggest_top_pages", "ubersuggest_backlinks", "ubersuggest_keywords"):
        op.drop_table(table)
