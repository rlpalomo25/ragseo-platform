"""Doc 300 Intel Pack validation schemas."""

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

KeywordType = Literal["brand", "category", "feature", "cost", "mechanism"]
ClusterRole = Literal["pillar_support", "comparison", "core", "problem"]
RevenueSignal = Literal["high", "medium", "low"]
VolumeTrend = Literal["up", "down", "stable"]
DataConfidence = Literal["high", "medium", "low"]
BatchPriority = Literal["revenue", "strategic", "growth"]
DeploymentMode = Literal["multi-brand", "single-brand"]
OpportunityType = Literal["pillar_improvement", "cluster_expansion"]
Seasonality = Literal["evergreen", "seasonal"]
RecommendedAction = Literal[
    "new_cluster_article",
    "targeted_improvement",
    "substantial_refresh",
    "justified_supporting_article",
    "defer_monitor",
]

# A decimal point ("position 8.4") is not a sentence break, so only split when
# terminal punctuation is followed by whitespace or end of string.
_SENTENCE_END = re.compile(r"[.!?]+(?=\s|$)")


def _sentence_count(value: str) -> int:
    return len([part for part in _SENTENCE_END.split(value) if part.strip()])


class BrandDeploymentRecommendation(BaseModel):
    mode: DeploymentMode
    reason: str = Field(min_length=1)


class IntelPack(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intel_pack_id: str
    keyword: str
    keyword_type: KeywordType
    opportunity_type: OpportunityType
    seasonality: Seasonality
    recommended_action: RecommendedAction
    priority_rank: int = Field(ge=1)
    win_vector: str
    pillar_alignment: str
    cluster_role: ClusterRole
    revenue_signal: RevenueSignal
    revenue_justification: str
    search_volume: str
    volume_trend: VolumeTrend
    competitive_gap: str
    top_competitor: str
    data_confidence: DataConfidence
    brand_deployment_recommendation: BrandDeploymentRecommendation
    requires_human_review: bool
    human_review_reason: str | None = None
    created_date: str

    @field_validator("keyword")
    @classmethod
    def normalize_keyword(cls, value: str) -> str:
        value = value.strip().lower()
        if not value:
            raise ValueError("keyword must not be empty")
        return value

    @field_validator("intel_pack_id")
    @classmethod
    def validate_pack_id(cls, value: str) -> str:
        if not re.fullmatch(r"INT-[a-z0-9-]+-\d{8}-\d{2}", value):
            raise ValueError("intel_pack_id must match INT-[keyword-slug]-[YYYYMMDD]-NN")
        return value

    @field_validator("win_vector")
    @classmethod
    def validate_win_vector(cls, value: str) -> str:
        if _sentence_count(value) > 2:
            raise ValueError("win_vector must contain at most two sentences")
        return value.strip()

    @field_validator("revenue_justification", "competitive_gap")
    @classmethod
    def validate_single_sentence(cls, value: str) -> str:
        if _sentence_count(value) > 1:
            raise ValueError("field must contain at most one sentence")
        return value.strip()

    @field_validator("search_volume")
    @classmethod
    def validate_search_volume(cls, value: str) -> str:
        if not re.fullmatch(r"(?:\d[\d,]*|N/A) searches/month", value.strip()):
            raise ValueError("search_volume must use 'X searches/month' or 'N/A searches/month'")
        return value.strip()

    @field_validator("created_date")
    @classmethod
    def validate_date(cls, value: str) -> str:
        date.fromisoformat(value)
        return value

    @model_validator(mode="after")
    def validate_human_review_reason(self) -> "IntelPack":
        if self.requires_human_review and not (self.human_review_reason or "").strip():
            raise ValueError("human_review_reason is required when requires_human_review is true")
        return self


class IntelPackBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    batch_id: str
    batch_priority: BatchPriority
    schema_version: Literal["1.0"]
    created_date: str
    intel_packs: list[IntelPack]

    @field_validator("batch_id")
    @classmethod
    def validate_batch_id(cls, value: str) -> str:
        if not re.fullmatch(r"BATCH-\d{8}-\d{2}", value):
            raise ValueError("batch_id must match BATCH-[YYYYMMDD]-NN")
        return value

    @field_validator("created_date")
    @classmethod
    def validate_batch_date(cls, value: str) -> str:
        date.fromisoformat(value)
        return value

    @model_validator(mode="after")
    def validate_exactly_two(self) -> "IntelPackBatch":
        if len(self.intel_packs) != 2:
            raise ValueError("Doc 300 requires exactly two Intel Pack objects")
        expected = [1, 2]
        ranks = [pack.priority_rank for pack in self.intel_packs]
        if ranks != expected:
            raise ValueError(f"priority_rank must match array order {expected}, got {ranks}")
        if self.intel_packs[0].requires_human_review is False:
            return self
        return self


class IntelPackBatchResponse(IntelPackBatch):
    status: Literal["generated", "partial", "rejected", "approved"]
    run_id: str
    validation_errors: list[dict] = []
    doctrine_provenance: list[dict] = []
    source_snapshot: dict = {}
