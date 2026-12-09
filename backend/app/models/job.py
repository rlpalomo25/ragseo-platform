import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)

from app.database import Base


class AgentJob(Base):
    """A content-production job chained through pipeline stages (Doc 230).

    Status flow: running -> awaiting_approval -> approved
                 running -> failed (audit revisions exhausted / stage error)
                 any active status -> cancelled
    """

    __tablename__ = "agent_jobs"

    __table_args__ = (
        # One active job per plan, enforced by the database. The application
        # check in create_job_from_plan is a fast path; this index closes the
        # check-then-insert race between two concurrent confirms.
        Index(
            "uq_agent_jobs_active_plan",
            "source_plan_id",
            unique=True,
            postgresql_where=text(
                "source_plan_id IS NOT NULL AND status IN ('running', 'awaiting_approval')"
            ),
            sqlite_where=text("source_plan_id IS NOT NULL AND status IN ('running', 'awaiting_approval')"),
        ),
    )

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(500), nullable=False)
    request = Column(Text, nullable=False)
    brand = Column(String(50))
    content_type = Column(String(100))
    status = Column(String(30), nullable=False, default="running", index=True)
    revision_count = Column(Integer, nullable=False, default=0)
    max_revisions = Column(Integer, nullable=False, default=2)
    notes = Column(Text)
    # Set when this job was started from an approved Doc 153 full plan. The
    # writer and auditor read that plan directly instead of the router brief,
    # and the handoff gate refuses any plan that is not ``approved``.
    #
    # No ORM ForeignKey here: analysis models use their own declarative Base
    # (``app.models.analysis``), so a cross-Base ForeignKey cannot be resolved
    # in tests that create each Base's tables separately. The database-level
    # constraint is added by migration ``0031_job_source_plan``.
    source_plan_id = Column(Uuid(as_uuid=True), nullable=True, index=True)
    created_by = Column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = Column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC)
    )


class JobStage(Base):
    """One pipeline stage of a job, linked to the agent task executing it."""

    __tablename__ = "job_stages"

    __table_args__ = (
        # Idempotency backstop (Fix 5B): one sequence per job. A crashed /
        # redelivered worker task that re-runs _dispatch_stage for the same
        # (job, sequence) cannot silently create a duplicate stage row — the
        # INSERT fails instead, so the pipeline stays on the original chain.
        UniqueConstraint("job_id", "sequence", name="uq_job_stages_job_sequence"),
    )

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(
        Uuid(as_uuid=True), ForeignKey("agent_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence = Column(Integer, nullable=False)
    agent_type = Column(String(50), nullable=False)
    task_id = Column(Uuid(as_uuid=True), ForeignKey("agent_tasks.id"), nullable=True)
    status = Column(String(20), nullable=False, default="pending")
    feedback = Column(Text)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
