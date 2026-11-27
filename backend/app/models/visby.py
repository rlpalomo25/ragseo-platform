"""Visby AI-visibility snapshots: sampled estimates, never GSC/GA4 facts.

Every import is append-only and export-scoped. AI answers are volatile, so each
snapshot carries prompt/competitor set versions, sample size and methodology
markers. Perplexity/Copilot are traffic sources here, not visibility engines.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON, Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Uuid,
    UniqueConstraint,
)

from app.database import Base
from app.models.external import ProvenanceMixin


def _now():
    return datetime.now(UTC)


class _VisbyMixin(ProvenanceMixin):
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_export_id = Column(
        Uuid(as_uuid=True), ForeignKey("external_exports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sync_run_id = Column(
        Uuid(as_uuid=True), ForeignKey("api_sync_runs.id", ondelete="SET NULL"), index=True
    )
    observed_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    ingested_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    source_kind = Column(String(20), nullable=False)  # prompt_csv | mcp_summary
    methodology_version = Column(String(40))


class VisbyProject(_VisbyMixin, Base):
    __tablename__ = "visby_projects"

    workspace_id = Column(String(100), nullable=False, index=True)
    project_id = Column(String(100), nullable=False, index=True)
    domain = Column(String(255), nullable=False, index=True)
    brand = Column(String(255))
    engines = Column(JSON)
    engine_set_version = Column(String(64), index=True)
    language = Column(String(20))
    location = Column(String(50))


class VisbyPromptSetVersion(_VisbyMixin, Base):
    __tablename__ = "visby_prompt_set_versions"

    project_id = Column(String(100), nullable=False, index=True)
    version = Column(String(64), nullable=False, index=True)
    activated_at = Column(DateTime(timezone=True))
    checksum = Column(String(64))
    archived_prompt_count = Column(Integer, nullable=False, default=0)


class VisbyPrompt(_VisbyMixin, Base):
    __tablename__ = "visby_prompts"

    project_id = Column(String(100), nullable=False, index=True)
    prompt_id = Column(String(100), nullable=False, index=True)
    text = Column(String(1000), nullable=False)
    funnel_stage = Column(String(50))
    tags = Column(JSON)
    is_branded = Column(Boolean, nullable=False, default=False)
    language = Column(String(20))
    location = Column(String(50))
    prompt_set_version = Column(String(64), index=True)
    first_seen_at = Column(DateTime(timezone=True))
    archived_at = Column(DateTime(timezone=True))


class VisbyObservation(_VisbyMixin, Base):
    __tablename__ = "visby_observations"
    __table_args__ = (
        UniqueConstraint(
            "source_export_id", "project_id", "prompt_id", "engine", "observed_at", "run_index",
            name="uq_visby_observation",
        ),
    )

    project_id = Column(String(100), nullable=False, index=True)
    prompt_id = Column(String(100), nullable=False, index=True)
    engine = Column(String(50), nullable=False, index=True)
    run_index = Column(Integer, nullable=False, default=1)
    visibility_score = Column(Float)  # NULL is unknown, never a measured zero
    mentioned = Column(Boolean)
    mention_count = Column(Integer)
    position = Column(Float)
    sentiment = Column(String(50))
    intent = Column(String(50))
    answers_analyzed = Column(Integer)
    answer_text_hash = Column(String(64))
    model_version_hint = Column(String(100))
    prompt_set_version = Column(String(64), index=True)
    competitor_set_version = Column(String(64), index=True)


class VisbyBrandMention(_VisbyMixin, Base):
    __tablename__ = "visby_brand_mentions"

    observation_id = Column(
        Uuid(as_uuid=True), ForeignKey("visby_observations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    brand_name = Column(String(255), nullable=False)
    is_own_brand = Column(Boolean, nullable=False, default=False)
    mention_position = Column(Integer)
    sentiment = Column(String(50))


class VisbyCitation(_VisbyMixin, Base):
    __tablename__ = "visby_citations"

    observation_id = Column(
        Uuid(as_uuid=True), ForeignKey("visby_observations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cited_url = Column(String(1000), nullable=False, index=True)
    cited_domain = Column(String(255), index=True)
    is_own_domain = Column(Boolean, nullable=False, default=False)
    citation_position = Column(Integer)
    source_title = Column(String(500))


class VisbyCompetitorBenchmark(_VisbyMixin, Base):
    __tablename__ = "visby_competitor_benchmarks"

    project_id = Column(String(100), nullable=False, index=True)
    engine = Column(String(50), nullable=False, index=True)
    funnel_stage = Column(String(50))
    competitor_id = Column(String(100), nullable=False, index=True)
    share_of_voice = Column(Float)
    mention_rate = Column(Float)
    avg_position = Column(Float)
    visibility_score = Column(Float)
    competitor_set_version = Column(String(64), index=True)


class VisbyTrafficDaily(_VisbyMixin, Base):
    __tablename__ = "visby_traffic_daily"
    __table_args__ = (
        UniqueConstraint("source_export_id", "domain", "source_engine", "day", name="uq_visby_traffic_day"),
    )

    project_id = Column(String(100), nullable=False, index=True)
    domain = Column(String(255), nullable=False, index=True)
    source_engine = Column(String(50), nullable=False, index=True)  # traffic-only engine
    day = Column(Date, nullable=False, index=True)
    sessions = Column(Integer)
    page_views = Column(Integer)
    conversions = Column(Integer)
    revenue = Column(Float)
    engagement_seconds = Column(Float)


class VisbyMetricDictionary(_VisbyMixin, Base):
    __tablename__ = "visby_metric_dictionary"

    metric_code = Column(String(100), nullable=False, index=True)
    source = Column(String(50), nullable=False)
    unit = Column(String(50))
    grain = Column(String(50))
    denominator = Column(String(100))
    collection_method = Column(String(50))
    caveat = Column(String(500))
