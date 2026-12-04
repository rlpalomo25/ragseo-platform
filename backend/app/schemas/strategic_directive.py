"""Doc 304 Strategist validation schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


DirectiveType = Literal[
    "create_new_page",
    "improve_existing_page",
    "consolidate_pages",
    "review_required",
]


class StrategicDirective(BaseModel):
    model_config = ConfigDict(extra="forbid")

    router_decision_id: str = Field(min_length=1)
    strategic_directive_id: str = Field(min_length=1)
    keyword: str = Field(min_length=1)
    directive_type: DirectiveType
    priority: int = Field(ge=1)
    business_objective: str = Field(min_length=1)
    content_angle: str = Field(min_length=1)
    target_audience: str = Field(min_length=1)
    recommended_asset: str = Field(min_length=1)
    evidence_requirements: list[str] = Field(min_length=1)
    prohibited_claims: list[str] = Field(default_factory=list)
    handoff_agent: Literal["architect", "writer", "human-review"] = "architect"
    confidence: float = Field(ge=0, le=1)
    requires_human_review: bool

    @field_validator("keyword")
    @classmethod
    def normalize_keyword(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("evidence_requirements", "prohibited_claims")
    @classmethod
    def clean_list(cls, values: list[str]) -> list[str]:
        return [value.strip() for value in values if value.strip()]


class StrategicDirectiveBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategist_schema_version: Literal["1.0"]
    directives: list[StrategicDirective]

    @model_validator(mode="after")
    def require_directives(self) -> "StrategicDirectiveBatch":
        if not self.directives:
            raise ValueError("Strategic Directive batch requires at least one directive")
        return self


class StrategicDirectiveResponse(BaseModel):
    run_id: str
    status: Literal["generated", "partial", "rejected", "unavailable"]
    batch: StrategicDirectiveBatch | None = None
    validation_errors: list[dict] = []
    doctrine_provenance: list[dict] = []
    source_snapshot: dict = {}
