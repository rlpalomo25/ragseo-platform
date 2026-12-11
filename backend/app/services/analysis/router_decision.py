"""Doc 306 Router Decision generation and persistence."""

import json
import logging
import re
from typing import Any
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models import AnalysisKeywordSignal, IntelPackBatch, RouterDecision, RouterDecisionBatch
from app.schemas.router_decision import RouterDecisionBatch as RouterDecisionBatchSchema
from app.services.agents.llm_output import extract_json, generate_validated
from app.services.analysis.page_map import (
    match_keywords,
    validate_canonical_url,
)
from app.services.analysis.page_map import (
    normalise_keyword as normalise_page_map_keyword,
)
from app.services.doctrine import load_governing_docs
from app.services.llm_client import call_llm

logger = logging.getLogger(__name__)


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def _fallback(pack) -> dict[str, Any]:
    keyword = pack.keyword
    brand_specific = pack.keyword_type == "brand" or pack.brand_deployment_recommendation["mode"] == "single-brand"
    intent = "brand_evaluation" if brand_specific else "evaluation_aware"
    page_type = {
        "comparison": "comparison",
        "pillar_support": "pillar",
        "problem": "problem",
    }.get(pack.cluster_role, "cluster")
    return {
        "intel_pack_id": pack.intel_pack_id,
        "keyword": keyword,
        "intent": intent,
        "buyer_state": "solution_aware" if intent == "evaluation_aware" else "brand_aware",
        "evaluation_state": "needs_comparison_standard" if page_type == "comparison" else "needs_solution_evaluation",
        "brand": "generic" if pack.brand_deployment_recommendation["mode"] == "multi-brand" else "assigned-brand-review",
        "page_type": page_type,
        "deployment_mode": pack.brand_deployment_recommendation["mode"],
        "deployment_reason": pack.brand_deployment_recommendation["reason"],
        "routing_signal_group": intent,
        "canonical_url": f"/{_slug(keyword)}",
        "cannibalization_status": "review_required",
        "next_agent": "strategist",
        "confidence": 0.35,
        "reasoning": "Fallback routing used because the Router Analyst was unavailable. Page Map and existing-content checks are still required.",
        "requires_human_review": True,
    }


def _prompt(doctrine: str, packs: list[Any]) -> str:
    payload = [
        {
            "intel_pack_id": pack.intel_pack_id,
            "keyword": pack.keyword,
            "keyword_type": pack.keyword_type,
            "cluster_role": pack.cluster_role,
            "brand_deployment_recommendation": pack.brand_deployment_recommendation,
            "top_competitor": pack.top_competitor,
            "data_confidence": pack.data_confidence,
            "requires_human_review": pack.requires_human_review,
        }
        for pack in packs
    ]
    return f"""Apply Doc 306 to these Doc 300 Intel Packs.

Return JSON only, using exactly this wrapper and field shape:
{{"router_schema_version":"1.0","decisions":[
  {{
    "intel_pack_id": "<copied verbatim from the pack>",
    "keyword": "<pack keyword, lowercased>",
    "intent": "broad_problem|evaluation_aware|brand_evaluation|replacement_intent|diagnostic_current_owner|b2b|internal",
    "buyer_state": "...",
    "evaluation_state": "...",
    "brand": "mastershield|kleangutter|mmgg|generic",
    "page_type": "pillar|cluster|local",
    "deployment_mode": "multi-brand|single-brand",
    "deployment_reason": "...",
    "routing_signal_group": "...",
    "canonical_url": "/internal-path-only",
    "cannibalization_status": "clear|review_required|conflict",
    "next_agent": "strategist",
    "confidence": 0.0,
    "reasoning": "...",
    "requires_human_review": true
  }}
]}}

Hard requirements:
- canonical_url MUST be an internal path starting with "/" (e.g. "/gutter-guard-cost").
  Never return a full URL, a domain, or a trailing slug without the leading slash.
- confidence MUST be a JSON number between 0 and 1 — never a string, percentage, or label.
- brand MUST be exactly one of mastershield, kleangutter, mmgg, generic.
  Use generic when the evidence does not identify a brand.
- deployment_mode MUST match the pack's brand_deployment_recommendation.mode.
- Return exactly one decision per Intel Pack, in the same order, with the same intel_pack_id.
- Do not add fields that are not in the shape above.
- Do not invent a Page Map match. Use cannibalization_status=review_required
  when existing-content evidence is unavailable. Preserve any human-review need.
- The next agent after routing is strategist.

Governing doctrine:
{doctrine}

Intel Packs:
{json.dumps(payload, indent=2)}
"""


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


def generate_router_decision(db: DBSession, run_id: str) -> RouterDecisionBatch | None:
    intel_batch = (
        db.query(IntelPackBatch)
        .filter_by(run_id=run_id)
        .order_by(IntelPackBatch.created_at.desc())
        .first()
    )
    if not intel_batch or len(intel_batch.packs) == 0:
        return None

    doctrine, provenance = load_governing_docs(db, ["306", "111", "220"], max_chars_each=get_settings().agent_doc_max_chars)
    fallback = False
    errors: list[dict] = []
    payload: dict[str, Any]

    try:
        settings = get_settings()
        if not settings.anthropic_api_key:
            raise RuntimeError("Router Analyst unavailable")
        validated = generate_validated(
            call_llm,
            system_prompt="You are Doc 306 Router. Return only valid JSON.",
            user_message=_prompt(doctrine, intel_batch.packs),
            validate=lambda r: RouterDecisionBatchSchema.model_validate(extract_json(r) or {}),
            model=settings.llm_model,
            max_tokens=settings.llm_plan_max_tokens,
        )
    except Exception as exc:
        fallback = True
        errors = [{"message": str(exc)}] if not isinstance(exc, ValidationError) else _errors(exc)
        payload = {
            "router_schema_version": "1.0",
            "decisions": [_fallback(pack) for pack in intel_batch.packs],
        }
        try:
            validated = RouterDecisionBatchSchema.model_validate(payload)
        except ValidationError as fallback_exc:
            errors.extend(_errors(fallback_exc))
            validated = None

    status = "partial" if fallback else "generated"
    if validated is None:
        status = "rejected"

    batch = RouterDecisionBatch(
        id=uuid4(),
        run_id=run_id,
        intel_pack_batch_id=intel_batch.id,
        status=status,
        validation_errors=errors or None,
        doctrine_provenance=provenance,
        payload=validated.model_dump(mode="json") if validated else None,
    )
    db.add(batch)
    db.flush()

    if validated:
        # Resolve each pack keyword against the Page Map so the canonical URL is
        # validated against real page evidence instead of a guessed slug.
        keywords = [pack.keyword for pack in intel_batch.packs]
        normalised = {normalise_page_map_keyword(k) for k in keywords}
        domains_by_keyword: dict[str, set[str]] = {k: set() for k in normalised}
        signals = (
            db.query(AnalysisKeywordSignal)
            .filter(
                AnalysisKeywordSignal.run_id == run_id,
                AnalysisKeywordSignal.keyword.in_(normalised),
            )
            .all()
        )
        for signal in signals:
            key = normalise_page_map_keyword(signal.keyword)
            if key in domains_by_keyword and signal.domain:
                domains_by_keyword[key].add(signal.domain.strip().lower())
        page_map_matches = match_keywords(
            db,
            keywords,
            {key: sorted(values) for key, values in domains_by_keyword.items()},
            resolve_ambiguous_domain=False,
        )

        packs_by_external_id = {pack.intel_pack_id: pack for pack in intel_batch.packs}
        for position, decision in enumerate(validated.decisions, 1):
            pack = packs_by_external_id.get(decision.intel_pack_id)
            if not pack:
                continue

            match = page_map_matches.get(normalise_page_map_keyword(decision.keyword))
            page_map_url_issues: list[str] = []
            if match is not None:
                url_valid, page_map_url_issues = validate_canonical_url(decision.canonical_url)
                if match.status in ("matched", "new_page") and match.canonical_url_valid:
                    # Real Page Map evidence wins over a guessed slug.
                    decision.canonical_url = match.canonical_url or decision.canonical_url
                if match.status == "matched":
                    decision.cannibalization_status = "clear"
                elif match.status in ("cannibalization_risk", "review_required"):
                    decision.cannibalization_status = "review_required"
                if not url_valid or not match.canonical_url_valid:
                    decision.requires_human_review = True
                decision.requires_human_review = (
                    decision.requires_human_review or match.requires_human_review
                )

            db.add(
                RouterDecision(
                    id=uuid4(),
                    batch_id=batch.id,
                    intel_pack_id=pack.id,
                    priority_position=position,
                    keyword=decision.keyword,
                    intent=decision.intent,
                    buyer_state=decision.buyer_state,
                    evaluation_state=decision.evaluation_state,
                    brand=decision.brand,
                    page_type=decision.page_type,
                    deployment_mode=decision.deployment_mode,
                    deployment_reason=decision.deployment_reason,
                    routing_signal_group=decision.routing_signal_group,
                    canonical_url=decision.canonical_url,
                    cannibalization_status=decision.cannibalization_status,
                    next_agent=decision.next_agent,
                    confidence=decision.confidence,
                    reasoning=decision.reasoning,
                    requires_human_review=decision.requires_human_review,
                    source_snapshot={
                        "intel_pack_id": decision.intel_pack_id,
                        "page_map": match.model_dump(mode="json") if match else None,
                        "canonical_url_issues": page_map_url_issues,
                    },
                )
            )
    return batch
