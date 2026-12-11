"""Doc 304 Strategist contract tests."""

from types import SimpleNamespace

import pytest
from app.schemas.strategic_directive import StrategicDirectiveBatch
from app.services.analysis.strategist import _fallback
from pydantic import ValidationError


def _directive() -> dict:
    return {
        "router_decision_id": "decision-1",
        "strategic_directive_id": "sd-decision-1",
        "keyword": "gutter guards",
        "directive_type": "review_required",
        "priority": 1,
        "business_objective": "Create a grounded opportunity brief.",
        "content_angle": "Resolve the Page Map before production.",
        "target_audience": "People evaluating gutter guards.",
        "recommended_asset": "cluster",
        "evidence_requirements": ["Validate the canonical path."],
        "prohibited_claims": ["Do not invent metrics."],
        "handoff_agent": "human-review",
        "confidence": 0.35,
        "requires_human_review": True,
    }


def test_strategic_directive_batch_accepts_valid_directive():
    batch = StrategicDirectiveBatch.model_validate({
        "strategist_schema_version": "1.0",
        "directives": [_directive()],
    })
    assert batch.directives[0].keyword == "gutter guards"


def test_strategic_directive_rejects_unknown_fields():
    payload = {"strategist_schema_version": "1.0", "directives": [_directive()]}
    payload["directives"][0]["unsupported"] = "no"
    with pytest.raises(ValidationError):
        StrategicDirectiveBatch.model_validate(payload)


def test_fallback_never_assigns_production_without_review():
    decision = SimpleNamespace(
        id="decision-1",
        keyword="gutter guards",
        intent="evaluation_aware",
        page_type="cluster",
        confidence=0.8,
        priority_position=1,
        cannibalization_status="review_required",
        requires_human_review=True,
    )
    result = _fallback(decision)
    assert result["directive_type"] == "review_required"
    assert result["handoff_agent"] == "human-review"
    assert result["requires_human_review"] is True
    assert "search volume" in " ".join(result["prohibited_claims"])


def test_strategist_prompt_states_required_fields_and_types():
    from app.services.analysis.strategist import _prompt

    decision = SimpleNamespace(
        id="decision-1",
        keyword="gutter guards",
        intent="evaluation_aware",
        buyer_state="solution_aware",
        evaluation_state="needs_solution_evaluation",
        brand="generic",
        page_type="cluster",
        deployment_mode="multi-brand",
        canonical_url="/gutter-guards",
        cannibalization_status="review_required",
        confidence=0.4,
        requires_human_review=True,
    )
    prompt = _prompt("doctrine", [decision])

    assert "Every field above is REQUIRED" in prompt
    assert "priority MUST be a JSON integer" in prompt
    assert "no human_review_reasons" in prompt
    assert '"directive_type": "create_new_page|improve_existing_page|consolidate_pages|review_required"' in prompt
