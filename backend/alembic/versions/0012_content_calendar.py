"""Content calendar entries.

Revision ID: 0012_content_calendar
Revises: 0011_editable_doctrine
Create Date: 2026-11-25
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0012_content_calendar"
down_revision = "0011_editable_doctrine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "content_calendar_entries",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("brief", sa.Text(), nullable=True),
        sa.Column("brand", sa.String(50), nullable=True),
        sa.Column("content_type", sa.String(100), nullable=True),
        sa.Column("target_keyword", sa.String(500), nullable=True),
        sa.Column("planned_date", sa.Date(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="planned"),
        sa.Column("priority", sa.String(20), nullable=False, server_default="normal"),
        sa.Column(
            "owner_user_id", Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column(
            "created_by", Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column(
            "job_id", Uuid(as_uuid=True), sa.ForeignKey("agent_jobs.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column(
            "publication_id",
            Uuid(as_uuid=True),
            sa.ForeignKey("content_publications.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_content_calendar_entries_brand", "content_calendar_entries", ["brand"])
    op.create_index("ix_content_calendar_entries_planned_date", "content_calendar_entries", ["planned_date"])
    op.create_index("ix_content_calendar_entries_status", "content_calendar_entries", ["status"])
    op.create_index(
        "ix_content_calendar_entries_owner_user_id", "content_calendar_entries", ["owner_user_id"]
    )
    op.create_index("ix_content_calendar_entries_created_by", "content_calendar_entries", ["created_by"])
    op.create_index("ix_content_calendar_entries_job_id", "content_calendar_entries", ["job_id"])
    op.create_index(
        "ix_content_calendar_entries_publication_id", "content_calendar_entries", ["publication_id"]
    )
    op.create_index("ix_calendar_planned_brand", "content_calendar_entries", ["planned_date", "brand"])


def downgrade() -> None:
    op.drop_index("ix_calendar_planned_brand", table_name="content_calendar_entries")
    op.drop_index("ix_content_calendar_entries_publication_id", table_name="content_calendar_entries")
    op.drop_index("ix_content_calendar_entries_job_id", table_name="content_calendar_entries")
    op.drop_index("ix_content_calendar_entries_created_by", table_name="content_calendar_entries")
    op.drop_index("ix_content_calendar_entries_owner_user_id", table_name="content_calendar_entries")
    op.drop_index("ix_content_calendar_entries_status", table_name="content_calendar_entries")
    op.drop_index("ix_content_calendar_entries_planned_date", table_name="content_calendar_entries")
    op.drop_index("ix_content_calendar_entries_brand", table_name="content_calendar_entries")
    op.drop_table("content_calendar_entries")
