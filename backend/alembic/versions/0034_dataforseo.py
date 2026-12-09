"""DataForSEO snapshots and keyword-signal columns (replaces Ubersuggest).

Revision ID: 0034_dataforseo
Revises: 0033_active_plan_job_unique
"""

import sqlalchemy as sa
from alembic import op

revision = "0034_dataforseo"
down_revision = "0033_active_plan_job_unique"
branch_labels = None
depends_on = None

SIGNAL_COLUMNS = (
    ("dataforseo_volume", sa.Integer()),
    ("dataforseo_difficulty", sa.Float()),
    ("dataforseo_cpc", sa.Float()),
    ("dataforseo_trend", sa.String(50)),
    ("dataforseo_provenance", sa.String(255)),
)


def upgrade() -> None:
    op.create_table(
        "dataforseo_snapshots",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("location_code", sa.Integer(), nullable=False),
        sa.Column("language_code", sa.String(10), nullable=False),
        sa.Column("domains", sa.JSON(), nullable=False),
        sa.Column("keyword_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="ok"),
        sa.Column("created_by", sa.String(255)),
        sa.Column("report", sa.JSON(), nullable=False),
    )
    op.create_index("ix_dataforseo_snapshots_collected_at", "dataforseo_snapshots", ["collected_at"])
    for name, column_type in SIGNAL_COLUMNS:
        op.add_column("analysis_keyword_signals", sa.Column(name, column_type, nullable=True))


def downgrade() -> None:
    for name, _ in reversed(SIGNAL_COLUMNS):
        op.drop_column("analysis_keyword_signals", name)
    op.drop_index("ix_dataforseo_snapshots_collected_at", table_name="dataforseo_snapshots")
    op.drop_table("dataforseo_snapshots")
