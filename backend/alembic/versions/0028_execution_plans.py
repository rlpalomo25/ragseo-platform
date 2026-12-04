"""Add Doc 153 Execution Plan storage.

Revision ID: 0028_execution_plans
Revises: 0027_strategic_directives
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0028_execution_plans"
down_revision = "0027_strategic_directives"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "execution_plan_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("strategic_directive_batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("strategic_directive_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("validation_errors", sa.JSON(), nullable=True),
        sa.Column("doctrine_provenance", sa.JSON(), nullable=True),
        sa.Column("source_snapshot", sa.JSON(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "execution_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("execution_plan_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("strategic_directive_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("strategic_directives.id", ondelete="CASCADE"), nullable=False),
        sa.Column("execution_plan_id", sa.String(128), unique=True, nullable=False),
        sa.Column("keyword", sa.String(1024), nullable=False),
        sa.Column("plan_status", sa.String(32), nullable=False),
        sa.Column("page_type", sa.String(32), nullable=False),
        sa.Column("page_subtype", sa.String(64), nullable=False),
        sa.Column("brand", sa.String(64), nullable=False),
        sa.Column("brand_deployment_mode", sa.String(32), nullable=False),
        sa.Column("skeleton", sa.JSON(), nullable=True),
        sa.Column("full_plan_payload", sa.JSON(), nullable=True),
        sa.Column("requires_human_review", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("human_approval_status", sa.String(32), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("rejection_reasons", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("execution_plans")
    op.drop_table("execution_plan_batches")
