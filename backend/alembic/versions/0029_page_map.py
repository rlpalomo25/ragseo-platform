"""Add Page Map storage and execution-plan Page Map resolution fields.

Revision ID: 0029_page_map
Revises: 0028_execution_plans
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0029_page_map"
down_revision = "0028_execution_plans"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "page_map_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("brand", sa.String(64), nullable=True),
        sa.Column("url", sa.String(1024), nullable=False),
        sa.Column("normalized_url", sa.String(1024), nullable=False),
        sa.Column("url_path", sa.String(1024), nullable=False),
        sa.Column("title", sa.String(1024), nullable=True),
        sa.Column("anchor_keyword", sa.String(1024), nullable=True),
        sa.Column("normalized_keyword", sa.String(1024), nullable=True),
        sa.Column("page_type", sa.String(32), nullable=True),
        sa.Column("parent_pillar", sa.String(1024), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="live"),
        sa.Column("folds_in", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("source", sa.String(64), nullable=False, server_default="manual"),
        sa.Column("provenance", sa.String(255), nullable=True),
        sa.Column("evidence", sa.JSON(), nullable=True),
        sa.Column("clicks", sa.Integer(), nullable=True),
        sa.Column("impressions", sa.Integer(), nullable=True),
        sa.Column("position", sa.Float(), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("domain", "normalized_url", name="uq_page_map_domain_url"),
    )
    op.create_index("ix_page_map_entries_domain", "page_map_entries", ["domain"])
    op.create_index("ix_page_map_entries_normalized_url", "page_map_entries", ["normalized_url"])
    op.create_index(
        "ix_page_map_entries_normalized_keyword", "page_map_entries", ["normalized_keyword"]
    )
    op.create_index("ix_page_map_domain_status", "page_map_entries", ["domain", "status"])

    op.add_column("execution_plans", sa.Column("canonical_url", sa.String(1024), nullable=True))
    op.add_column("execution_plans", sa.Column("page_map_status", sa.String(32), nullable=True))
    op.add_column("execution_plans", sa.Column("page_map_match", sa.JSON(), nullable=True))
    op.add_column(
        "execution_plans",
        sa.Column(
            "page_map_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )


def downgrade() -> None:
    op.drop_column("execution_plans", "page_map_confirmed")
    op.drop_column("execution_plans", "page_map_match")
    op.drop_column("execution_plans", "page_map_status")
    op.drop_column("execution_plans", "canonical_url")
    op.drop_index("ix_page_map_domain_status", table_name="page_map_entries")
    op.drop_index("ix_page_map_entries_normalized_keyword", table_name="page_map_entries")
    op.drop_index("ix_page_map_entries_normalized_url", table_name="page_map_entries")
    op.drop_index("ix_page_map_entries_domain", table_name="page_map_entries")
    op.drop_table("page_map_entries")
