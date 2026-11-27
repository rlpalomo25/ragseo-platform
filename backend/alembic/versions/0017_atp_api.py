"""AnswerThePublic beta workspace, search and idea snapshots.

Revision ID: 0017_atp_api
Revises: 0016_ahrefs_api
Create Date: 2026-11-26
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0017_atp_api"
down_revision = "0016_ahrefs_api"
branch_labels = None
depends_on = None


def _cols(extra):
    provenance = [
        sa.Column("provenance_source", sa.String(50), nullable=False, server_default="atp"),
        sa.Column("import_method", sa.String(30), nullable=False, server_default="api"),
        sa.Column("capture_method", sa.String(30), nullable=False, server_default="atp_api_beta"),
        sa.Column("request_fingerprint", sa.String(64), nullable=True),
        sa.Column("data_as_of", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_estimate", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("signal_family", sa.String(30), nullable=False, server_default="estimated"),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
    ]
    return [
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("sync_run_id", Uuid(as_uuid=True), nullable=True),
        *extra,
        *provenance,
    ]


def upgrade() -> None:
    op.create_table(
        "atp_workspaces",
        *_cols([
            sa.Column("workspace_id", sa.String(100), nullable=False),
            sa.Column("plan", sa.String(50), nullable=True),
            sa.Column("scopes", sa.JSON(), nullable=True),
            sa.Column("quota", sa.JSON(), nullable=True),
            sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        ]),
        sa.UniqueConstraint("workspace_id", name="uq_atp_workspace_id"),
    )
    op.create_table(
        "atp_parent_searches",
        *_cols([
            sa.Column("parent_search_id", sa.String(100), nullable=False),
            sa.Column("keyword", sa.String(255), nullable=False),
            sa.Column("language", sa.String(20), nullable=False, server_default="en"),
            sa.Column("region", sa.String(20), nullable=False, server_default="us"),
            sa.Column("provider", sa.String(50), nullable=True),
            sa.Column("status", sa.String(30), nullable=False),
            sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("dedupe_key", sa.String(500), nullable=False),
        ]),
        sa.UniqueConstraint("parent_search_id", name="uq_atp_parent_search_id"),
    )
    op.create_table(
        "atp_provider_searches",
        *_cols([
            sa.Column("parent_search_id", sa.String(100), nullable=False),
            sa.Column("provider_search_id", sa.String(100), nullable=False),
            sa.Column("provider", sa.String(50), nullable=True),
            sa.Column("status", sa.String(30), nullable=True),
            sa.Column("data_quality", sa.String(50), nullable=True),
            sa.Column("withheld_results_count", sa.Integer(), nullable=True),
            sa.Column("collection_outcome", sa.String(50), nullable=True),
        ]),
    )
    op.create_table(
        "atp_report_snapshots",
        *_cols([
            sa.Column("export_id", Uuid(as_uuid=True), nullable=False),
            sa.Column("parent_search_id", sa.String(100), nullable=False),
            sa.Column("provider", sa.String(50), nullable=True),
            sa.Column("source_name", sa.String(50), nullable=True),
            sa.Column("page", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("per_page", sa.Integer(), nullable=False, server_default="100"),
            sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("report_date", sa.Date(), nullable=True),
            sa.Column("checksum", sa.String(64), nullable=True),
        ]),
        sa.ForeignKeyConstraint(["export_id"], ["external_exports.id"], ondelete="CASCADE"),
    )
    op.create_table(
        "keyword_ideas",
        *_cols([
            sa.Column("keyword", sa.String(500), nullable=False),
            sa.Column("intent", sa.String(50), nullable=True),
            sa.Column("sentiment", sa.String(50), nullable=True),
            sa.Column("source_bucket", sa.String(50), nullable=True),
            sa.Column("modifier", sa.String(100), nullable=True),
            sa.Column("lang", sa.String(20), nullable=True),
            sa.Column("loc_id", sa.String(20), nullable=True),
        ]),
    )
    op.create_table(
        "keyword_idea_observations",
        *_cols([
            sa.Column("export_id", Uuid(as_uuid=True), nullable=False),
            sa.Column("idea_id", Uuid(as_uuid=True), nullable=True),
            sa.Column("parent_search_id", sa.String(100), nullable=False),
            sa.Column("source_bucket", sa.String(50), nullable=True),
            sa.Column("search_volume", sa.Integer(), nullable=True),
            sa.Column("cost_per_click", sa.Float(), nullable=True),
            sa.Column("is_new", sa.Boolean(), nullable=True),
            sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("checksum", sa.String(64), nullable=True),
        ]),
        sa.ForeignKeyConstraint(["export_id"], ["external_exports.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["idea_id"], ["keyword_ideas.id"], ondelete="CASCADE"),
    )

    for table in (
        "atp_workspaces", "atp_parent_searches", "atp_provider_searches",
        "atp_report_snapshots", "keyword_ideas", "keyword_idea_observations",
    ):
        op.create_index(f"ix_{table}_sync_run_id", table, ["sync_run_id"])
        op.create_index(f"ix_{table}_request_fingerprint", table, ["request_fingerprint"])


def downgrade() -> None:
    for table in (
        "keyword_idea_observations", "keyword_ideas", "atp_report_snapshots",
        "atp_provider_searches", "atp_parent_searches", "atp_workspaces",
    ):
        op.drop_table(table)
