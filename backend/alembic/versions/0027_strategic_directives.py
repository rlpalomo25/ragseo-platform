"""Add Doc 304 Strategic Directive storage.

Revision ID: 0027_strategic_directives
Revises: 0026_router_decisions
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0027_strategic_directives"
down_revision = "0026_router_decisions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "strategic_directive_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("router_decision_batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("router_decision_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("validation_errors", sa.JSON(), nullable=True),
        sa.Column("doctrine_provenance", sa.JSON(), nullable=True),
        sa.Column("source_snapshot", sa.JSON(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "strategic_directives",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("strategic_directive_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("router_decision_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("router_decisions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("strategic_directive_id", sa.String(128), unique=True, nullable=False),
        sa.Column("keyword", sa.String(1024), nullable=False),
        sa.Column("directive_type", sa.String(32), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("business_objective", sa.Text(), nullable=False),
        sa.Column("content_angle", sa.Text(), nullable=False),
        sa.Column("target_audience", sa.Text(), nullable=False),
        sa.Column("recommended_asset", sa.String(), nullable=False),
        sa.Column("evidence_requirements", sa.JSON(), nullable=False),
        sa.Column("prohibited_claims", sa.JSON(), nullable=False),
        sa.Column("handoff_agent", sa.String(32), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("requires_human_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("strategic_directives")
    op.drop_table("strategic_directive_batches")
