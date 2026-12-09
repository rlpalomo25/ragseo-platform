"""Writer handoff from an approved Doc 153 Phase 2 full plan.

The router/writer pipeline can also start from free text, but a plan-origin
job may only start once a human has approved the full plan (``plan_status``
and ``human_approval_status`` both ``approved``). This module is the single
gate and the single translation layer from the structured plan into the
writer/auditor agent input. Nothing here invents plan content: the approved
payload is passed through verbatim so the writer consumes exactly what was
approved.

``pending_sot`` is deliberately not writer-ready (Doc 153 Step 6C), and
``skeleton_approved`` is only Phase 2 intake. Both are rejected.
"""

from __future__ import annotations

from typing import Any

from app.models import ExecutionPlanItem
from app.schemas.execution_plan import FullExecutionPlan

PAGE_TYPE_DOCS = {"pillar": "160", "cluster": "161", "local": "162"}

# Docs that are useful supplementary retrieval for any plan-origin writer
# call. Governing docs (writer playbook + brand module + page-type structure)
# are loaded separately by the writer from brand/content_type.
PLAN_SUPPLEMENTARY_DOCS = ("153", "155", "193", "141", "144")


class PlanHandoffError(ValueError):
    """Raised when a plan is not eligible for writer handoff (→ HTTP 409)."""


def validate_plan_for_handoff(plan: ExecutionPlanItem) -> FullExecutionPlan:
    """Gate + re-validate the stored full plan.

    Re-validating on every handoff (create, revision, retry) means a payload
    that was edited or corrupted after approval can never reach the writer.
    """
    if plan.plan_status != "approved":
        raise PlanHandoffError(
            f"Execution plan is '{plan.plan_status}', not 'approved'. "
            "A plan can only be handed to the writer after the full plan is approved."
        )
    if plan.human_approval_status != "approved":
        raise PlanHandoffError(
            "Execution plan human approval is "
            f"'{plan.human_approval_status}', not 'approved'. Approve the full plan first."
        )
    if plan.brand in ("", "assigned-brand-review"):
        raise PlanHandoffError(
            "Execution plan has no resolved brand. Resolve the brand owner before "
            "handing the plan to the writer."
        )
    if not plan.full_plan_payload:
        raise PlanHandoffError(
            "Execution plan has no full plan payload. Generate Doc 153 Phase 2 and "
            "approve it before starting the writer."
        )

    try:
        return FullExecutionPlan.model_validate(plan.full_plan_payload)
    except Exception as exc:
        raise PlanHandoffError(f"Stored full plan failed validation: {exc}") from exc


def _structure_summary(plan: FullExecutionPlan) -> str:
    lines = []
    for section in plan.structure.h2_sections:
        subs = ", ".join(section.h3_subsections) or "(no H3s)"
        lines.append(f"- {section.h2} [{section.narrative_role}] → {subs}")
    return "\n".join(lines)


def build_writer_request(plan: ExecutionPlanItem, full_plan: FullExecutionPlan) -> str:
    """Readable brief stored on the job and shown in the jobs UI."""
    canonical = full_plan.canonical_url or plan.canonical_url or "not assigned"
    targets = full_plan.execution_targets
    target_line = (
        f"{targets.word_count_min}-{targets.word_count_max} words, at least "
        f"{targets.min_citation_blocks} citation blocks, "
        f"{targets.min_trust_points} trust points, {targets.min_ctas} CTAs."
    )
    return f"""Write the approved Doc 153 execution plan for "{plan.keyword}".

H1: {full_plan.structure.h1}
Page type: {plan.page_type} / {plan.page_subtype}
Brand: {plan.brand}
Canonical URL: {canonical}
Win vector: {full_plan.win_vector}
Content angle: {full_plan.content_angle}
Primary keyword: {full_plan.keyword}
Execution targets: {target_line}

Structure (exact order):
{_structure_summary(full_plan)}

The human-approved full plan is attached below and is binding. Do not add,
remove, reorder, or rename its H1/H2 sections. Do not invent metrics, prices,
claims, links, FAQ sources, or citations beyond the plan and the doctrine
provided."""


def build_writer_input(
    plan: ExecutionPlanItem,
    full_plan: FullExecutionPlan,
    revision_feedback: str | None = None,
) -> dict[str, Any]:
    """Agent input for a writer run anchored to an approved full plan."""
    skeleton = plan.skeleton or {}
    page_doc = PAGE_TYPE_DOCS.get(plan.page_type)
    applicable_docs = list(PLAN_SUPPLEMENTARY_DOCS)
    if page_doc and page_doc not in applicable_docs:
        applicable_docs.append(page_doc)

    input_data: dict[str, Any] = {
        "request": build_writer_request(plan, full_plan),
        "brand": plan.brand,
        "content_type": plan.page_subtype or plan.page_type,
        "execution_plan_id": plan.execution_plan_id,
        "execution_plan": full_plan.model_dump(mode="json"),
        # Fields fixed by the approved Phase 1 skeleton. The writer applies
        # these after generation so the plan stays authoritative.
        "execution_plan_locked": {
            "h1": skeleton.get("h1") or full_plan.structure.h1,
            "meta_title": skeleton.get("meta_title"),
        },
        "canonical_url": full_plan.canonical_url or plan.canonical_url,
        "page_type": plan.page_type,
        "page_subtype": plan.page_subtype,
        "applicable_docs": applicable_docs,
    }
    if revision_feedback:
        input_data["revision_feedback"] = revision_feedback
    return input_data


def plan_context_for_auditor(plan: ExecutionPlanItem) -> dict[str, Any]:
    """Auditor-visible plan context (no path to the plan is omitted silently)."""
    return {
        "execution_plan_id": plan.execution_plan_id,
        "canonical_url": plan.canonical_url,
        "page_type": plan.page_type,
        "page_subtype": plan.page_subtype,
        "execution_plan": plan.full_plan_payload,
    }
