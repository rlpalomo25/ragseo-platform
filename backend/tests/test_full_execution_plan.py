"""Doc 153 Phase 2 (full execution plan) contract tests."""

import copy
from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.models import ExecutionPlanItem
from app.schemas.execution_plan import DECISION_AXIS_PENDING, FullExecutionPlan
from app.services.analysis.full_plan import (
    _OUTPUT_TEMPLATE,
    DOCTRINE_GAP_NOTE,
    FullPlanGateError,
    _mechanical_errors,
    _recompute_image_budget,
    _sanitize_unavailable_doctrine,
    check_full_plan_gate,
    generate_full_execution_plan,
)
from pydantic import ValidationError

from tests.test_execution_plan import _seed_plan, _skeleton


def _full_plan_payload(skeleton: dict) -> dict:
    """A FullExecutionPlan payload that is anchored to ``skeleton`` exactly."""
    h2 = skeleton["h2_sections"][0]
    return {
        "plan_id": "PLAN-gutter-guard-cost-20261204-01",
        "directive_id": "directive-1",
        "keyword": skeleton["primary_keyword"],
        "brand_deployment": {
            "mode": "multi-brand",
            "brands": [{"name": "MasterShield", "role": "premium"}],
        },
        "page_type": skeleton["page_type"],
        "page_subtype": skeleton["page_subtype"],
        "page_classification": "brand-conversion",
        "win_vector": skeleton["win_vector"],
        "content_angle": skeleton["content_angle"],
        "intent_verdict": skeleton["intent_verdict"],
        "archetype_primary": skeleton["archetype_primary"],
        "archetype_secondary": skeleton["archetype_secondary"],
        "decision_axis": DECISION_AXIS_PENDING,
        "intake_override_used": False,
        "buyer_state": {
            "primary": "first_time_buyer",
            "secondary": None,
            "bias_guardrail": "Do not overemphasize replacement-buyer urgency.",
        },
        "language_translation": {
            "internal_terms_to_avoid": ["intake resistance"],
            "preferred_homeowner_translations": {"intake resistance": "clogging"},
        },
        "narrative_attack": {
            "reader_starting_belief": "Cheaper guards save money.",
            "reader_hidden_fear": "I'll pay for cleanings anyway.",
            "category_misunderstanding": "Price reflects quality.",
            "standard_to_install": "Total cost of ownership.",
            "what_not_to_overemphasize": "Material thickness.",
            "final_belief": "The engineered system costs less over time.",
        },
        "structure": {
            "h1": skeleton["h1"],
            "tldr": {
                "purpose": "decision_brief",
                "voice_direction": "Practical Advisor",
                "bullets": list(skeleton["key_takeaways"]),
                "above_fold_faqs": [
                    {"question": q, "answer_direction": "Direct cost range, then the catch."}
                    for q in skeleton["above_fold_faqs"]
                ],
                "required_elements": ["core_tension"],
                "writing_direction": "Hook via total-cost reframe.",
            },
            "h2_sections": [
                {
                    "h2": h2["h2"],
                    "h3_subsections": list(h2.get("h3_subsections", [])),
                    "purpose": "Reframe price as total cost.",
                    "word_count_range": "600-800",
                    "content_direction": "Open on a homeowner who bought the cheap guard twice.",
                    "narrative_role": h2["narrative_role"],
                    "structural_layer": "Tension",
                    "emotional_stage": "Clarity",
                    "strategic_why": h2["strategic_why"],
                    "voice_direction": "Practical Advisor",
                    "section_priority": "core",
                    "pays_off": "The reader sees why the sticker price is misleading.",
                    "opens": "What actually drives the real cost?",
                    "required_media": [],
                    "competitor_handling": None,
                    "schema_applicable": ["Article"],
                    "field_story_required": None,
                    "required_knowledge_graph": [],
                }
            ],
        },
        "narrative_rationale": {
            "core_argument": "The cheap guard costs more once failure is counted.",
            "section_progression": [
                {
                    "section_h2": h2["h2"],
                    "role": h2["narrative_role"],
                    "what_it_must_establish": "Price alone is the wrong comparison.",
                }
            ],
        },
        "novelty_lead": None,
        "sequence_deviation": None,
        "keyword_bundle_mapping": [],
        "competitor_coverage_map": [],
        "existing_content_check": {
            "already_owned": [],
            "must_not_contradict": [],
            "link_instead_of_explain": [],
            "summary": skeleton["existing_content_check"],
        },
        "canonical_url": skeleton.get("canonical_url"),
        "media_plan": {
            "image_budget": {
                "value": 1,
                "target_body_words": 1500,
                "competitor_avg_images": 2,
                "page_type_floor": 2,
            },
            "image_style_note": "Clean technical diagrams, consistent palette.",
            "images_required": [],
        },
        "citation_intent_map": {"blocks": [], "minimum_required": 0},
        "citation_resource_assignments": [],
        "prebuilt_citation_blocks": [],
        "schema_plan": {
            "required_schemas": [
                {"type": "Article", "placement": "global", "key_properties": [], "purpose": "Baseline article schema."}
            ],
            "notes": None,
        },
        "trust_callout_plan": {"points": [], "minimum_required": 0},
        "cta_plan": {
            "primary_cta": {
                "placement": "end",
                "type": "soft",
                "intent": "education",
                "language_direction": "See what a guard actually costs over 10 years.",
            },
            "secondary_ctas": [],
        },
        "aegis_guardians": [],
        "zero_click_element": None,
        "multi_version_plan": None,
        "execution_targets": {
            "min_citation_blocks": 3,
            "min_trust_points": 2,
            "min_ctas": 1,
            "trust_level": "medium",
            "word_count_min": 1200,
            "word_count_max": 1800,
            "page_type_compliance": "Cluster: page_type floor, net-new.",
        },
        "internal_linking_plan": {"links": [], "minimum_required": 2},
        "entity_enforcement": {"required_entities": []},
        "citation_priority": {"primary": None, "secondary": []},
        "prohibited_moves": ["Do not quote a specific price without a disclaimer."],
        "honesty_constraints": [],
        "proof_entity_ownership": None,
        "faq_section": [
            {
                "question": skeleton["above_fold_faqs"][0],
                "source": f"paa_row: \"{skeleton['above_fold_faqs'][0]}\"",
                "answer_direction": "Give the range, then the total-cost catch.",
                "strategist_added": False,
            }
        ],
        "doctrine_gaps": [],
        "created_date": "2026-12-04",
    }


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

def test_full_execution_plan_accepts_valid_payload():
    skeleton = _skeleton()
    plan = FullExecutionPlan.model_validate(_full_plan_payload(skeleton))
    assert plan.keyword == skeleton["primary_keyword"]
    assert plan.structure.h2_sections[0].h2 == skeleton["h2_sections"][0]["h2"]


def test_full_execution_plan_rejects_unknown_fields():
    payload = _full_plan_payload(_skeleton())
    payload["unsupported"] = "no"
    with pytest.raises(ValidationError):
        FullExecutionPlan.model_validate(payload)


def test_full_execution_plan_requires_signal_on_refute():
    payload = _full_plan_payload(_skeleton())
    payload["competitor_coverage_map"] = [
        {"point": "guards clog in winter", "disposition": "refute"}
    ]
    with pytest.raises(ValidationError):
        FullExecutionPlan.model_validate(payload)


def test_full_execution_plan_rejects_long_citation_block():
    payload = _full_plan_payload(_skeleton())
    payload["prebuilt_citation_blocks"] = [
        {
            "id": "CIT-1",
            "type": "definition",
            "placement_section": "Intro",
            "canon_truth_ref": None,
            "answer_format_pattern": "observation-first",
            "exact_statement": "One. Two. Three. Four. Five.",
            "doc_113_refs": [],
            "brand_applies_to": "all",
        }
    ]
    with pytest.raises(ValidationError):
        FullExecutionPlan.model_validate(payload)


# ---------------------------------------------------------------------------
# Mechanical checks
# ---------------------------------------------------------------------------

def test_mechanical_errors_empty_for_anchored_plan():
    skeleton = _skeleton()
    plan = FullExecutionPlan.model_validate(_full_plan_payload(skeleton))
    assert _mechanical_errors(plan, skeleton) == []


def test_mechanical_errors_flags_win_vector_drift():
    skeleton = _skeleton()
    payload = _full_plan_payload(skeleton)
    payload["win_vector"] = "A completely different win vector."
    plan = FullExecutionPlan.model_validate(payload)
    errors = _mechanical_errors(plan, skeleton)
    assert any("win_vector" in e for e in errors)


def test_mechanical_errors_flags_h2_reorder():
    skeleton = _skeleton()
    second_h2 = copy.deepcopy(skeleton["h2_sections"][0])
    second_h2["h2"] = "What Changes at Year Three"
    skeleton["h2_sections"].append(second_h2)

    payload = _full_plan_payload(skeleton)
    first_section = payload["structure"]["h2_sections"][0]
    second_section = copy.deepcopy(first_section)
    second_section["h2"] = second_h2["h2"]
    # Reversed relative to the skeleton's order.
    payload["structure"]["h2_sections"] = [second_section, first_section]
    payload["narrative_rationale"]["section_progression"] = [
        {"section_h2": s["h2"], "role": s["narrative_role"], "what_it_must_establish": "x"}
        for s in payload["structure"]["h2_sections"]
    ]
    plan = FullExecutionPlan.model_validate(payload)
    errors = _mechanical_errors(plan, skeleton)
    assert any("h2_sections headings/order drifted" in e for e in errors)


def test_mechanical_errors_flags_consecutive_narrative_role():
    skeleton = _skeleton()
    second = copy.deepcopy(skeleton["h2_sections"][0])
    second["h2"] = "Second Section"
    skeleton["h2_sections"].append(second)
    payload = _full_plan_payload(skeleton)
    second_full = copy.deepcopy(payload["structure"]["h2_sections"][0])
    second_full["h2"] = "Second Section"
    payload["structure"]["h2_sections"].append(second_full)
    plan = FullExecutionPlan.model_validate(payload)
    errors = _mechanical_errors(plan, skeleton)
    assert any("share narrative_role" in e for e in errors)


def test_mechanical_errors_requires_field_story_for_mechanism_sections():
    skeleton = _skeleton()
    skeleton["h2_sections"][0]["narrative_role"] = "mechanism_explanation"
    payload = _full_plan_payload(skeleton)
    payload["structure"]["h2_sections"][0]["narrative_role"] = "mechanism_explanation"
    payload["narrative_rationale"]["section_progression"][0]["role"] = "mechanism_explanation"
    plan = FullExecutionPlan.model_validate(payload)
    errors = _mechanical_errors(plan, skeleton)
    assert any("field_story_required" in e for e in errors)


def test_mechanical_errors_flags_missing_faq_source():
    skeleton = _skeleton()
    payload = _full_plan_payload(skeleton)
    # Schema only enforces min_length=1, so whitespace passes it; the
    # mechanical check is what catches a source that is blank in substance.
    payload["faq_section"][0]["source"] = " "
    plan = FullExecutionPlan.model_validate(payload)
    errors = _mechanical_errors(plan, skeleton)
    assert any("missing a source" in e for e in errors)


def test_mechanical_errors_flags_too_many_strategist_added_faqs():
    skeleton = _skeleton()
    payload = _full_plan_payload(skeleton)
    payload["faq_section"] = [
        {"question": f"Q{i}", "source": "strategist_added", "answer_direction": "x", "strategist_added": True}
        for i in range(3)
    ]
    plan = FullExecutionPlan.model_validate(payload)
    errors = _mechanical_errors(plan, skeleton)
    assert any("strategist_added entries" in e for e in errors)


# ---------------------------------------------------------------------------
# Sanitization
# ---------------------------------------------------------------------------

def test_sanitize_strips_knowledge_graph_and_doc113_refs():
    skeleton = _skeleton()
    payload = _full_plan_payload(skeleton)
    payload["structure"]["h2_sections"][0]["required_knowledge_graph"] = [
        {"doc": "430", "ref": "truth-1", "purpose": "establish_authority"}
    ]
    payload["citation_resource_assignments"] = [
        {
            "assignment_id": "CRA-1",
            "section": "Intro",
            "citation_block_id": "CIT-1",
            "doc_113_ref": "stat-1",
            "usage_note": "x",
        }
    ]
    payload["prebuilt_citation_blocks"] = [
        {
            "id": "CIT-1",
            "type": "definition",
            "placement_section": "Intro",
            "canon_truth_ref": "truth-1",
            "answer_format_pattern": "observation-first",
            "exact_statement": "A short statement.",
            "doc_113_refs": [],
            "brand_applies_to": "all",
        }
    ]
    payload["decision_axis"] = "something the LLM invented"
    plan = FullExecutionPlan.model_validate(payload)
    _sanitize_unavailable_doctrine(plan)
    assert plan.structure.h2_sections[0].required_knowledge_graph == []
    assert plan.citation_resource_assignments[0].doc_113_ref is None
    assert plan.prebuilt_citation_blocks[0].canon_truth_ref is None
    assert plan.decision_axis == DECISION_AXIS_PENDING
    assert DOCTRINE_GAP_NOTE in plan.doctrine_gaps


def test_sanitize_keeps_refs_found_in_loaded_doctrine():
    skeleton = _skeleton()
    payload = _full_plan_payload(skeleton)
    payload["structure"]["h2_sections"][0]["required_knowledge_graph"] = [
        {"doc": "430", "ref": "SU-CC-002", "purpose": "establish_authority"},
        {"doc": "430", "ref": "INVENTED-9", "purpose": "provide_proof"},
    ]
    payload["citation_resource_assignments"] = [
        {"assignment_id": "CRA-1", "section": "Intro", "citation_block_id": "CIT-1",
         "doc_113_ref": "Doc 113 §4.1", "usage_note": "x"},
        {"assignment_id": "CRA-2", "section": "Intro", "citation_block_id": "CIT-1",
         "doc_113_ref": "§9.9", "usage_note": "x"},
    ]
    payload["prebuilt_citation_blocks"] = [
        {
            "id": "CIT-1",
            "type": "definition",
            "placement_section": "Intro",
            "canon_truth_ref": "SU-CC-002",
            "answer_format_pattern": "observation-first",
            "exact_statement": "A short statement.",
            "doc_113_refs": ["FPL-GTR-227", "made-up"],
            "brand_applies_to": "all",
        }
    ]
    doc_texts = {
        "113": "## 4.0 Bank\n### 4.1 Source: III\nclaim [FPL-GTR-227] Scope Note: ...",
        **dict.fromkeys(("430", "431", "432", "433", "434"), "entity SU-CC-002 ..."),
    }
    plan = FullExecutionPlan.model_validate(payload)
    _sanitize_unavailable_doctrine(plan, doc_texts)

    refs = [r.ref for r in plan.structure.h2_sections[0].required_knowledge_graph]
    assert refs == ["SU-CC-002"]
    assert plan.citation_resource_assignments[0].doc_113_ref == "Doc 113 §4.1"
    assert plan.citation_resource_assignments[1].doc_113_ref is None
    assert plan.prebuilt_citation_blocks[0].canon_truth_ref == "SU-CC-002"
    assert plan.prebuilt_citation_blocks[0].doc_113_refs == ["FPL-GTR-227"]
    assert DOCTRINE_GAP_NOTE not in plan.doctrine_gaps
    removed = [g for g in plan.doctrine_gaps if g.startswith("Removed unverifiable")]
    assert removed and "INVENTED-9" in removed[0] and "9.9" in removed[0]


def test_recompute_image_budget_uses_doc_153_formula():
    skeleton = _skeleton()
    payload = _full_plan_payload(skeleton)
    payload["media_plan"]["image_budget"] = {
        "value": 999,
        "target_body_words": 8000,
        "competitor_avg_images": 10,
        "page_type_floor": 2,
    }
    plan = FullExecutionPlan.model_validate(payload)
    _recompute_image_budget(plan)
    # max(ceil(8000/500)=16, ceil(10*1.2)=12, floor=2) == 16
    assert plan.media_plan.image_budget.value == 16


# ---------------------------------------------------------------------------
# Gate
# ---------------------------------------------------------------------------

def _item(**overrides) -> ExecutionPlanItem:
    defaults = {
        "id": uuid4(),
        "batch_id": uuid4(),
        "strategic_directive_id": uuid4(),
        "execution_plan_id": f"ep-{uuid4().hex[:12]}",
        "keyword": "gutter guard cost",
        "plan_status": "skeleton_approved",
        "page_type": "cluster",
        "page_subtype": "pricing",
        "brand": "MasterShield",
        "brand_deployment_mode": "multi-brand",
        "skeleton": _skeleton(),
        "full_plan_payload": None,
        "requires_human_review": True,
        "human_approval_status": "approved",
        "confidence": 0.6,
        "priority": 1,
        "rejection_reasons": [],
    }
    defaults.update(overrides)
    return ExecutionPlanItem(**defaults)


def test_gate_allows_approved_real_skeleton():
    check_full_plan_gate(_item())  # must not raise


def test_gate_rejects_non_approved_status():
    with pytest.raises(FullPlanGateError):
        check_full_plan_gate(_item(plan_status="skeleton"))


def test_gate_rejects_fallback_brand():
    with pytest.raises(FullPlanGateError):
        check_full_plan_gate(_item(brand="assigned-brand-review"))


def test_gate_rejects_placeholder_skeleton():
    placeholder = {
        "h1": "x",
        "win_vector": "Win vector pending human review and evidence validation.",
        "h2_sections": [{"h2": "Overview", "h3_subsections": [], "narrative_role": "hook", "strategic_why": "x"}],
    }
    with pytest.raises(FullPlanGateError):
        check_full_plan_gate(_item(skeleton=placeholder))


def test_gate_rejects_missing_skeleton():
    with pytest.raises(FullPlanGateError):
        check_full_plan_gate(_item(skeleton=None))


# ---------------------------------------------------------------------------
# End-to-end generation (LLM mocked — never calls out)
# ---------------------------------------------------------------------------

def _seed_full_plan_item(db, *, plan_status="skeleton_approved", brand="MasterShield", skeleton=None):
    run, plan = _seed_plan(
        db,
        page_map_status="matched",
        human_approval_status="approved",
        page_map_confirmed=True,
        brand=brand,
        skeleton=skeleton if skeleton is not None else _skeleton(),
    )
    plan.plan_status = plan_status
    db.commit()
    return run, plan


def test_generate_full_plan_success_with_mocked_llm(db_session, monkeypatch):
    import json as _json

    from app.services.analysis import full_plan as full_plan_module

    _run, plan = _seed_full_plan_item(db_session)
    skeleton = plan.skeleton
    canned = _full_plan_payload(skeleton)

    fake_settings = SimpleNamespace(anthropic_api_key="test-key", llm_model="test-model", llm_plan_max_tokens=16000, agent_doc_max_chars=250_000)
    monkeypatch.setattr(full_plan_module, "get_settings", lambda: fake_settings)
    monkeypatch.setattr(full_plan_module, "call_llm", lambda **kwargs: _json.dumps(canned))
    monkeypatch.setattr(full_plan_module, "_collect_serp_intelligence", lambda *a, **kw: {})

    result = generate_full_execution_plan(db_session, plan)
    db_session.commit()

    assert result["outcome"] == "generated"
    assert plan.plan_status == "pending_sot"
    assert plan.human_approval_status == "pending"
    assert plan.full_plan_payload is not None
    assert plan.full_plan_payload["decision_axis"] == DECISION_AXIS_PENDING
    assert DOCTRINE_GAP_NOTE in plan.full_plan_payload["doctrine_gaps"]
    assert plan.full_plan_generated_at is not None


def test_generate_full_plan_unavailable_without_llm(db_session, monkeypatch):
    from app.services.analysis import full_plan as full_plan_module

    _run, plan = _seed_full_plan_item(db_session)
    fake_settings = SimpleNamespace(anthropic_api_key="", llm_model="test-model", llm_plan_max_tokens=16000, agent_doc_max_chars=250_000)
    monkeypatch.setattr(full_plan_module, "get_settings", lambda: fake_settings)
    monkeypatch.setattr(full_plan_module, "_collect_serp_intelligence", lambda *a, **kw: {})

    result = generate_full_execution_plan(db_session, plan)
    db_session.commit()

    assert result["outcome"] == "unavailable"
    assert plan.plan_status == "skeleton_approved"  # unchanged — no templated fallback
    assert plan.full_plan_payload is None
    assert plan.full_plan_validation_errors


def test_generate_full_plan_rejected_on_drift(db_session, monkeypatch):
    import json as _json

    from app.services.analysis import full_plan as full_plan_module

    _run, plan = _seed_full_plan_item(db_session)
    skeleton = plan.skeleton
    canned = _full_plan_payload(skeleton)
    canned["win_vector"] = "Drifted away from the approved skeleton."

    fake_settings = SimpleNamespace(anthropic_api_key="test-key", llm_model="test-model", llm_plan_max_tokens=16000, agent_doc_max_chars=250_000)
    monkeypatch.setattr(full_plan_module, "get_settings", lambda: fake_settings)
    monkeypatch.setattr(full_plan_module, "call_llm", lambda **kwargs: _json.dumps(canned))
    monkeypatch.setattr(full_plan_module, "_collect_serp_intelligence", lambda *a, **kw: {})

    result = generate_full_execution_plan(db_session, plan)
    db_session.commit()

    assert result["outcome"] == "rejected"
    assert plan.plan_status == "skeleton_approved"
    assert plan.full_plan_payload is None
    assert any("win_vector" in e for e in result["errors"])


def test_generate_full_plan_raises_gate_error_when_not_approved(db_session):
    _run, plan = _seed_full_plan_item(db_session, plan_status="skeleton")
    with pytest.raises(FullPlanGateError):
        generate_full_execution_plan(db_session, plan)


# ---------------------------------------------------------------------------
# Router endpoints
# ---------------------------------------------------------------------------

def test_generate_full_plan_endpoint_gates_on_status(client, admin_user, db_session):
    from tests.conftest import login

    run, plan = _seed_full_plan_item(db_session, plan_status="skeleton")
    login(client, "testadmin", "adminpass")

    response = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/generate-full-plan"
    )
    assert response.status_code == 409


def test_generate_full_plan_endpoint_success(client, admin_user, db_session, monkeypatch):
    import json as _json

    from app.services.analysis import full_plan as full_plan_module

    from tests.conftest import login

    run, plan = _seed_full_plan_item(db_session)
    skeleton = plan.skeleton
    canned = _full_plan_payload(skeleton)

    fake_settings = SimpleNamespace(anthropic_api_key="test-key", llm_model="test-model", llm_plan_max_tokens=16000, agent_doc_max_chars=250_000)
    monkeypatch.setattr(full_plan_module, "get_settings", lambda: fake_settings)
    monkeypatch.setattr(full_plan_module, "call_llm", lambda **kwargs: _json.dumps(canned))
    monkeypatch.setattr(full_plan_module, "_collect_serp_intelligence", lambda *a, **kw: {})

    # The endpoint queues a Celery task; run it inline against the test DB.
    from app.routers import analysis as analysis_router

    results: dict = {}

    def fake_delay(run_id, plan_id):
        results["task"] = full_plan_module.generate_full_plan_by_id(db_session, run_id, plan_id)
        return SimpleNamespace(id="task-1")

    monkeypatch.setattr(analysis_router.full_plan_generate, "delay", fake_delay)
    monkeypatch.setattr(
        analysis_router.full_plan_generate,
        "AsyncResult",
        lambda task_id: SimpleNamespace(state="SUCCESS", result=results["task"]),
    )

    login(client, "testadmin", "adminpass")
    response = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/generate-full-plan"
    )
    assert response.status_code == 200
    assert response.json()["outcome"] == "queued"
    assert response.json()["task_id"] == "task-1"

    status = client.get(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/full-plan-task/task-1"
    )
    body = status.json()
    assert body["state"] == "done"
    assert body["outcome"] == "generated"
    assert body["plan_status"] == "pending_sot"

    overview = client.get(f"/api/analysis/runs/{run.id}/execution-plans")
    entry = overview.json()["batch"]["plans"][0]
    assert entry["full_plan_payload"] is not None
    assert entry["plan_status"] == "pending_sot"


def test_approve_full_requires_pending_sot(client, admin_user, db_session):
    from tests.conftest import login

    run, plan = _seed_full_plan_item(db_session)  # still skeleton_approved
    login(client, "testadmin", "adminpass")

    response = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/approve-full",
        json={"action": "approve"},
    )
    assert response.status_code == 409


def test_approve_full_approve_and_reject_cycle(client, admin_user, db_session):
    from tests.conftest import login

    run, plan = _seed_full_plan_item(db_session, plan_status="pending_sot")
    login(client, "testadmin", "adminpass")

    rejected = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/approve-full",
        json={"action": "reject", "reasons": ["needs a stronger CTA"]},
    )
    assert rejected.status_code == 200
    assert rejected.json()["plan_status"] == "skeleton_approved"

    db_session.refresh(plan)
    plan.plan_status = "pending_sot"
    db_session.commit()

    approved = client.post(
        f"/api/analysis/runs/{run.id}/execution-plans/{plan.execution_plan_id}/approve-full",
        json={"action": "approve"},
    )
    assert approved.status_code == 200
    assert approved.json()["plan_status"] == "approved"


def test_output_template_enumerates_schema_literals():
    # Regression (live run 9551f424, 2026-12-17): the prompt named shapes
    # but not the allowed literal values, so the LLM invented enum values
    # (and added language_direction to secondary CTAs) and validation
    # discarded the whole plan. The template must enumerate every literal
    # set the schema enforces.
    for needle in (
        "engineering_insight|field_experience|data_backed",
        "credibility|proof|myth_breaking|decision_reinforcement",
        "education|comparison|conversion",
        '"trust_level":"low|medium|high"',
        "never add language_direction to them",
        "first_time_buyer",
        "source-of-truth",
        "mechanism_explanation",
        "Tension Reset",
        "comparison_diagram",
        '"definition" | "comparison" | "failure" | "mechanism"',
    ):
        assert needle in _OUTPUT_TEMPLATE, needle
