"""One active job per execution plan, enforced by the database.

Closes the check-then-insert race in create_job_from_plan (two concurrent
confirms could both pass the application check and insert).

Revision ID: 0033_active_plan_job_unique
Revises: 0032_chat
"""

import sqlalchemy as sa
from alembic import op

revision = "0033_active_plan_job_unique"
down_revision = "0032_chat"
branch_labels = None
depends_on = None

ACTIVE_PREDICATE = "source_plan_id IS NOT NULL AND status IN ('running', 'awaiting_approval')"


def upgrade() -> None:
    op.create_index(
        "uq_agent_jobs_active_plan",
        "agent_jobs",
        ["source_plan_id"],
        unique=True,
        postgresql_where=sa.text(ACTIVE_PREDICATE),
    )


def downgrade() -> None:
    op.drop_index("uq_agent_jobs_active_plan", table_name="agent_jobs")
