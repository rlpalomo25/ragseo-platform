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


# ---------------------------------------------------------------------------
# Doc 153 Phase 2 — Full Execution Plan (SYSTEM_SCHEMAS.md Section 3)
#
# Generated only from a human-approved skeleton (``plan_status ==
# "skeleton_approved"``). Fields marked "locked" below must equal the
# approved skeleton's value exactly — the generator enforces this in Python,
# it is not left to the LLM, per Doc 153's JSON Drift Prevention Rule.
#
# Two doctrine dependencies are not implemented as structured, queryable
# data in this codebase: Docs 430-434 (Knowledge Graph truth/edge IDs) and
# Doc 113 (Citation Resource Bank). Rather than let the LLM invent IDs
# against them, ``required_knowledge_graph`` refs and
# ``citation_resource_assignments[].doc_113_ref`` /
# ``prebuilt_citation_blocks[].canon_truth_ref`` are always stripped to
# empty/null server-side and the gap is recorded in ``doctrine_gaps``. This
# mirrors the "never invent missing metrics" rule applied everywhere else in
# this pipeline. Doc 354 (SOT) is also unimplemented, so ``faq_section``
# carries sourced *questions* only, never written answers (Doc 153 Step 6C).
# ---------------------------------------------------------------------------

Disposition = Literal["covered_on_this_page", "routed_elsewhere", "flagged_gap"]
CompetitorDisposition = Literal["cover_better", "refute", "omit"]
NarrativeRole = Literal[
    "hook", "problem_setup", "mechanism_explanation", "proof", "objection_handling", "conversion_close",
]
SectionPriority = Literal["core", "supporting", "required", "optional"]
MediaPurpose = Literal["explain", "prove", "persuade", "break_tension"]
MediaType = Literal[
    "comparison_diagram", "mechanism_cutaway", "before_after", "infographic",
    "installation_photo", "chart", "diagnostic_illustration",
]

DECISION_AXIS_PENDING = "undefined — pending Karen confirmation"


class BrandVersion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    role: Literal["authority", "premium", "conversion"]


class BrandDeploymentFull(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["multi-brand", "single-brand"]
    brands: list[BrandVersion] = Field(min_length=1)


class BuyerStateFull(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary: Literal[
        "first_time_buyer", "replacement_buyer", "diagnostic_buyer", "comparison_buyer",
    ]
    secondary: str | None = None
    bias_guardrail: str = Field(min_length=1)


class LanguageTranslation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    internal_terms_to_avoid: list[str] = Field(default_factory=list)
    preferred_homeowner_translations: dict[str, str] = Field(default_factory=dict)


class NarrativeAttack(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reader_starting_belief: str = Field(min_length=1)
    reader_hidden_fear: str = Field(min_length=1)
    category_misunderstanding: str = Field(min_length=1)
    standard_to_install: str = Field(min_length=1)
    what_not_to_overemphasize: str = Field(min_length=1)
    final_belief: str = Field(min_length=1)


class AboveFoldFaqFull(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1)
    answer_direction: str = Field(min_length=1)


class TldrBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purpose: Literal["curiosity_hook", "problem_statement", "decision_brief"]
    voice_direction: str = Field(min_length=1)
    bullets: list[str] = Field(min_length=1, max_length=4)
    above_fold_faqs: list[AboveFoldFaqFull] = Field(min_length=1, max_length=3)
    required_elements: list[str] = Field(default_factory=list)
    writing_direction: str = Field(min_length=1)


class RequiredMedia(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: MediaType
    count: int = Field(ge=1)
    purpose: MediaPurpose
    alt_text_direction: str = Field(min_length=1)


class CompetitorHandling(BaseModel):
    model_config = ConfigDict(extra="forbid")

    address_competitors: bool
    approach: Literal["describe_type_not_name", "mechanism_gap", "cost_comparison", "omit"] | None = None
    note: str | None = None


class FieldStoryRequired(BaseModel):
    model_config = ConfigDict(extra="forbid")

    homeowner_observation: str = Field(min_length=1)
    field_reality: str = Field(min_length=1)
    mechanism_translation: str = Field(min_length=1)


class KnowledgeGraphRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc: Literal["430", "431", "432", "433", "434"]
    ref: str = Field(min_length=1)
    purpose: Literal["establish_authority", "provide_proof", "address_objection", "support_claim"]


class H2SectionFull(BaseModel):
    """One structural H2 (Doc 153 Step 1 + Payoff Law + Step 13)."""

    model_config = ConfigDict(extra="forbid")

    h2: str = Field(min_length=1)
    h3_subsections: list[str] = Field(default_factory=list)
    purpose: str = Field(min_length=1)
    word_count_range: str = Field(min_length=1)
    content_direction: str = Field(min_length=1)
    narrative_role: NarrativeRole
    structural_layer: Literal[
        "Tension", "Mechanism", "Proof", "Tension Reset", "Authority", "Resolution", "CTA",
    ]
    emotional_stage: Literal[
        "Clarity", "Concern", "Consequence", "Reassurance", "Control", "Confidence", "Action",
    ]
    strategic_why: str = Field(min_length=1)
    voice_direction: str = Field(min_length=1)
    section_priority: SectionPriority
    # The Payoff Law (Doc 153 Step 1, MANDATORY): every section both closes a
    # loop (``pays_off``) and opens a bigger one (``opens``) for the next.
    pays_off: str = Field(min_length=1)
    opens: str = Field(min_length=1)
    required_media: list[RequiredMedia] = Field(default_factory=list)
    competitor_handling: CompetitorHandling | None = None
    schema_applicable: list[str] = Field(default_factory=list)
    field_story_required: FieldStoryRequired | None = None
    # Always emptied server-side — see module docstring (Docs 430-434 gap).
    required_knowledge_graph: list[KnowledgeGraphRef] = Field(default_factory=list)


class StructureFull(BaseModel):
    model_config = ConfigDict(extra="forbid")

    h1: str = Field(min_length=1)
    tldr: TldrBlock
    h2_sections: list[H2SectionFull] = Field(min_length=1)


class SectionProgressionItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section_h2: str = Field(min_length=1)
    role: NarrativeRole
    what_it_must_establish: str = Field(min_length=1)


class NarrativeRationale(BaseModel):
    model_config = ConfigDict(extra="forbid")

    core_argument: str = Field(min_length=1)
    section_progression: list[SectionProgressionItem] = Field(min_length=1)


class NoveltyLead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    insight: str = Field(min_length=1)
    placement_h2: str = Field(min_length=1)


class KeywordThemeDisposition(BaseModel):
    """Doc 153 Keyword Bundle Mapping (MANDATORY)."""

    model_config = ConfigDict(extra="forbid")

    theme: str = Field(min_length=1)
    disposition: Disposition
    note: str = Field(min_length=1)
    strategist_added: bool = False


class CompetitorCoveragePoint(BaseModel):
    """Doc 153 Step 0D Competitor Coverage Map."""

    model_config = ConfigDict(extra="forbid")

    point: str = Field(min_length=1)
    disposition: CompetitorDisposition
    owning_section: str | None = None
    signal: str | None = None
    point_type: Literal["solution_alternative"] | None = None

    @model_validator(mode="after")
    def refute_requires_signal(self) -> "CompetitorCoveragePoint":
        if self.disposition == "refute" and not (self.signal or "").strip():
            raise ValueError("A 'refute' competitor point must carry a 'signal'")
        return self


class ExistingContentCheck(BaseModel):
    """Doc 153 Step 0B — "no existing content found" is a valid, stated result."""

    model_config = ConfigDict(extra="forbid")

    already_owned: list[str] = Field(default_factory=list)
    must_not_contradict: list[str] = Field(default_factory=list)
    link_instead_of_explain: list[str] = Field(default_factory=list)
    summary: str = Field(min_length=1)


class ImageBudget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: int = Field(ge=0)
    target_body_words: int = Field(ge=0)
    competitor_avg_images: float = Field(ge=0)
    page_type_floor: int = Field(ge=0)


class ImageRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    placement_section: str = Field(min_length=1)
    type: MediaType
    count: int = Field(ge=1)
    purpose: MediaPurpose
    alt_text_direction: str = Field(min_length=1)


class MediaPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_budget: ImageBudget
    image_style_note: str = Field(min_length=1)
    images_required: list[ImageRequirement] = Field(default_factory=list)


class CitationBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    type: Literal["definition", "comparison", "failure", "mechanism"]
    location: str = Field(min_length=1)
    plain_language_statement: str = Field(min_length=1)
    extractable: bool


class CitationIntentMap(BaseModel):
    model_config = ConfigDict(extra="forbid")

    blocks: list[CitationBlock] = Field(default_factory=list)
    minimum_required: int = Field(ge=0)


class CitationResourceAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assignment_id: str = Field(min_length=1)
    section: str = Field(min_length=1)
    citation_block_id: str = Field(min_length=1)
    # Always nulled server-side — Doc 113 is not structured data here.
    doc_113_ref: str | None = None
    usage_note: str = Field(min_length=1)


class PrebuiltCitationBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    type: Literal["definition", "comparison", "failure", "mechanism"]
    placement_section: str = Field(min_length=1)
    # Always nulled server-side — Docs 430/433/434 are not structured data here.
    canon_truth_ref: str | None = None
    answer_format_pattern: str = Field(min_length=1)
    exact_statement: str = Field(min_length=1)
    doc_113_refs: list[str] = Field(default_factory=list)
    brand_applies_to: str = Field(min_length=1)

    @field_validator("exact_statement")
    @classmethod
    def max_four_sentences(cls, value: str) -> str:
        sentence_count = len([s for s in re_split_sentences(value) if s.strip()])
        if sentence_count > 4:
            raise ValueError("prebuilt_citation_blocks exact_statement must not exceed 4 sentences")
        return value


class SchemaRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["FAQ", "HowTo", "Article", "Product", "LocalBusiness", "BreadcrumbList", "VideoObject"]
    placement: str = Field(min_length=1)
    key_properties: list[str] = Field(default_factory=list)
    purpose: str = Field(min_length=1)


class SchemaPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    required_schemas: list[SchemaRequirement] = Field(min_length=1)
    notes: str | None = None


class TrustPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    placement: Literal["early", "mid", "late"]
    purpose: Literal["credibility", "proof", "myth_breaking", "decision_reinforcement"]
    type: Literal["engineering_insight", "field_experience", "data_backed"]
    content_direction: str = Field(min_length=1)


class TrustCalloutPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    points: list[TrustPoint] = Field(default_factory=list)
    minimum_required: int = Field(ge=0)


class CtaSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    placement: str = Field(min_length=1)
    type: Literal["soft", "medium", "hard"]
    intent: Literal["education", "comparison", "conversion"]
    language_direction: str = Field(min_length=1)


class SecondaryCta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    placement: str = Field(min_length=1)
    type: str = Field(min_length=1)
    intent: str = Field(min_length=1)


class CtaPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary_cta: CtaSpec
    secondary_ctas: list[SecondaryCta] = Field(default_factory=list)


class AegisGuardian(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    problem: str = Field(min_length=1)
    mechanism: str = Field(min_length=1)
    outcome: str = Field(min_length=1)


class ZeroClickElement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["interactive_tool", "hyperlocal_diagnostic", "gated_data", "faq_block"]
    description: str = Field(min_length=1)
    placement: str = Field(min_length=1)


class MultiVersionEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    brand: str = Field(min_length=1)
    role: str = Field(min_length=1)
    tone_adjustment: str = Field(min_length=1)
    emphasis_shift: str = Field(min_length=1)


class MultiVersionPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    required: bool
    versions: list[MultiVersionEntry] = Field(default_factory=list)


class ExecutionTargetsFull(BaseModel):
    model_config = ConfigDict(extra="forbid")

    min_citation_blocks: int = Field(ge=0)
    min_trust_points: int = Field(ge=0)
    min_ctas: int = Field(ge=0)
    trust_level: Literal["low", "medium", "high"]
    word_count_min: int = Field(ge=0)
    word_count_max: int = Field(ge=0)
    page_type_compliance: str = Field(min_length=1)


class InternalLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    placement: str = Field(min_length=1)
    target_url: str = Field(min_length=1)
    anchor_text: str = Field(min_length=1)
    purpose: str = Field(min_length=1)


class InternalLinkingPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    links: list[InternalLink] = Field(default_factory=list)
    minimum_required: int = 2


class RequiredEntity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    type: Literal["brand", "product", "technology", "concept"]
    placement: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class EntityEnforcement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    required_entities: list[RequiredEntity] = Field(default_factory=list)


class CitationPriority(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary: str | None = None
    secondary: list[str] = Field(default_factory=list)


class HonestyConstraint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str = Field(min_length=1)
    internal_truth: str = Field(min_length=1)
    public_handling: str = Field(min_length=1)


class ProofEntityOwnership(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_entity: str = Field(min_length=1)
    preferred_stat_block: str = Field(min_length=1)


class FaqQuestion(BaseModel):
    """Doc 153 Step 6B — sourced question list. No answers (Doc 354 unimplemented)."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1)
    source: str = Field(min_length=1)
    answer_direction: str = Field(min_length=1)
    strategist_added: bool = False


class FullExecutionPlan(BaseModel):
    """Doc 153 Phase 2 — Structured JSON (SYSTEM_SCHEMAS.md Section 3)."""

    model_config = ConfigDict(extra="forbid")

    plan_id: str = Field(min_length=1)
    directive_id: str = Field(min_length=1)
    keyword: str = Field(min_length=1)
    brand_deployment: BrandDeploymentFull
    page_type: PageType
    page_subtype: PageSubtype
    page_classification: Literal["source-of-truth", "brand-conversion"]
    win_vector: str = Field(min_length=1)
    content_angle: str = Field(min_length=1)
    intent_verdict: str = Field(min_length=1)
    archetype_primary: Archetype
    archetype_secondary: Archetype | None = None
    # Fixed per Doc 153 line 99 — not defined anywhere in the doc chain yet;
    # the generator overwrites whatever the LLM returns here (see module
    # docstring and full_plan.py).
    decision_axis: str = DECISION_AXIS_PENDING
    intake_override_used: bool = False
    buyer_state: BuyerStateFull
    language_translation: LanguageTranslation
    narrative_attack: NarrativeAttack
    structure: StructureFull
    narrative_rationale: NarrativeRationale
    novelty_lead: NoveltyLead | None = None
    sequence_deviation: str | None = None
    keyword_bundle_mapping: list[KeywordThemeDisposition] = Field(default_factory=list)
    competitor_coverage_map: list[CompetitorCoveragePoint] = Field(default_factory=list)
    existing_content_check: ExistingContentCheck
    canonical_url: str | None = None
    media_plan: MediaPlan
    citation_intent_map: CitationIntentMap
    citation_resource_assignments: list[CitationResourceAssignment] = Field(default_factory=list)
    prebuilt_citation_blocks: list[PrebuiltCitationBlock] = Field(default_factory=list)
    schema_plan: SchemaPlan
    trust_callout_plan: TrustCalloutPlan
    cta_plan: CtaPlan
    aegis_guardians: list[AegisGuardian] = Field(default_factory=list)
    zero_click_element: ZeroClickElement | None = None
    multi_version_plan: MultiVersionPlan | None = None
    execution_targets: ExecutionTargetsFull
    internal_linking_plan: InternalLinkingPlan
    entity_enforcement: EntityEnforcement
    citation_priority: CitationPriority
    prohibited_moves: list[str] = Field(min_length=1)
    honesty_constraints: list[HonestyConstraint] = Field(default_factory=list)
    proof_entity_ownership: ProofEntityOwnership | None = None
    faq_section: list[FaqQuestion] = Field(default_factory=list)
    # Explicit record of doctrine dependencies this generator cannot resolve
    # (Docs 430-434, Doc 113, Doc 354) — never silently drop data, say so.
    doctrine_gaps: list[str] = Field(default_factory=list)
    created_date: str = Field(min_length=1)

    @field_validator("keyword")
    @classmethod
    def normalize_keyword(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("prohibited_moves")
    @classmethod
    def clean_prohibited(cls, values: list[str]) -> list[str]:
        cleaned = [v.strip() for v in values if v.strip()]
        if not cleaned:
            raise ValueError("prohibited_moves must not be empty")
        return cleaned


def re_split_sentences(text: str) -> list[str]:
    import re

    return re.split(r"(?<=[.!?])\s+", text.strip())
