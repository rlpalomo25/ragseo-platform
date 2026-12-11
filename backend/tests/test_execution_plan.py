"""Doc 153 Execution Plan contract tests."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.models import AnalysisRun, ExecutionPlanItem
from app.models import ExecutionPlanBatch as ExecutionPlanBatchModel
from app.schemas.execution_plan import ExecutionPlanBatch
from app.schemas.page_map import PageMapMatch
from app.services.analysis.execution_planner import _fallback
from pydantic import ValidationError


def _skeleton() -> dict:
    return {
        "intent_verdict": "New cluster under Cost pillar; problem-aware; never ranked.",
        "page_type": "cluster",
        "page_subtype": "pricing",
        "archetype_primary": "buyer_guide",
        "archetype_secondary": None,
        "h1": "Gutter Guard Cost: The Real Price of Protection",
        "meta_title": "Gutter Guard Cost Guide",
        "win_vector": "Competitors list prices but ignore failure correlation.",
        "content_angle": "Cost-focused failure analysis.",
        "key_takeaways": [
            "Most pricing comparisons ignore failure cost.",
            "A cheap guard that fails costs more than an engineered system.",
            "The difference is water management, not material thickness.",
            "Ask what happens after year three.",
        ],
        "above_fold_faqs": ["How much do gutter guards cost?"],
        "h2_sections": [
            {
                "h2": "The True Cost of Gutter Protection",
                "h3_subsections": ["Why upfront price misleads"],
                "narrative_role": "hook",
                "keyword_target": "gutter guard cost",
                "strategic_why": "Reframe cost from price to total cost of ownership.",
            }
        ],
        "primary_keyword": "gutter guard cost",
        "secondary_keywords": ["gutter guard prices", "how much do gutter guards cost"],
        "existing_content_check": "No existing cost page found on the domain.",
        "open_questions": ["[non-blocking] Keyword bundle volumes not yet available."],
    }


def _plan() -> dict:
    return {
        "strategic_directive_id": "directive-1",
        "execution_plan_id": "ep-directive-1",
        "keyword": "gutter guard cost",
        "plan_status": "skeleton",
        "page_type": "cluster",
        "page_subtype": "pricing",
        "brand": "assigned-brand-review",
        "brand_deployment_mode": "multi-brand",
        "skeleton": _skeleton(),
        "full_plan_payload": None,
        "requires_human_review": True,
        "human_approval_status": "pending",
        "confidence": 0.25,
        "rejection_reasons": [],
    }


def test_execution_plan_prompt_uses_nested_skeleton_shape():
    from app.services.analysis.execution_planner import _prompt

    directive = SimpleNamespace(
        id=uuid4(),
        keyword="gutter guard cost",
        directive_type="create_new_page",
        priority=1,
        business_objective="Win the cost query.",
        content_angle="Cost-focused failure analysis.",
        target_audience="Homeowners comparing quotes.",
        recommended_asset="cluster",
        evidence_requirements=["GSC impressions"],
        prohibited_claims=["fixed installed price"],
        handoff_agent="architect",
        confidence=0.8,
        requires_human_review=False,
    )

    prompt = _prompt("doctrine", [directive], {}, {}, {str(directive.id): "mastershield"})

    assert '"execution_plan_schema_version":"1.0"' in prompt
    assert '"skeleton":{' in prompt
    assert '"plan_status":"skeleton"' in prompt
    assert '"brand_deployment_mode":"multi-brand|single-brand"' in prompt
    assert "belong inside \"skeleton\"" in prompt
    assert '"brand": "mastershield"' in prompt


def test_execution_plan_batch_accepts_valid_plan():
    batch = ExecutionPlanBatch.model_validate({
        "execution_plan_schema_version": "1.0",
        "plans": [_plan()],
    })
    assert batch.plans[0].keyword == "gutter guard cost"
    assert batch.plans[0].skeleton is not None
    assert batch.plans[0].skeleton.page_type == "cluster"


def test_execution_plan_rejects_unknown_fields():
    payload = {"execution_plan_schema_version": "1.0", "plans": [_plan()]}
    payload["plans"][0]["unsupported"] = "no"
    with pytest.raises(ValidationError):
        ExecutionPlanBatch.model_validate(payload)


def test_skeleton_requires_four_key_takeaways():
    skeleton = _skeleton()
    skeleton["key_takeaways"] = ["Only one bullet."]
    plan = _plan()
    plan["skeleton"] = skeleton
    with pytest.raises(ValidationError):
        ExecutionPlanBatch.model_validate({
            "execution_plan_schema_version": "1.0",
            "plans": [plan],
        })


def test_fallback_always_requires_human_review():
    directive = SimpleNamespace(
        id="directive-1",
        keyword="gutter guards",
        directive_type="review_required",
        recommended_asset="cluster",
        content_angle="Evidence-led evaluation page.",
        confidence=0.8,
        priority=1,
        handoff_agent="human-review",
        requires_human_review=True,
    )
    result = _fallback(directive)
    assert result["requires_human_review"] is True
    assert result["human_approval_status"] == "pending"
    assert result["plan_status"] == "skeleton"
    assert result["skeleton"] is not None
    assert len(result["skeleton"]["key_takeaways"]) == 4
    assert any("[BLOCKS HANDOFF]" in q for q in result["skeleton"]["open_questions"])


def test_fallback_brand_uses_review_placeholder():
    directive = SimpleNamespace(
        id="directive-1",
        keyword="gutter guards",
        directive_type="create_new_page",
        recommended_asset="pillar",
        content_angle="Category education.",
        confidence=0.5,
        priority=1,
        handoff_agent="architect",
        requires_human_review=False,
    )
    result = _fallback(directive)
    assert result["brand"] == "assigned-brand-review"


def test_fallback_uses_router_resolved_brand():
    directive = SimpleNamespace(
        id="directive-1",
        keyword="gutter guards",
        directive_type="create_new_page",
        recommended_asset="pillar",
        content_angle="Category education.",
        confidence=0.5,
        priority=1,
        handoff_agent="architect",
        requires_human_review=False,
    )
    result = _fallback(directive, brand="mastershield")
    assert result["brand"] == "mastershield"
    assert result["brand_deployment_mode"] == "single-brand"


def test_fallback_enriched_with_serp_data():
    directive = SimpleNamespace(
        id="directive-1",
        keyword="gutter guard cost",
        directive_type="create_new_page",
        recommended_asset="cluster",
        content_angle="Cost-focused failure analysis.",
        confidence=0.5,
        priority=1,
        handoff_agent="architect",
        requires_human_review=False,
    )
    serp = {
        "page_type": "informational",
        "page_type_detail": {"primary_type": "informational", "confidence": "high", "evidence": []},
        "ai_overview": True,
        "ai_overview_detail": {"present": True, "summary": "Cost ranges from...", "cited_sources": []},
        "our_position": 14,
        "top_competitor": "example.com",
        "content_gaps": ["installation cost breakdown", "long-term maintenance costs"],
        "related_questions": ["How much do gutter guards cost?", "Are gutter guards worth the money?", "What is the cheapest gutter guard?"],
        "question_count": 3,
    }
    result = _fallback(directive, serp=serp)
    skeleton = result["skeleton"]
    assert "informational" in skeleton["intent_verdict"]
    assert "14" in skeleton["intent_verdict"]
    assert "AI Overview" in skeleton["intent_verdict"]
    assert len(skeleton["above_fold_faqs"]) == 3
    assert "How much do gutter guards cost?" in skeleton["above_fold_faqs"]
    assert any("content gap" in q.lower() for q in skeleton["open_questions"])
    assert not any("SERP intelligence not yet available" in q for q in skeleton["open_questions"])


def test_fallback_without_serp_shows_serp_unavailable():
    directive = SimpleNamespace(
        id="directive-1",
        keyword="gutter guards",
        directive_type="create_new_page",
        recommended_asset="cluster",
        content_angle="Category education.",
        confidence=0.5,
        priority=1,
        handoff_agent="architect",
        requires_human_review=False,
    )
    result = _fallback(directive, serp=None)
    skeleton = result["skeleton"]
    assert any("SERP intelligence not yet available" in q for q in skeleton["open_questions"])


def _page_map_match(status: str = "matched") -> PageMapMatch:
    return PageMapMatch(
        keyword="gutter guard cost",
        domain="mastershield.com",
        status=status,
        canonical_url="/gutter-guard-cost",
        matched_url="/gutter-guard-cost",
        matched_entry_status="live" if status == "matched" else None,
        existing_content_check=(
            "Existing page found: /gutter-guard-cost (status live, 7 clicks, 1200 impressions). "
            "Refresh or extend this URL; do not create a duplicate."
        ),
        page_map_available=True,
        page_map_entry_count=59,
        confidence=0.9,
        requires_human_review=False,
        provenance="Page Map matcher",
    )


def test_fallback_uses_resolved_page_map_match():
    directive = SimpleNamespace(
        id="directive-1",
        keyword="gutter guard cost",
        directive_type="create_new_page",
        recommended_asset="cluster",
        content_angle="Cost-focused failure analysis.",
        confidence=0.5,
        priority=1,
        handoff_agent="architect",
        requires_human_review=False,
    )
    result = _fallback(directive, page_map=_page_map_match("matched"))
    skeleton = result["skeleton"]
    assert result["canonical_url"] == "/gutter-guard-cost"
    assert result["page_map_status"] == "matched"
    assert skeleton["canonical_url"] == "/gutter-guard-cost"
    assert skeleton["page_map_status"] == "matched"
    assert "Existing page found" in skeleton["existing_content_check"]
    assert not any("Page Map validation and canonical URL" in q for q in skeleton["open_questions"])
    assert "Existing page matched" in skeleton["intent_verdict"]


def test_fallback_keeps_page_map_blocker_when_review_required():
    directive = SimpleNamespace(
        id="directive-1",
        keyword="gutter guard cost",
        directive_type="create_new_page",
        recommended_asset="cluster",
        content_angle="Cost-focused failure analysis.",
        confidence=0.5,
        priority=1,
        handoff_agent="architect",
        requires_human_review=False,
    )
    review = PageMapMatch(
        keyword="gutter guard cost",
        domain="mastershield.com",
        status="review_required",
        canonical_url="/gutter-guard-cost",
        existing_content_check=(
            "Existing content check could not be completed: The Page Map has no entries."
        ),
        page_map_available=False,
        page_map_entry_count=0,
        confidence=0.2,
        requires_human_review=True,
        provenance="Page Map matcher",
    )
    result = _fallback(directive, page_map=review)
    skeleton = result["skeleton"]
    assert result["page_map_status"] == "review_required"
    assert any("[BLOCKS HANDOFF]" in q and "Page Map review required" in q for q in skeleton["open_questions"])
    assert any("Page Map:" in reason for reason in result["rejection_reasons"])


def _seed_plan(
    db,
    *,
    page_map_status: str = "review_required",
    human_approval_status: str = "pending",
    page_map_confirmed: bool = False,
    page_map_match: dict | None = None,
    brand: str = "MasterShield",
    skeleton: dict | None = None,
):
    run = AnalysisRun(id=uuid4(), status="completed", started_by="admin", keyword_count=1)
    db.add(run)
    db.flush()

    plan_id = f"ep-{uuid4().hex[:12]}"
    payload = {
        "execution_plan_schema_version": "1.0",
        "plans": [
            {
                "execution_plan_id": plan_id,
                "keyword": "gutter guard cost",
                "plan_status": "skeleton",
                "canonical_url": "/gutter-guard-cost",
                "page_map_status": page_map_status,
                "human_approval_status": human_approval_status,
            }
        ],
    }
    batch = ExecutionPlanBatchModel(
        id=uuid4(),
        run_id=run.id,
        strategic_directive_batch_id=uuid4(),
        status="partial",
        payload=payload,
        source_snapshot={"phase": "skeleton"},
    )
    db.add(batch)
    db.flush()

    plan = ExecutionPlanItem(
        id=uuid4(),
        batch_id=batch.id,
        strategic_directive_id=uuid4(),
        execution_plan_id=plan_id,
        keyword="gutter guard cost",
        plan_status="skeleton",
        page_type="cluster",
        page_subtype="pricing",
        brand=brand,
        brand_deployment_mode="multi-brand",
        skeleton=skeleton,
        full_plan_payload=None,
        requires_human_review=True,
        human_approval_status=human_approval_status,
        confidence=0.2,
        priority=1,
        rejection_reasons=[],
        canonical_url="/gutter-guard-cost",
        page_map_status=page_map_status,
        page_map_match=page_map_match,
        page_map_confirmed=page_map_confirmed,
    )
    db.add(plan)
    db.commit()
    return run, plan


def test_get_execution_plans_overlays_live_approval_state(client, admin_user, db_session):
    from tests.conftest import login

    run, plan = _seed_plan(db_session)
    login(client, "testadmin", "adminpass")

    response = client.get(f"/api/analysis/runs/{run.id}/execution-plans")
    assert response.status_code == 200
    entry = response.json()["batch"]["plans"][0]
    assert entry["human_approval_status"] == "pending"
    assert entry["page_map_confirmed"] is False

    approve = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/approve-skeleton",
        json={"action": "approve", "page_map_confirmed": True},
    )
    assert approve.status_code == 200

    response = client.get(f"/api/analysis/runs/{run.id}/execution-plans")
    entry = response.json()["batch"]["plans"][0]
    assert entry["human_approval_status"] == "approved"
    assert entry["plan_status"] == "skeleton_approved"
    assert entry["page_map_confirmed"] is True


def test_approve_skeleton_requires_page_map_confirmation(client, admin_user, db_session):
    from tests.conftest import login

    run, plan = _seed_plan(db_session, page_map_status="review_required")
    login(client, "testadmin", "adminpass")

    blocked = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/approve-skeleton",
        json={"action": "approve"},
    )
    assert blocked.status_code == 409
    assert "page_map_confirmed" in blocked.json()["detail"]

    confirmed = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/approve-skeleton",
        json={"action": "approve", "page_map_confirmed": True},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["page_map_confirmed"] is True


def test_approve_skeleton_allows_matched_page_map(client, admin_user, db_session):
    from tests.conftest import login

    run, plan = _seed_plan(db_session, page_map_status="matched")
    login(client, "testadmin", "adminpass")

    response = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/approve-skeleton",
        json={"action": "approve"},
    )
    assert response.status_code == 200
    assert response.json()["human_approval_status"] == "approved"


def test_approve_skeleton_requires_confirmation_for_invalid_canonical(
    client, admin_user, db_session
):
    from tests.conftest import login

    run, plan = _seed_plan(
        db_session,
        page_map_status="new_page",
        page_map_match={
            "canonical_url_valid": False,
            "canonical_url_issues": ["canonical_url must start with '/'"],
        },
    )
    login(client, "testadmin", "adminpass")

    blocked = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/approve-skeleton",
        json={"action": "approve"},
    )
    assert blocked.status_code == 409
    assert "canonical URL is invalid" in blocked.json()["detail"]

    confirmed = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/approve-skeleton",
        json={"action": "approve", "page_map_confirmed": True},
    )
    assert confirmed.status_code == 200
