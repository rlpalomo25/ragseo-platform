"""Doc 306 Router Decision validation schemas."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


Intent = Literal[
    "broad_problem",
    "evaluation_aware",
    "brand_evaluation",
    "replacement_intent",
    "diagnostic_current_owner",
    "b2b",
    "internal",
]
DeploymentMode = Literal["multi-brand", "single-brand"]


class RouterDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intel_pack_id: str
    keyword: str
    intent: Intent
    buyer_state: str = Field(min_length=1)
    evaluation_state: str = Field(min_length=1)
    brand: str = Field(min_length=1)
    page_type: str = Field(min_length=1)
    deployment_mode: DeploymentMode
    deployment_reason: str = Field(min_length=1)
    routing_signal_group: str = Field(min_length=1)
    canonical_url: str = Field(min_length=1)
    cannibalization_status: Literal["clear", "review_required", "conflict"] 
    next_agent: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    reasoning: str = Field(min_length=1)
    requires_human_review: bool

    @field_validator("keyword")
    @classmethod
    def normalize_keyword(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("canonical_url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        if not value.startswith("/"):
            raise ValueError("canonical_url must be an internal path")
        return value


class RouterDecisionBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    router_schema_version: Literal["1.0"]
    decisions: list[RouterDecision]

    @model_validator(mode="after")
    def require_decisions(self) -> "RouterDecisionBatch":
        if not self.decisions:
            raise ValueError("Router Decision batch requires at least one decision")
        return self


class RouterDecisionResponse(BaseModel):
    run_id: str
    status: Literal["generated", "partial", "rejected", "unavailable"]
    batch: RouterDecisionBatch | None = None
    validation_errors: list[dict] = []
    doctrine_provenance: list[dict] = []
