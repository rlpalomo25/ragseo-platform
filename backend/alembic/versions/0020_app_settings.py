"""Admin settings table.

Revision ID: 0020_app_settings
Revises: 0019_visby_snapshots
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0020_app_settings"
down_revision = "0019_visby_snapshots"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(length=100), primary_key=True),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("updated_by", sa.String(length=50), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.drop_table("app_settings")
