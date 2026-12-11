"""Doc 304 Strategist generation, validation, fallback, and persistence."""

import json
import logging
from typing import Any
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models import (
    RouterDecisionBatch,
    StrategicDirective,
    StrategicDirectiveBatch,
)
from app.schemas.strategic_directive import (
    StrategicDirectiveBatch as StrategicDirectiveBatchSchema,
)
from app.services.agents.llm_output import extract_json, generate_validated
from app.services.doctrine import load_governing_docs
from app.services.llm_client import call_llm

logger = logging.getLogger(__name__)


def _errors(exc: ValidationError | None) -> list[dict]:
    if exc is None:
        return []
    return [
        {
            "type": item.get("type"),
            "loc": list(item.get("loc", [])),
            "msg": item.get("msg", "Validation failed"),
        }
        for item in exc.errors()
    ]


def _fallback(decision: Any) -> dict[str, Any]:
    """Produce a constrained directive without adding unsupported evidence."""
    review = decision.cannibalization_status != "clear" or decision.requires_human_review
    directive_type = "review_required" if review else "create_new_page"
    handoff = "human-review" if review else "architect"
    return {
        "router_decision_id": str(decision.id),
        "strategic_directive_id": f"sd-{str(decision.id)[:12]}",
        "keyword": decision.keyword,
        "directive_type": directive_type,
        "priority": decision.priority_position,
        "business_objective": "Create a doctrine-compliant opportunity brief grounded in the routed search intent.",
        "content_angle": (
            "Resolve the routing and Page Map review before selecting a production angle."
            if review
            else "Answer the routed intent with a differentiated, evidence-led page."
        ),
        "target_audience": f"People with {decision.intent.replace('_', ' ')} intent.",
        "recommended_asset": decision.page_type,
        "evidence_requirements": [
            "Validate the canonical path and existing-content match in the Page Map.",
            "Use only measured or explicitly labelled source evidence.",
            "Confirm brand deployment before production.",
        ],
        "prohibited_claims": [
            "Do not invent search volume, conversion attribution, or competitor evidence.",
            "Do not publish until human-review requirements are cleared.",
        ],
        "handoff_agent": handoff,
        "confidence": min(float(decision.confidence), 0.35),
        "requires_human_review": True,
    }


def _prompt(doctrine: str, decisions: list[Any]) -> str:
    payload = [
        {
            "router_decision_id": str(decision.id),
            "keyword": decision.keyword,
            "intent": decision.intent,
            "buyer_state": decision.buyer_state,
            "evaluation_state": decision.evaluation_state,
            "brand": decision.brand,
            "page_type": decision.page_type,
            "deployment_mode": decision.deployment_mode,
            "canonical_url": decision.canonical_url,
            "cannibalization_status": decision.cannibalization_status,
            "confidence": decision.confidence,
            "requires_human_review": decision.requires_human_review,
        }
        for decision in decisions
    ]
    return f"""Apply Doc 304 Strategist to these validated Doc 306 Router Decisions.

Return JSON only, using exactly this wrapper and field shape:
{{"strategist_schema_version":"1.0","directives":[
  {{
    "router_decision_id": "<copied verbatim from the decision>",
    "strategic_directive_id": "sd-<first 12 characters of router_decision_id>",
    "keyword": "<decision keyword, lowercased>",
    "directive_type": "create_new_page|improve_existing_page|consolidate_pages|review_required",
    "priority": 1,
    "business_objective": "...",
    "content_angle": "...",
    "target_audience": "...",
    "recommended_asset": "pillar|cluster|local",
    "evidence_requirements": ["..."],
    "prohibited_claims": ["..."],
    "handoff_agent": "architect|writer|human-review",
    "confidence": 0.0,
    "requires_human_review": true
  }}
]}}

Hard requirements:
- Return exactly one directive per Router Decision, same order, same router_decision_id.
- Every field above is REQUIRED. Do not omit keyword or content_angle.
- directive_type MUST be exactly one of create_new_page, improve_existing_page, consolidate_pages, review_required.
- priority MUST be a JSON integer >= 1 (never "P1", "high", or a label).
- evidence_requirements MUST be a non-empty JSON array of strings. prohibited_claims MUST be an array of strings.
- confidence MUST be a JSON number between 0 and 1.
- handoff_agent MUST be architect, writer, or human-review.
- Do not add fields that are not in the shape above (no human_review_reasons, priority_label, etc.).
- Create strategic directives, not finished copy. Preserve uncertainty and route unresolved
  Page Map/cannibalization questions to human-review. Do not invent metrics, keyword
  attribution, competitor facts, existing pages, or approvals.

Governing doctrine:
{doctrine}

Router Decisions:
{json.dumps(payload, indent=2)}
"""


def generate_strategic_directives(db: DBSession, run_id: str) -> StrategicDirectiveBatch | None:
    router_batch = (
        db.query(RouterDecisionBatch)
        .filter_by(run_id=run_id)
        .order_by(RouterDecisionBatch.created_at.desc())
        .first()
    )
    if not router_batch or not router_batch.decisions:
        return None

    doctrine, provenance = load_governing_docs(db, ["304", "306", "300", "111"], max_chars_each=get_settings().agent_doc_max_chars)
    decisions = list(router_batch.decisions)
    expected_ids = {str(decision.id) for decision in decisions}
    fallback = False
    errors: list[dict] = []
    validated: StrategicDirectiveBatchSchema | None = None

    try:
        settings = get_settings()
        if not settings.anthropic_api_key:
            raise RuntimeError("Strategist unavailable")

        def _validate(response: str) -> StrategicDirectiveBatchSchema:
            result = StrategicDirectiveBatchSchema.model_validate(extract_json(response) or {})
            actual_ids = {item.router_decision_id for item in result.directives}
            if actual_ids != expected_ids or len(result.directives) != len(decisions):
                raise ValueError(
                    "Strategist output must contain exactly one directive per Router Decision "
                    f"(expected ids: {sorted(expected_ids)})"
                )
            return result

        validated = generate_validated(
            call_llm,
            system_prompt="You are Doc 304 Strategist. Return only valid JSON.",
            user_message=_prompt(doctrine, decisions),
            validate=_validate,
            model=settings.llm_model,
            max_tokens=settings.llm_plan_max_tokens,
        )
    except Exception as exc:
        fallback = True
        errors = [{"message": str(exc)}] if not isinstance(exc, ValidationError) else _errors(exc)
        payload = {
            "strategist_schema_version": "1.0",
            "directives": [_fallback(decision) for decision in decisions],
        }
        try:
            validated = StrategicDirectiveBatchSchema.model_validate(payload)
        except ValidationError as fallback_exc:
            errors.extend(_errors(fallback_exc))
            validated = None

    status = "partial" if fallback else "generated"
    if validated is None:
        status = "rejected"
    source_snapshot = {
        "run_id": str(run_id),
        "router_decision_batch_id": str(router_batch.id),
        "router_decision_count": len(decisions),
        "evidence_boundary": "No keyword metrics are added by the Strategist stage.",
    }
    batch = StrategicDirectiveBatch(
        id=uuid4(),
        run_id=run_id,
        router_decision_batch_id=router_batch.id,
        status=status,
        validation_errors=errors or None,
        doctrine_provenance=provenance,
        source_snapshot=source_snapshot,
        payload=validated.model_dump(mode="json") if validated else None,
    )
    db.add(batch)
    db.flush()

    if validated:
        decisions_by_id = {str(decision.id): decision for decision in decisions}
        for directive in validated.directives:
            decision = decisions_by_id.get(directive.router_decision_id)
            if decision is None:
                continue
            db.add(
                StrategicDirective(
                    id=uuid4(),
                    batch_id=batch.id,
                    router_decision_id=decision.id,
                    strategic_directive_id=directive.strategic_directive_id,
                    keyword=directive.keyword,
                    directive_type=directive.directive_type,
                    priority=directive.priority,
                    business_objective=directive.business_objective,
                    content_angle=directive.content_angle,
                    target_audience=directive.target_audience,
                    recommended_asset=directive.recommended_asset,
                    evidence_requirements=directive.evidence_requirements,
                    prohibited_claims=directive.prohibited_claims,
                    handoff_agent=directive.handoff_agent,
                    confidence=directive.confidence,
                    requires_human_review=directive.requires_human_review,
                )
            )
    return batch
