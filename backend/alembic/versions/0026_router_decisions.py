"""Add Doc 306 Router Decision storage.

Revision ID: 0026_router_decisions
Revises: 0025_intel_packs
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0026_router_decisions"
down_revision = "0025_intel_packs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "router_decision_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "intel_pack_batch_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("intel_pack_batches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("validation_errors", sa.JSON(), nullable=True),
        sa.Column("doctrine_provenance", sa.JSON(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "router_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "batch_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("router_decision_batches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "intel_pack_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("intel_packs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("priority_position", sa.Integer(), nullable=False),
        sa.Column("keyword", sa.String(1024), nullable=False),
        sa.Column("intent", sa.String(64), nullable=False),
        sa.Column("buyer_state", sa.String(64), nullable=False),
        sa.Column("evaluation_state", sa.String(64), nullable=False),
        sa.Column("brand", sa.String(64), nullable=False),
        sa.Column("page_type", sa.String(64), nullable=False),
        sa.Column("deployment_mode", sa.String(32), nullable=False),
        sa.Column("deployment_reason", sa.Text(), nullable=False),
        sa.Column("routing_signal_group", sa.String(64), nullable=False),
        sa.Column("canonical_url", sa.String(1024), nullable=False),
        sa.Column("cannibalization_status", sa.String(32), nullable=False),
        sa.Column("next_agent", sa.String(64), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("reasoning", sa.Text(), nullable=False),
        sa.Column("requires_human_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("source_snapshot", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("router_decisions")
    op.drop_table("router_decision_batches")
