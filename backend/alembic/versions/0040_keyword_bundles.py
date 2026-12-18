"""Persist keyword bundles for Zeus visibility.

Revision ID: 0040_keyword_bundles
Revises: 0039_chat_thread_run_scope
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0040_keyword_bundles"
down_revision = "0039_chat_thread_run_scope"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "keyword_bundles",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("run_id", Uuid(as_uuid=True), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("brand", sa.String(50), nullable=False),
        sa.Column("main_keyword", sa.String(1024), nullable=False),
        sa.Column("intent_family", sa.String(50), nullable=False),
        sa.Column("page_type", sa.String(30), nullable=False, server_default="cluster"),
        sa.Column("page_subtype", sa.String(50), nullable=False, server_default="mechanism"),
        sa.Column("bundle_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("confidence", sa.String(20), nullable=False, server_default="low"),
        sa.Column("page_map_status", sa.String(40), nullable=False, server_default="review_required"),
        sa.Column("requires_human_review", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("method", sa.String(40), nullable=False, server_default="deterministic_fallback"),
        sa.Column("evidence", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_keyword_bundles_run_id", "keyword_bundles", ["run_id"])
    op.create_table(
        "keyword_bundle_members",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("bundle_id", Uuid(as_uuid=True), sa.ForeignKey("keyword_bundles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("keyword", sa.String(1024), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="cluster"),
        sa.Column("evidence_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("evidence", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("rank_score", sa.Float()),
        sa.Column("search_volume", sa.Integer()),
        sa.Column("source_note", sa.Text()),
    )
    op.create_index("ix_keyword_bundle_members_bundle_id", "keyword_bundle_members", ["bundle_id"])


def downgrade() -> None:
    op.drop_index("ix_keyword_bundle_members_bundle_id", table_name="keyword_bundle_members")
    op.drop_table("keyword_bundle_members")
    op.drop_index("ix_keyword_bundles_run_id", table_name="keyword_bundles")
    op.drop_table("keyword_bundles")
