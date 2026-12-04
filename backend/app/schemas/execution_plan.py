"""Doc 153 Execution Plan validation schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


PageType = Literal["pillar", "cluster", "local"]
PageMapMatchStatus = Literal[
    "matched",
    "new_page",
    "cannibalization_risk",
    "review_required",
]
PageSubtype = Literal[
    "guide_pillar",
    "technology_architecture_pillar",
    "early_resolution_pillar",
    "local_geographic",
    "mechanism",
    "comparison",
    "pricing",
    "symptom",
    "installation",
    "faq",
    "b2b",
    "unresolved",
]
PlanStatus = Literal[
    "skeleton",
    "skeleton_approved",
    "generated",
    "partial",
    "rejected",
    "pending_sot",
    "approved",
]
Archetype = Literal[
    "explainer",
    "diagnostic",
    "myth_buster",
    "comparison",
    "buyer_guide",
    "problem_escalation",
    "mechanism_deep_dive",
    "scenario_narrative",
    "framework",
    "data_breakdown",
    "failure_analysis",
    "evolution_story",
]


class H2Skeleton(BaseModel):
    model_config = ConfigDict(extra="forbid")

    h2: str = Field(min_length=1)
    h3_subsections: list[str] = Field(default_factory=list)
    narrative_role: str = Field(min_length=1)
    keyword_target: str | None = None
    strategic_why: str = Field(min_length=1)


class ExecutionPlanSkeleton(BaseModel):
    """Phase 1 skeleton: the direction checkpoint before full plan generation."""
    model_config = ConfigDict(extra="forbid")

    intent_verdict: str = Field(min_length=1)
    page_type: PageType
    page_subtype: PageSubtype
    archetype_primary: Archetype
    archetype_secondary: Archetype | None = None
    h1: str = Field(min_length=1)
    meta_title: str = Field(min_length=1, max_length=60)
    win_vector: str = Field(min_length=1)
    content_angle: str = Field(min_length=1)
    key_takeaways: list[str] = Field(min_length=4, max_length=4)
    above_fold_faqs: list[str] = Field(min_length=1, max_length=3)
    h2_sections: list[H2Skeleton] = Field(min_length=1)
    primary_keyword: str = Field(min_length=1)
    secondary_keywords: list[str] = Field(default_factory=list)
    existing_content_check: str = Field(min_length=1)
    # Page Map resolution (Doc 153 Step 0 / Step 0B). The matcher fills these
    # deterministically after validation; the LLM is not asked to invent them.
    canonical_url: str | None = None
    page_map_status: PageMapMatchStatus | None = None
    page_map_match: dict | None = None
    open_questions: list[str] = Field(default_factory=list)

    @field_validator("primary_keyword")
    @classmethod
    def normalize_keyword(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("key_takeaways", "above_fold_faqs", "open_questions")
    @classmethod
    def clean_list(cls, values: list[str]) -> list[str]:
        return [v.strip() for v in values if v.strip()]


class ExecutionPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategic_directive_id: str = Field(min_length=1)
    execution_plan_id: str = Field(min_length=1)
    keyword: str = Field(min_length=1)
    plan_status: PlanStatus
    page_type: PageType
    page_subtype: PageSubtype
    brand: str = Field(min_length=1)
    brand_deployment_mode: Literal["multi-brand", "single-brand"]
    skeleton: ExecutionPlanSkeleton | None = None
    full_plan_payload: dict | None = None
    canonical_url: str | None = None
    page_map_status: PageMapMatchStatus | None = None
    page_map_match: dict | None = None
    requires_human_review: bool
    human_approval_status: Literal["pending", "approved", "rejected", "not_required"] = "pending"
    confidence: float = Field(ge=0, le=1)
    rejection_reasons: list[str] = Field(default_factory=list)

    @field_validator("keyword")
    @classmethod
    def normalize_keyword(cls, value: str) -> str:
        return value.strip().lower()


class ExecutionPlanBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    execution_plan_schema_version: Literal["1.0"]
    plans: list[ExecutionPlan]

    @model_validator(mode="after")
    def require_plans(self) -> "ExecutionPlanBatch":
        if not self.plans:
            raise ValueError("Execution Plan batch requires at least one plan")
        return self


class ExecutionPlanResponse(BaseModel):
    run_id: str
    status: Literal["generated", "partial", "rejected", "unavailable"]
    batch: ExecutionPlanBatch | None = None
    validation_errors: list[dict] = []
    doctrine_provenance: list[dict] = []
    source_snapshot: dict = {}
