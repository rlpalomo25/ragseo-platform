"""Add Serper query-intelligence snapshots.

Revision ID: 0035_serper_query_intelligence
Revises: 0034_dataforseo
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0035_serper_query_intelligence"
down_revision = "0034_dataforseo"
branch_labels = None
depends_on = None


PROVENANCE = [
    sa.Column("provenance_source", sa.String(50), nullable=False, server_default="serper"),
    sa.Column("import_method", sa.String(30), nullable=False, server_default="api"),
    sa.Column("capture_method", sa.String(50), nullable=False, server_default="serper_api"),
    sa.Column("request_fingerprint", sa.String(64)),
    sa.Column("data_as_of", sa.DateTime(timezone=True)),
    sa.Column("is_estimate", sa.Boolean(), nullable=False, server_default=sa.false()),
    sa.Column("signal_family", sa.String(30), nullable=False, server_default="measured"),
]


def upgrade() -> None:
    op.create_table(
        "serper_searches",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("sync_run_id", Uuid(as_uuid=True), nullable=True),
        sa.Column("query", sa.String(500), nullable=False),
        sa.Column("language", sa.String(20), nullable=False, server_default="en"),
        sa.Column("region", sa.String(20), nullable=False, server_default="us"),
        sa.Column("status", sa.String(30), nullable=False, server_default="completed"),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("result_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("raw_payload", sa.JSON()),
        *PROVENANCE,
        sa.ForeignKeyConstraint(["sync_run_id"], ["api_sync_runs.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_serper_searches_query", "serper_searches", ["query"])
    op.create_index("ix_serper_searches_checksum", "serper_searches", ["checksum"])

    op.create_table(
        "serper_results",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("sync_run_id", Uuid(as_uuid=True), nullable=True),
        sa.Column("search_id", Uuid(as_uuid=True), nullable=False),
        sa.Column("result_type", sa.String(30), nullable=False),
        sa.Column("question", sa.Text()),
        sa.Column("answer_excerpt", sa.Text()),
        sa.Column("source_url", sa.Text()),
        sa.Column("source_title", sa.Text()),
        sa.Column("rank", sa.Integer()),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("raw_payload", sa.JSON()),
        *PROVENANCE,
        sa.ForeignKeyConstraint(["search_id"], ["serper_searches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sync_run_id"], ["api_sync_runs.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_serper_results_search_id", "serper_results", ["search_id"])
    op.create_index("ix_serper_results_result_type", "serper_results", ["result_type"])


def downgrade() -> None:
    op.drop_table("serper_results")
    op.drop_table("serper_searches")
