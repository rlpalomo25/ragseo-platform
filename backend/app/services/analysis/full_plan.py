"""Doc 153 Phase 2: full execution plan generation from a skeleton_approved item.

Phase 1 (``execution_planner.py``) produces the direction-checkpoint skeleton
(Doc 153 Step 0C) for the whole run in one batch call. Phase 2 is different on
purpose: it runs **per plan**, **only** once a human has approved that plan's
skeleton (``plan_status == "skeleton_approved"``), and it anchors tightly to
what was approved — Doc 153's "JSON Drift Prevention Rule" says the JSON must
reflect the plan as approved, so every locked field (h1, win_vector,
content_angle, intent_verdict, archetype, page_type/subtype, the H2 headings
and their order) is verified against the approved skeleton in Python, not left
to the LLM's discretion.

Doc 113 (Citation Resource Bank) and Docs 430-434 (Knowledge Graph) are
loaded into the prompt so the plan can cite them. Every reference the model
returns is then verified against the loaded text in Python: a Doc 113 ref must
name a real Doc 113 section or appear verbatim in it, and a Knowledge Graph or
canon-truth ref must appear verbatim in the doc it points to. Anything else is
removed and listed in ``doctrine_gaps`` ("never invent missing evidence"). If
those docs are not in the corpus, every reference into them is stripped.
Doc 354 (SOT) is also unimplemented, so
``faq_section`` carries sourced *questions* only, never written answers (Doc
153 Step 6C) — a successfully generated full plan lands in ``pending_sot``,
not writer-ready, until that round trip exists.

On any failure — LLM unavailable, invalid JSON, schema validation, or the
mechanical checks below — this module does **not** synthesize a templated
full plan the way Phase 1's skeleton fallback does. A schema-valid fake full
plan is exactly the false success this pipeline is built to avoid; it leaves
``full_plan_payload`` untouched and ``plan_status`` unchanged so the attempt
can be retried.
"""

from __future__ import annotations

import json
import logging
import math
import re
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models import ExecutionPlanBatch as ExecutionPlanBatchModel
from app.models import ExecutionPlanItem, StrategicDirective
from app.schemas.execution_plan import DECISION_AXIS_PENDING, FullExecutionPlan
from app.services.agents.llm_output import extract_json, generate_validated
from app.services.analysis.execution_planner import (
    _collect_serp_intelligence,
    is_fallback_skeleton,
)
from app.services.doctrine import get_doc, load_governing_docs
from app.services.llm_client import call_llm

logger = logging.getLogger(__name__)

PAGE_TYPE_DOCS = {"pillar": "160", "cluster": "161", "local": "162"}
PAGE_TYPE_FLOOR = {"pillar": 3, "cluster": 2, "local": 1}

DOCTRINE_GAP_NOTE = (
    "Canon gap: Doc 113 (Citation Resource Bank) or Docs 430-434 (Knowledge "
    "Graph) are not in the doctrine corpus; references into a missing doc "
    "were removed."
)


class _MechanicalPlanError(ValueError):
    """Doc 153 mechanical checks failed; carries the messages for the plan record."""

    def __init__(self, messages: list[str]):
        super().__init__("Doc 153 mechanical checks failed:\n" + "\n".join(f"- {m}" for m in messages))
        self.messages = messages


class FullPlanGateError(ValueError):
    """Raised when a plan is not eligible for Phase 2 generation (→ HTTP 409)."""


def check_full_plan_gate(plan: ExecutionPlanItem) -> None:
    if plan.plan_status != "skeleton_approved":
        raise FullPlanGateError(
            f"Execution plan is '{plan.plan_status}', not 'skeleton_approved'. "
            "Approve the skeleton (Doc 153 Step 0C) before generating the full plan."
        )
    if plan.brand == "assigned-brand-review":
        raise FullPlanGateError(
            "Brand is unresolved ('assigned-brand-review') — this skeleton came "
            "from the deterministic fallback, not a real direction checkpoint. "
            "Re-run the analysis once the LLM is available before approving and "
            "generating a full plan."
        )
    if not plan.skeleton:
        raise FullPlanGateError(
            "No skeleton recorded for this plan. Approve a real skeleton "
            "before generating the full plan."
        )
    if is_fallback_skeleton(plan.skeleton):
        raise FullPlanGateError(
            "Skeleton is a deterministic fallback placeholder (a single "
            "'Overview' section), not a real direction checkpoint. Re-run the "
            "analysis once the LLM is available, get a real skeleton approved, "
            "then retry."
        )


# ---------------------------------------------------------------------------
# Doctrine + evidence
# ---------------------------------------------------------------------------

CITATION_DOCS = ["113", "430", "431", "432", "433", "434"]


def _load_full_plan_doctrine(db: DBSession, page_type: str) -> tuple[str, list[dict]]:
    page_doc = PAGE_TYPE_DOCS.get(page_type, "161")
    doc_numbers = ["153", "193", "155", "141", "144", page_doc, *CITATION_DOCS]
    # Phase 2 needs the doctrine's Steps 1-17 and its rejection rules, not
    # just Step 0-0D, so it must not truncate. Doc 153 alone is ~183k chars.
    return load_governing_docs(db, doc_numbers, max_chars_each=get_settings().agent_doc_max_chars)


def _citation_doc_texts(db: DBSession) -> dict[str, str]:
    texts: dict[str, str] = {}
    for num in CITATION_DOCS:
        doc = get_doc(db, num)
        if doc and doc.content:
            texts[num] = doc.content
    return texts


_OUTPUT_TEMPLATE = """Return a single JSON object (not a list) with exactly these
top-level keys: plan_id, directive_id, keyword, brand_deployment, page_type,
page_subtype, page_classification, win_vector, content_angle, intent_verdict,
archetype_primary, archetype_secondary, decision_axis, intake_override_used,
buyer_state, language_translation, narrative_attack, structure,
narrative_rationale, novelty_lead, sequence_deviation, keyword_bundle_mapping,
competitor_coverage_map, existing_content_check, canonical_url, media_plan,
citation_intent_map, citation_resource_assignments, prebuilt_citation_blocks,
schema_plan, trust_callout_plan, cta_plan, aegis_guardians, zero_click_element,
multi_version_plan, execution_targets, internal_linking_plan,
entity_enforcement, citation_priority, prohibited_moves, honesty_constraints,
proof_entity_ownership, faq_section, doctrine_gaps, created_date.

Key shapes (see SYSTEM_SCHEMAS.md Section 3 for the full canonical detail):
- brand_deployment: {"mode": "multi-brand|single-brand", "brands": [{"name","role"}]}
- buyer_state: {"primary","secondary","bias_guardrail"}
- language_translation: {"internal_terms_to_avoid": [...], "preferred_homeowner_translations": {...}}
- narrative_attack: {"reader_starting_belief","reader_hidden_fear","category_misunderstanding","standard_to_install","what_not_to_overemphasize","final_belief"}
- structure: {"h1", "tldr": {"purpose","voice_direction","bullets"(<=4),"above_fold_faqs":[{"question","answer_direction"}](<=3),"required_elements","writing_direction"}, "h2_sections": [{
    "h2","h3_subsections","purpose","word_count_range","content_direction",
    "narrative_role","structural_layer","emotional_stage","strategic_why",
    "voice_direction","section_priority","pays_off","opens",
    "required_media":[{"type","count","purpose","alt_text_direction"}],
    "competitor_handling":{"address_competitors","approach","note"} or null,
    "schema_applicable":[...], "field_story_required":{"homeowner_observation","field_reality","mechanism_translation"} or null,
    "required_knowledge_graph": []  <- always empty, see constraints
  }]}
- narrative_rationale: {"core_argument","section_progression":[{"section_h2","role","what_it_must_establish"}]}
- novelty_lead: {"insight","placement_h2"} or null
- keyword_bundle_mapping: [{"theme","disposition":"covered_on_this_page|routed_elsewhere|flagged_gap","note","strategist_added"}]
- competitor_coverage_map: [{"point","disposition":"cover_better|refute|omit","owning_section","signal"(required if refute),"point_type"}]
- existing_content_check: {"already_owned":[...],"must_not_contradict":[...],"link_instead_of_explain":[...],"summary"}
- media_plan: {"image_budget":{"value","target_body_words","competitor_avg_images","page_type_floor"},"image_style_note","images_required":[{"id","placement_section","type","count","purpose","alt_text_direction"}]}
- citation_intent_map: {"blocks":[{"id","type","location","plain_language_statement","extractable"}],"minimum_required"}
- citation_resource_assignments: [{"assignment_id","section","citation_block_id","doc_113_ref": null,"usage_note"}]
- prebuilt_citation_blocks: [{"id","type","placement_section","canon_truth_ref": null,"answer_format_pattern","exact_statement"(<=4 sentences),"doc_113_refs":[],"brand_applies_to"}]
- schema_plan: {"required_schemas":[{"type","placement","key_properties","purpose"}],"notes"}
- trust_callout_plan: {"points":[{"id","placement":"early|mid|late","purpose":"credibility|proof|myth_breaking|decision_reinforcement","type":"engineering_insight|field_experience|data_backed","content_direction"}],"minimum_required"}
- cta_plan: {"primary_cta":{"placement","type":"soft|medium|hard","intent":"education|comparison|conversion","language_direction"},"secondary_ctas":[{"placement","type","intent"}]} — secondary_ctas items carry ONLY placement/type/intent; never add language_direction to them (validation rejects extra fields)
- aegis_guardians: [{"name","problem","mechanism","outcome"}]
- zero_click_element: {"type","description","placement"} or null
- multi_version_plan: {"required","versions":[{"brand","role","tone_adjustment","emphasis_shift"}]} or null
- execution_targets: {"min_citation_blocks","min_trust_points","min_ctas","trust_level":"low|medium|high","word_count_min","word_count_max","page_type_compliance"}
- internal_linking_plan: {"links":[{"placement","target_url","anchor_text","purpose"}],"minimum_required"} (minimum_required=2)
- entity_enforcement: {"required_entities":[{"name","type","placement","reason"}]}
- citation_priority: {"primary","secondary":[...]}
- honesty_constraints: [{"topic","internal_truth","public_handling"}]
- proof_entity_ownership: {"target_entity","preferred_stat_block"} or null
- faq_section: [{"question","source","answer_direction","strategist_added"}]
- doctrine_gaps: [strings — include the canon-gap note the constraints below require]

Allowed literal values — use EXACTLY these strings for the named fields;
any other value fails validation and the whole plan is discarded:
- page_classification: "source-of-truth" | "brand-conversion"
- brand_deployment.brands[].role: "authority" | "premium" | "conversion"
- buyer_state.primary: "first_time_buyer" | "replacement_buyer" | "diagnostic_buyer" | "comparison_buyer"
- structure.tldr.purpose: "curiosity_hook" | "problem_statement" | "decision_brief"
- structure.h2_sections[].narrative_role and narrative_rationale.section_progression[].role:
  "hook" | "problem_setup" | "mechanism_explanation" | "proof" | "objection_handling" | "conversion_close"
- structure.h2_sections[].structural_layer: "Tension" | "Mechanism" | "Proof" | "Tension Reset" | "Authority" | "Resolution" | "CTA"
- structure.h2_sections[].emotional_stage: "Clarity" | "Concern" | "Consequence" | "Reassurance" | "Control" | "Confidence" | "Action"
- structure.h2_sections[].section_priority: "core" | "supporting" | "required" | "optional"
- structure.h2_sections[].required_media[].type: "comparison_diagram" | "mechanism_cutaway" | "before_after" | "infographic" | "installation_photo" | "chart" | "diagnostic_illustration"; purpose: "explain" | "prove" | "persuade" | "break_tension"
- structure.h2_sections[].competitor_handling.approach (when present): "describe_type_not_name" | "mechanism_gap" | "cost_comparison" | "omit"
- citation_intent_map.blocks[].type and prebuilt_citation_blocks[].type: "definition" | "comparison" | "failure" | "mechanism"
- schema_plan.required_schemas[].type: "FAQ" | "HowTo" | "Article" | "Product" | "LocalBusiness" | "BreadcrumbList" | "VideoObject"
- zero_click_element.type (when present): "interactive_tool" | "hyperlocal_diagnostic" | "gated_data" | "faq_block"
- entity_enforcement.required_entities[].type: "brand" | "product" | "technology" | "concept"
- competitor_coverage_map[].point_type (when present): "solution_alternative"
"""


def _prompt_full_plan(
    doctrine: str,
    plan: ExecutionPlanItem,
    skeleton: dict[str, Any],
    directive: StrategicDirective | None,
    serp: dict[str, Any],
) -> str:
    today = datetime.now(UTC).date().isoformat()
    locked = {
        "plan_id": plan.execution_plan_id,
        "directive_id": str(plan.strategic_directive_id),
        "keyword": plan.keyword,
        "page_type": plan.page_type,
        "page_subtype": plan.page_subtype,
        "canonical_url": plan.canonical_url,
        "h1": skeleton.get("h1"),
        "win_vector": skeleton.get("win_vector"),
        "content_angle": skeleton.get("content_angle"),
        "intent_verdict": skeleton.get("intent_verdict"),
        "archetype_primary": skeleton.get("archetype_primary"),
        "archetype_secondary": skeleton.get("archetype_secondary"),
        "h2_order": [h2.get("h2") for h2 in skeleton.get("h2_sections", [])],
        "key_takeaways_bullets": skeleton.get("key_takeaways"),
        "above_fold_faq_questions": skeleton.get("above_fold_faqs"),
        "created_date": today,
    }
    directive_context: dict[str, Any] = {}
    if directive is not None:
        directive_context = {
            "directive_type": directive.directive_type,
            "business_objective": directive.business_objective,
            "target_audience": directive.target_audience,
            "evidence_requirements": directive.evidence_requirements,
            "prohibited_claims": directive.prohibited_claims,
        }

    return f"""Apply Doc 153 Execution Plan Generator, Phase 2 (Structured JSON), per
SYSTEM_SCHEMAS.md Section 3. A human already approved the Step 0C direction
checkpoint (skeleton) below. Expand it into the full plan — elaborate, do not
re-decide.

LOCKED fields (must appear unchanged in your output; expand around them, never
replace them):
{json.dumps(locked, indent=2)}

Strategic Directive context (reference only):
{json.dumps(directive_context, indent=2)}

SERP intelligence for this keyword (empty object if none is available — do not
invent SERP data that isn't here):
{json.dumps(serp, indent=2)}

Page Map match (null if none):
{json.dumps(plan.page_map_match, indent=2)}

Hard constraints:
- structure.h2_sections must have EXACTLY the headings in h2_order above, in
  that exact order — you are elaborating each one (content_direction,
  word_count_range, media, pays_off/opens, etc.), never adding, removing,
  reordering, or renaming a section.
- structure.h1, win_vector, content_angle, intent_verdict, archetype_primary,
  archetype_secondary, page_type, page_subtype, canonical_url must equal the
  LOCKED values exactly.
- structure.tldr.bullets must equal key_takeaways_bullets above exactly (same
  4 bullets, same order). structure.tldr.above_fold_faqs must cover the
  above_fold_faq_questions above (same questions; you add answer_direction).
- No two consecutive h2_sections may share the same narrative_role.
- Every h2_section needs both `pays_off` and `opens` (the Payoff Law, Doc 153
  Step 1): what the reader gets in this section, and the larger question it
  leaves open for the next one.
- Every h2_section with narrative_role="mechanism_explanation" must include
  field_story_required.
- decision_axis is explicitly undefined in doctrine (Doc 153, no definition
  given yet) — set it to exactly "{DECISION_AXIS_PENDING}". Do not invent one.
- Doc 113 (Citation Resource Bank) and Docs 430-434 (Knowledge Graph) are in
  the doctrine above. A doc_113_ref / doc_113_refs entry must be a Doc 113
  section number (for example "4.1") or a source ID copied exactly from Doc 113.
  Only assign Doc 113 claims that carry a Scope Note; a claim with no Scope Note
  is unverified (Doc 113 §2.0) and must not be assigned. A
  required_knowledge_graph ref or canon_truth_ref must be an ID copied exactly
  from the Doc 430-434 text. Every reference is checked against that text and
  anything not found is removed, so never invent one; leave it empty instead.
- faq_section carries sourced QUESTIONS only (each with a `source` citing a
  PAA/related question from the SERP intelligence above, domain evidence, or
  "strategist_added" — capped at 2 strategist_added entries, each with a
  one-line justification in answer_direction) and an `answer_direction` — never
  a full written answer. Doc 354 (SOT) is not implemented here; this plan is
  not writer-ready until that exists.
- citation_resource_assignments: one per citation_intent_map block, each with a
  usage_note and, where Doc 113 has a fitting Scope-Noted claim, its doc_113_ref.
- media_plan.image_budget: state target_body_words (from your word count
  plan), competitor_avg_images (from SERP top_urls if present, else 0), and
  page_type_floor from {json.dumps(PAGE_TYPE_FLOOR)}. The server recomputes
  `value` deterministically from these three — get the three inputs right,
  don't worry about doing the arithmetic yourself.
- prohibited_moves must be non-empty.
- created_date must be "{today}".

{_OUTPUT_TEMPLATE}
Governing doctrine (Docs 153, 193, 155, 141, 144, and the page-type module):
{doctrine}
"""


# ---------------------------------------------------------------------------
# Post-validation checks
# ---------------------------------------------------------------------------

def _mechanical_errors(validated: FullExecutionPlan, skeleton: dict[str, Any]) -> list[str]:
    """Doctrine rejection rules cheap enough to check mechanically in Python.

    These are a deliberate subset of Doc 153's ~50 rejection conditions — the
    structural/drift ones a single-LLM-call generator can reliably get wrong,
    not every semantic judgment call doctrine makes (those are left to the
    LLM's own doctrine-reading, the same trust boundary every other generator
    in this pipeline — Intel Pack, Router, Strategist — already operates at).
    """
    errors: list[str] = []

    def _locked(field: str, expected: Any, actual: Any) -> None:
        if expected is not None and actual != expected:
            errors.append(
                f"'{field}' drifted from the approved skeleton "
                f"(expected {expected!r}, got {actual!r})"
            )

    _locked("structure.h1", skeleton.get("h1"), validated.structure.h1)
    _locked("win_vector", skeleton.get("win_vector"), validated.win_vector)
    _locked("content_angle", skeleton.get("content_angle"), validated.content_angle)
    _locked("intent_verdict", skeleton.get("intent_verdict"), validated.intent_verdict)
    _locked("archetype_primary", skeleton.get("archetype_primary"), validated.archetype_primary)
    _locked("archetype_secondary", skeleton.get("archetype_secondary"), validated.archetype_secondary)
    _locked("page_type", skeleton.get("page_type"), validated.page_type)
    _locked("page_subtype", skeleton.get("page_subtype"), validated.page_subtype)

    expected_bullets = skeleton.get("key_takeaways") or []
    if expected_bullets and list(validated.structure.tldr.bullets) != list(expected_bullets):
        errors.append("structure.tldr.bullets drifted from the approved skeleton's key_takeaways")

    expected_h2_order = [h2.get("h2") for h2 in skeleton.get("h2_sections", [])]
    actual_h2_order = [h2.h2 for h2 in validated.structure.h2_sections]
    if expected_h2_order and actual_h2_order != expected_h2_order:
        errors.append(
            "structure.h2_sections headings/order drifted from the approved skeleton "
            f"(expected {expected_h2_order!r}, got {actual_h2_order!r})"
        )

    prev_role: str | None = None
    for h2 in validated.structure.h2_sections:
        if prev_role is not None and h2.narrative_role == prev_role:
            errors.append(
                f"Two consecutive H2 sections share narrative_role "
                f"'{h2.narrative_role}' ({h2.h2!r})"
            )
        prev_role = h2.narrative_role
        if h2.narrative_role == "mechanism_explanation" and h2.field_story_required is None:
            errors.append(f"mechanism_explanation section {h2.h2!r} is missing field_story_required")

    strategist_added_count = sum(1 for faq in validated.faq_section if faq.strategist_added)
    if strategist_added_count > 2:
        errors.append(f"faq_section has {strategist_added_count} strategist_added entries (max 2)")
    for faq in validated.faq_section:
        if not faq.source.strip():
            errors.append(f"faq_section question {faq.question!r} is missing a source")

    return errors


_SECTION_NUMBER = re.compile(r"\d+(?:\.\d+)+")
_DOC_113_HEADING = re.compile(r"^#{1,6}\s*§?\s*(\d+(?:\.\d+)+)", re.M)
_KG_DOCS = ("430", "431", "432", "433", "434")


def _doc_113_ref_ok(ref: str, text: str, sections: set[str]) -> bool:
    ref = ref.strip()
    if not ref:
        return False
    number = _SECTION_NUMBER.search(ref)
    if number and number.group(0) in sections:
        return True
    return len(ref) >= 4 and ref in text


def _verbatim_ok(ref: str, texts: list[str]) -> bool:
    ref = ref.strip()
    return len(ref) >= 3 and any(ref in text for text in texts)


def _sanitize_unavailable_doctrine(
    validated: FullExecutionPlan, doc_texts: dict[str, str] | None = None
) -> None:
    """Keep only references that exist in the loaded Doc 113 / 430-434 text."""
    doc_texts = doc_texts or {}
    removed: list[str] = []
    doc_113 = doc_texts.get("113", "")
    sections = set(_DOC_113_HEADING.findall(doc_113))
    kg_texts = [doc_texts[n] for n in _KG_DOCS if n in doc_texts]

    for section in validated.structure.h2_sections:
        kept = []
        for ref in section.required_knowledge_graph:
            if ref.doc in doc_texts and _verbatim_ok(ref.ref, [doc_texts[ref.doc]]):
                kept.append(ref)
            else:
                removed.append(f"Doc {ref.doc} {ref.ref}")
        section.required_knowledge_graph = kept
    for assignment in validated.citation_resource_assignments:
        if assignment.doc_113_ref and not _doc_113_ref_ok(assignment.doc_113_ref, doc_113, sections):
            removed.append(f"Doc 113 {assignment.doc_113_ref}")
            assignment.doc_113_ref = None
    for block in validated.prebuilt_citation_blocks:
        if block.canon_truth_ref and not _verbatim_ok(block.canon_truth_ref, kg_texts):
            removed.append(f"canon truth {block.canon_truth_ref}")
            block.canon_truth_ref = None
        kept_refs = [r for r in block.doc_113_refs if _doc_113_ref_ok(r, doc_113, sections)]
        removed.extend(f"Doc 113 {r}" for r in block.doc_113_refs if r not in kept_refs)
        block.doc_113_refs = kept_refs

    validated.decision_axis = DECISION_AXIS_PENDING
    gaps = [g for g in validated.doctrine_gaps if g != DOCTRINE_GAP_NOTE]
    if not doc_113 or not kg_texts:
        gaps.append(DOCTRINE_GAP_NOTE)
    if removed:
        gaps.append("Removed unverifiable references: " + ", ".join(sorted(set(removed))))
    validated.doctrine_gaps = gaps


def _recompute_image_budget(validated: FullExecutionPlan) -> None:
    """Doc 153 Step 14's formula, computed deterministically — not trusted to LLM arithmetic."""
    budget = validated.media_plan.image_budget
    budget.value = max(
        math.ceil(budget.target_body_words / 500) if budget.target_body_words else 0,
        math.ceil(budget.competitor_avg_images * 1.2),
        budget.page_type_floor,
    )


def _pydantic_errors(exc: ValidationError) -> list[dict]:
    return [
        {
            "type": item.get("type"),
            "loc": list(item.get("loc", [])),
            "msg": item.get("msg", "Validation failed"),
        }
        for item in exc.errors()
    ]


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def generate_full_execution_plan(db: DBSession, plan: ExecutionPlanItem) -> dict[str, Any]:
    """Run Doc 153 Phase 2 for one ``skeleton_approved`` plan.

    Mutates ``plan`` in place (caller commits). Returns
    ``{"outcome": "generated" | "rejected" | "unavailable", "errors": [...]}``.
    Raises :class:`FullPlanGateError` if the plan isn't eligible.
    """
    check_full_plan_gate(plan)

    batch = db.query(ExecutionPlanBatchModel).filter_by(id=plan.batch_id).first()
    run_id = batch.run_id if batch else None
    directive = (
        db.query(StrategicDirective).filter_by(id=plan.strategic_directive_id).first()
    )
    skeleton = plan.skeleton or {}

    serp: dict[str, Any] = {}
    if run_id is not None:
        serp_by_keyword = _collect_serp_intelligence(db, run_id, [plan.keyword])
        serp = serp_by_keyword.get(plan.keyword.strip().lower(), {})

    doctrine, provenance = _load_full_plan_doctrine(db, plan.page_type)

    def _validate(response: str) -> FullExecutionPlan:
        result = FullExecutionPlan.model_validate(extract_json(response) or {})
        mechanical = _mechanical_errors(result, skeleton)
        if mechanical:
            # Raised inside validate so the model gets one repair attempt.
            raise _MechanicalPlanError(mechanical)
        return result

    try:
        settings = get_settings()
        if not settings.anthropic_api_key:
            raise RuntimeError("Execution Planner Phase 2 unavailable: no Anthropic API key configured")
        validated = generate_validated(
            call_llm,
            system_prompt=(
                "You are Doc 153 Execution Plan Generator, Phase 2 (Structured JSON). "
                "Return only valid JSON for a single FullExecutionPlan object, not a list."
            ),
            user_message=_prompt_full_plan(doctrine, plan, skeleton, directive, serp),
            validate=_validate,
            model=settings.llm_model,
            max_tokens=settings.llm_plan_max_tokens,
        )
    except _MechanicalPlanError as exc:
        plan.full_plan_validation_errors = [{"message": message} for message in exc.messages]
        plan.full_plan_doctrine_provenance = provenance
        return {"outcome": "rejected", "errors": exc.messages}
    except Exception as exc:
        logger.warning(
            "Full plan generation unavailable for %s: %s", plan.execution_plan_id, exc
        )
        errors = (
            _pydantic_errors(exc) if isinstance(exc, ValidationError) else [{"message": str(exc)}]
        )
        plan.full_plan_validation_errors = errors
        plan.full_plan_doctrine_provenance = provenance
        return {"outcome": "unavailable", "errors": errors}

    _sanitize_unavailable_doctrine(validated, _citation_doc_texts(db))
    _recompute_image_budget(validated)

    plan.full_plan_payload = validated.model_dump(mode="json")
    plan.full_plan_validation_errors = None
    plan.full_plan_doctrine_provenance = provenance
    plan.full_plan_generated_at = datetime.now(UTC)
    # Doc 153 Step 6C: a plan with sourced-but-unanswered FAQ questions is not
    # writer-ready. There's no Doc 354 (SOT) round trip in this codebase, so
    # every successful full plan lands here, not "approved".
    plan.plan_status = "pending_sot"
    plan.human_approval_status = "pending"
    return {"outcome": "generated", "errors": []}


def generate_full_plan_by_id(db: DBSession, run_id, plan_id: str) -> dict[str, Any]:
    """Load one plan of a run, run Phase 2 on it and commit (Celery entry point)."""
    from uuid import UUID

    run_id = run_id if isinstance(run_id, UUID) else UUID(str(run_id))
    plan = (
        db.query(ExecutionPlanItem)
        .join(ExecutionPlanBatchModel, ExecutionPlanItem.batch_id == ExecutionPlanBatchModel.id)
        .filter(
            ExecutionPlanItem.execution_plan_id == plan_id,
            ExecutionPlanBatchModel.run_id == run_id,
        )
        .first()
    )
    if plan is None:
        return {"plan_id": plan_id, "outcome": "unavailable", "errors": [{"message": "Execution plan not found"}]}
    try:
        result = generate_full_execution_plan(db, plan)
    except FullPlanGateError as exc:
        return {"plan_id": plan_id, "outcome": "unavailable", "errors": [{"message": str(exc)}]}
    db.commit()
    return {
        "plan_id": plan_id,
        "outcome": result["outcome"],
        "errors": result["errors"],
        "plan_status": plan.plan_status,
        "human_approval_status": plan.human_approval_status,
        "full_plan_generated_at": plan.full_plan_generated_at.isoformat() if plan.full_plan_generated_at else None,
    }
