"""AlsoAsked PAA search and question snapshots.

Revision ID: 0023_alsoasked
Revises: 0022_analysis
Create Date: 2026-12-03
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0023_alsoasked"
down_revision = "0022_analysis"
branch_labels = None
depends_on = None


def _cols(extra):
    provenance = [
        sa.Column("provenance_source", sa.String(50), nullable=False, server_default="alsoasked"),
        sa.Column("import_method", sa.String(30), nullable=False, server_default="api"),
        sa.Column("capture_method", sa.String(30), nullable=False, server_default="alsoasked_api_v1_1"),
        sa.Column("request_fingerprint", sa.String(64), nullable=True),
        sa.Column("data_as_of", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_estimate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("signal_family", sa.String(30), nullable=False, server_default="measured"),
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
        "alsoasked_searches",
        *_cols([
            sa.Column("search_id", sa.String(64), nullable=False),
            sa.Column("terms", sa.JSON(), nullable=False),
            sa.Column("terms_key", sa.String(64), nullable=False),
            sa.Column("language", sa.String(20), nullable=False, server_default="en"),
            sa.Column("region", sa.String(20), nullable=False, server_default="us"),
            sa.Column("depth", sa.Integer(), nullable=False, server_default="2"),
            sa.Column("status", sa.String(30), nullable=False),
            sa.Column("cached", sa.Boolean(), nullable=True),
            sa.Column("cached_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("credits_remaining", sa.Integer(), nullable=True),
            sa.Column("question_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("ai_overview_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column(
                "requested_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
            ),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("checksum", sa.String(64), nullable=True),
        ]),
        sa.UniqueConstraint("search_id", name="uq_alsoasked_search_id"),
        sa.UniqueConstraint("id", name="uq_alsoasked_searches_id"),
    )
    op.create_table(
        "alsoasked_questions",
        *_cols([
            sa.Column("search_id", sa.String(64), nullable=False),
            sa.Column("term", sa.Text(), nullable=False),
            sa.Column("question", sa.Text(), nullable=False),
            sa.Column("question_key", sa.String(64), nullable=False),
            sa.Column("position", sa.JSON(), nullable=False),
            sa.Column("level", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("answer_excerpt", sa.Text(), nullable=True),
            sa.Column("answer_href", sa.Text(), nullable=True),
            sa.Column("answer_page_title", sa.Text(), nullable=True),
            sa.Column("ai_overview", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("ai_overview_hrefs", sa.JSON(), nullable=True),
            sa.Column("ai_overview_page_titles", sa.JSON(), nullable=True),
            sa.Column("query_status", sa.String(30), nullable=True),
            sa.Column("language_fallback", sa.Boolean(), nullable=True),
            sa.Column("region_fallback", sa.Boolean(), nullable=True),
            sa.Column(
                "observed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
            ),
            sa.Column("checksum", sa.String(64), nullable=True),
        ]),
        sa.UniqueConstraint("question_key", name="uq_alsoasked_question_key"),
    )

    op.create_index("ix_alsoasked_searches_sync_run_id", "alsoasked_searches", ["sync_run_id"])
    op.create_index(
        "ix_alsoasked_searches_request_fingerprint",
        "alsoasked_searches",
        ["request_fingerprint"],
    )
    op.create_index("ix_alsoasked_searches_search_id", "alsoasked_searches", ["search_id"])
    op.create_index("ix_alsoasked_searches_terms_key", "alsoasked_searches", ["terms_key"])
    op.create_index("ix_alsoasked_searches_checksum", "alsoasked_searches", ["checksum"])
    op.create_index("ix_alsoasked_questions_sync_run_id", "alsoasked_questions", ["sync_run_id"])
    op.create_index(
        "ix_alsoasked_questions_request_fingerprint",
        "alsoasked_questions",
        ["request_fingerprint"],
    )
    op.create_index("ix_alsoasked_questions_search_id", "alsoasked_questions", ["search_id"])
    op.create_index("ix_alsoasked_questions_term", "alsoasked_questions", ["term"])
    op.create_index("ix_alsoasked_questions_question_key", "alsoasked_questions", ["question_key"])
    op.create_index("ix_alsoasked_questions_checksum", "alsoasked_questions", ["checksum"])
    op.create_index(
        "ix_alsoasked_question_search_term", "alsoasked_questions", ["search_id", "term"]
    )


def downgrade() -> None:
    op.drop_table("alsoasked_questions")
    op.drop_table("alsoasked_searches")
