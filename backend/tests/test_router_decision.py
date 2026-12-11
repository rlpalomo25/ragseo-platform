"""Doc 306 Router Decision contract tests."""

import pytest
from app.schemas.router_decision import RouterDecisionBatch
from pydantic import ValidationError


def _decision() -> dict:
    return {
        "intel_pack_id": "INT-gutter-guards-20261203-01",
        "keyword": "gutter guards",
        "intent": "evaluation_aware",
        "buyer_state": "solution_aware",
        "evaluation_state": "needs_solution_evaluation",
        "brand": "generic",
        "page_type": "cluster",
        "deployment_mode": "multi-brand",
        "deployment_reason": "Broad category intent supports multi-brand deployment.",
        "routing_signal_group": "evaluation_aware",
        "canonical_url": "/gutter-guards",
        "cannibalization_status": "review_required",
        "next_agent": "strategist",
        "confidence": 0.5,
        "reasoning": "Existing Page Map evidence was not supplied, so review is required.",
        "requires_human_review": True,
    }


def test_router_decision_batch_accepts_valid_decision():
    batch = RouterDecisionBatch.model_validate({
        "router_schema_version": "1.0",
        "decisions": [_decision()],
    })
    assert batch.decisions[0].next_agent == "strategist"


def test_router_decision_rejects_external_canonical_url():
    payload = {"router_schema_version": "1.0", "decisions": [_decision()]}
    payload["decisions"][0]["canonical_url"] = "https://example.com/page"
    with pytest.raises(ValidationError, match="canonical_url"):
        RouterDecisionBatch.model_validate(payload)


def test_router_prompt_states_canonical_url_and_confidence_contract():
    from types import SimpleNamespace

    from app.services.analysis.router_decision import _prompt

    pack = SimpleNamespace(
        intel_pack_id="INT-gutter-guards-20261211-01",
        keyword="gutter guards",
        keyword_type="category",
        cluster_role="core",
        brand_deployment_recommendation={"mode": "multi-brand", "reason": "Broad intent."},
        top_competitor="LeafFilter",
        data_confidence="medium",
        requires_human_review=False,
    )
    prompt = _prompt("doctrine", [pack])

    assert "canonical_url MUST be an internal path" in prompt
    assert "confidence MUST be a JSON number" in prompt
    assert "brand MUST be exactly one of mastershield, kleangutter, mmgg, generic" in prompt
    assert '"page_type": "pillar|cluster|local"' in prompt
