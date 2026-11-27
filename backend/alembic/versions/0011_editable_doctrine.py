"""Allow doctrine content to be edited from the website.

Revision ID: 0011_editable_doctrine
Revises: 0010_audit_logs
Create Date: 2026-11-24
"""

import sqlalchemy as sa
from alembic import op

revision = "0011_editable_doctrine"
down_revision = "0010_audit_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column(
            "content_overridden",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("documents", "content_overridden")
