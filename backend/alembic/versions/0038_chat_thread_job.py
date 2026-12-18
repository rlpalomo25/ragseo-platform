"""Add chat_threads.job_id for Zeus mission-scoped chats.

Revision ID: 0038_chat_thread_job
Revises: 0037_analyst_result_cache
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0038_chat_thread_job"
down_revision = "0037_analyst_result_cache"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "chat_threads",
        sa.Column("job_id", UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_chat_threads_job_id_agent_jobs",
        "chat_threads",
        "agent_jobs",
        ["job_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_chat_threads_job_id", "chat_threads", ["job_id"])


def downgrade() -> None:
    op.drop_index("ix_chat_threads_job_id", table_name="chat_threads")
    op.drop_constraint("fk_chat_threads_job_id_agent_jobs", "chat_threads", type_="foreignkey")
    op.drop_column("chat_threads", "job_id")
