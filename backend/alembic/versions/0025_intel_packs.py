"""Add validated Doc 300 Intel Pack storage.

Revision ID: 0025_intel_packs
Revises: 0024_analyst_columns
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0025_intel_packs"
down_revision = "0024_analyst_columns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "intel_pack_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("batch_id", sa.String(64), nullable=False, unique=True),
        sa.Column("batch_priority", sa.String(32), nullable=False),
        sa.Column("schema_version", sa.String(16), nullable=False),
        sa.Column("created_date", sa.String(10), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("validation_errors", sa.JSON(), nullable=True),
        sa.Column("source_snapshot", sa.JSON(), nullable=True),
        sa.Column("doctrine_provenance", sa.JSON(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "intel_packs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "batch_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("intel_pack_batches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("priority_position", sa.Integer(), nullable=False),
        sa.Column("intel_pack_id", sa.String(96), nullable=False, unique=True),
        sa.Column("keyword", sa.String(1024), nullable=False),
        sa.Column("keyword_type", sa.String(32), nullable=False),
        sa.Column("win_vector", sa.Text(), nullable=False),
        sa.Column("pillar_alignment", sa.Text(), nullable=False),
        sa.Column("cluster_role", sa.String(32), nullable=False),
        sa.Column("revenue_signal", sa.String(16), nullable=False),
        sa.Column("revenue_justification", sa.Text(), nullable=False),
        sa.Column("search_volume", sa.String(64), nullable=False),
        sa.Column("volume_trend", sa.String(16), nullable=False),
        sa.Column("competitive_gap", sa.Text(), nullable=False),
        sa.Column("top_competitor", sa.String(255), nullable=False),
        sa.Column("data_confidence", sa.String(16), nullable=False),
        sa.Column("brand_deployment_recommendation", sa.JSON(), nullable=False),
        sa.Column("requires_human_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("evidence_snapshot", sa.JSON(), nullable=True),
        sa.Column("doctrine_provenance", sa.JSON(), nullable=True),
        sa.Column("created_date", sa.String(10), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("intel_packs")
    op.drop_table("intel_pack_batches")
