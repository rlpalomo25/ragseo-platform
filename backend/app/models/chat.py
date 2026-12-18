"""Conversational agent threads.

A thread is one user's conversation with one agent profile (analyst / router /
writer / auditor). Chat is read-only advisory except for the writer's explicit
``create_writer_job`` action, which is only a proposal until the user confirms
it through the dedicated endpoint. The stored action columns are what make the
proposal tamper-proof: the confirm route reads the plan id from here, never
from the client.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, Text, Uuid

from app.database import Base


class ChatThread(Base):
    __tablename__ = "chat_threads"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_type = Column(String(20), nullable=False, default="writer")
    # Optional thread-level brand scope so follow-up turns stay on the same
    # brand instead of relying on brand detection from each short message.
    brand = Column(String(50), nullable=True)
    # Optional Zeus mission scope: the article job this conversation is about.
    job_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("agent_jobs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # Optional Zeus Analyst scope: the analysis run + keyword this Clio
    # conversation explains. Set only for analyst threads created from a
    # recommendation; mutually exclusive with job_id in the API layer.
    run_id = Column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    keyword = Column(String(1024), nullable=True)
    domain = Column(String(255), nullable=True)
    title = Column(String(200), nullable=False, default="New chat")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        index=True,
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    thread_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("chat_threads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = Column(String(20), nullable=False)  # user | assistant
    content = Column(Text, nullable=False, default="")
    citations = Column(JSON, nullable=True)
    context_status = Column(JSON, nullable=True)
    model = Column(String(80), nullable=True)
    input_tokens = Column(Integer, nullable=True)
    output_tokens = Column(Integer, nullable=True)
    error = Column(Text, nullable=True)
    # Writer-only action proposal. The payload is validated against the stored
    # approved plan before it is written, and re-validated again on confirm.
    action_type = Column(String(40), nullable=True)
    action_payload = Column(JSON, nullable=True)
    action_status = Column(String(20), nullable=True)  # proposed | created | failed
    action_job_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("agent_jobs.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), index=True)
