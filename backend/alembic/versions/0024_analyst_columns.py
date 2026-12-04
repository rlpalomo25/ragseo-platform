"""Add analyst LLM columns to analysis tables.

Revision ID: 0024_analyst_columns
Revises: 0023_alsoasked
"""
from alembic import op
import sqlalchemy as sa

revision = "0024_analyst_columns"
down_revision = "0023_alsoasked"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Keyword-level analyst output
    op.add_column(
        "analysis_keyword_signals",
        sa.Column("analyst_recommendation", sa.Text(), nullable=True),
    )
    op.add_column(
        "analysis_keyword_signals",
        sa.Column("analyst_insight", sa.Text(), nullable=True),
    )

    # Run-level analyst output
    op.add_column(
        "analysis_runs",
        sa.Column("analyst_summary", sa.Text(), nullable=True),
    )
    op.add_column(
        "analysis_runs",
        sa.Column("analyst_top_actions", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("analysis_runs", "analyst_top_actions")
    op.drop_column("analysis_runs", "analyst_summary")
    op.drop_column("analysis_keyword_signals", "analyst_insight")
    op.drop_column("analysis_keyword_signals", "analyst_recommendation")
