"""Link writer/auditor jobs to the approved Doc 153 full plan they consume.

Revision ID: 0031_job_source_plan
Revises: 0030_full_execution_plan
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0031_job_source_plan"
down_revision = "0030_full_execution_plan"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "agent_jobs",
        sa.Column("source_plan_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_agent_jobs_source_plan_id",
        "agent_jobs",
        "execution_plans",
        ["source_plan_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_agent_jobs_source_plan_id",
        "agent_jobs",
        ["source_plan_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_agent_jobs_source_plan_id", table_name="agent_jobs")
    op.drop_constraint("fk_agent_jobs_source_plan_id", "agent_jobs", type_="foreignkey")
    op.drop_column("agent_jobs", "source_plan_id")
