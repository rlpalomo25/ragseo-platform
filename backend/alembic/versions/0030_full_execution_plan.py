"""Add Doc 153 Phase 2 (full execution plan) tracking columns.

Revision ID: 0030_full_execution_plan
Revises: 0029_page_map
"""

from alembic import op
import sqlalchemy as sa


revision = "0030_full_execution_plan"
down_revision = "0029_page_map"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "execution_plans", sa.Column("full_plan_validation_errors", sa.JSON(), nullable=True)
    )
    op.add_column(
        "execution_plans", sa.Column("full_plan_doctrine_provenance", sa.JSON(), nullable=True)
    )
    op.add_column(
        "execution_plans",
        sa.Column("full_plan_generated_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("execution_plans", "full_plan_generated_at")
    op.drop_column("execution_plans", "full_plan_doctrine_provenance")
    op.drop_column("execution_plans", "full_plan_validation_errors")
