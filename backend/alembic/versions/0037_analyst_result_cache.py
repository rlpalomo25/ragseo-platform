"""Add analyst_result_cache for cross-run Analyst result reuse.

Revision ID: 0037_analyst_result_cache
Revises: 0036_router_decision_text_states
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0037_analyst_result_cache"
down_revision = "0036_router_decision_text_states"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "analyst_result_cache",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("cache_key", sa.String(64), nullable=False, unique=True),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("keyword", sa.String(1024), nullable=False),
        sa.Column("model", sa.String(128), nullable=True),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_analyst_result_cache_cache_key", "analyst_result_cache", ["cache_key"])
    op.create_index("ix_analyst_result_cache_domain", "analyst_result_cache", ["domain"])


def downgrade() -> None:
    op.drop_index("ix_analyst_result_cache_domain", table_name="analyst_result_cache")
    op.drop_index("ix_analyst_result_cache_cache_key", table_name="analyst_result_cache")
    op.drop_table("analyst_result_cache")
