"""Add chat_threads run scope for Zeus Analyst (Clio) conversations.

Revision ID: 0039_chat_thread_run_scope
Revises: 0038_chat_thread_job
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0039_chat_thread_run_scope"
down_revision = "0038_chat_thread_job"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "chat_threads",
        sa.Column("run_id", UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_chat_threads_run_id_analysis_runs",
        "chat_threads",
        "analysis_runs",
        ["run_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_chat_threads_run_id", "chat_threads", ["run_id"])
    op.add_column(
        "chat_threads", sa.Column("keyword", sa.String(length=1024), nullable=True)
    )
    op.add_column(
        "chat_threads", sa.Column("domain", sa.String(length=255), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("chat_threads", "domain")
    op.drop_column("chat_threads", "keyword")
    op.drop_index("ix_chat_threads_run_id", table_name="chat_threads")
    op.drop_constraint("fk_chat_threads_run_id_analysis_runs", "chat_threads", type_="foreignkey")
    op.drop_column("chat_threads", "run_id")
