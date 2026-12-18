"""Persisted keyword bundles generated from an analysis run."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.analysis import Base


class KeywordBundle(Base):
    __tablename__ = "keyword_bundles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain: Mapped[str] = mapped_column(String(255), nullable=False)
    brand: Mapped[str] = mapped_column(String(50), nullable=False)
    main_keyword: Mapped[str] = mapped_column(String(1024), nullable=False)
    intent_family: Mapped[str] = mapped_column(String(50), nullable=False)
    page_type: Mapped[str] = mapped_column(String(30), nullable=False, default="cluster")
    page_subtype: Mapped[str] = mapped_column(String(50), nullable=False, default="mechanism")
    bundle_score: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False, default="low")
    page_map_status: Mapped[str] = mapped_column(String(40), nullable=False, default="review_required")
    requires_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    method: Mapped[str] = mapped_column(String(40), nullable=False, default="deterministic_fallback")
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)

    members: Mapped[list["KeywordBundleMember"]] = relationship(
        "KeywordBundleMember", cascade="all, delete-orphan", order_by="KeywordBundleMember.evidence_score.desc()"
    )


class KeywordBundleMember(Base):
    __tablename__ = "keyword_bundle_members"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    bundle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("keyword_bundles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    keyword: Mapped[str] = mapped_column(String(1024), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="cluster")
    evidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    evidence: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    rank_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    search_volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_note: Mapped[str | None] = mapped_column(Text, nullable=True)
