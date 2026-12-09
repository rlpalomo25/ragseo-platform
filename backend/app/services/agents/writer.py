
"""RAGSEO Writer Agent.

Generates content drafts grounded in the governing doctrine for the detected
brand: the brand's writer playbook (Doc 316/320/324), its brand module
(Doc 130/131/132), and — for MasterShield — the page-structure companion
matching the content type (Doc 316-* series). Supplementary doctrine is
pulled via hybrid retrieval. Output carries a provenance stamp of every doc
version used (Doc 329/C17).
"""

import json

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.services.agent_runner import build_retrieval_context
from app.services.agents.llm_output import (
    generate_validated,
    parse_meta_content_response,
)
from app.services.doctrine import (
    BRAND_CONFIG,
    WRITER_CORE_DOCS,
    detect_brand,
    kb_docs_for,
    load_governing_docs,
    structure_doc_for,
)
from app.services.external_data import build_market_context
from app.services.learning_loop import build_learning_context
from app.services.llm_client import CACHE_BREAK, call_llm

WRITER_SYSTEM_PROMPT = """You are the RAGSEO Writer Agent. You produce content drafts that comply exactly with the RAGSEO doctrine excerpts provided to you.

## Hard Rules (Doc 230 mandatory enforcement)
- Follow the Execution Plan / request structure exactly; do not invent H1/H2/H3 headings that contradict it.
- AEGIS 5X: minimum 2 Guardians explained per article where doctrine requires it; each Guardian follows problem -> mechanism -> outcome.
- Trust: every claim Level 2+ minimum; at least one Level 3 or 4 claim per article. Trust flow: early authority, mid transparency, late social proof.
- CTA type must match what the request specifies; never soften or harden it.
- Zero-click defense: include deeper explanation that can't be easily summarized.
- Match the brand voice defined in the brand module excerpt exactly.

## Facts and sources (KB Master Library, Docs 114, 113, 110 — mandatory)
- MasterShield: every brand fact, stat, quote and proof point must come from Doc 114-KB (KB Master Library, publishable rows). If a fact is not there, do not use it, even if Doc 114 lists it. Verbatim Quote rows are reproduced word for word.
- Doc 114 governs usage rules: trademark symbols, attribution, story and quote locks. For Klean Gutter and MMGG, Doc 114 and the brand module are the fact source.
- Every outside citation must come from Doc 113 and must have a Scope Note. A Doc 113 claim with no Scope Note is unverified: do not use it. Never state a claim more broadly than its Scope Note allows.
- Brand vs. dealer (Doc 110 Constraint 15): the brand owns the design, materials, engineering and product warranty; local independent dealers sell, price, finance and install. Never give a fixed installed price.

## Output Format (mandatory)
Respond with EXACTLY this structure and nothing else:

===RAGSEO_META===
{"title": "...", "meta_title": "...", "meta_description": "...", "archetype": "...", "content_type": "...", "brand": "..."}
===RAGSEO_CONTENT===
<the full content draft in markdown>

The meta block must be a single valid JSON object on one line. The content section is the draft itself in markdown."""


class WriterMeta(BaseModel):
    title: str = Field(min_length=1)
    meta_title: str = Field(min_length=1)
    meta_description: str = Field(min_length=1)
    archetype: str | None = None
    content_type: str | None = None
    brand: str | None = None

    @field_validator(
        "title",
        "meta_title",
        "meta_description",
        "archetype",
        "content_type",
        "brand",
        mode="before",
    )
    @classmethod
    def coerce_string(cls, v):
        if isinstance(v, str) or v is None:
            return v
        if isinstance(v, (int, float, bool)):
            return str(v)
        if isinstance(v, dict):
            for key in ("primary", "value", "name", "label"):
                if key in v and isinstance(v[key], str):
                    return v[key]
            prims = [val for val in v.values() if isinstance(val, (str, int, float, bool))]
            return str(prims[0]) if prims else json.dumps(v)
        return json.dumps(v)


def _assert_approved_plan(db: DBSession, input_data: dict) -> None:
    """Refuse a plan-origin writer run unless the stored plan is approved.

    The orchestration path already gates this, but the writer is also reachable
    through the direct agent-run API. Re-checking here is what makes "only
    approved full plans reach the writer" true at the agent boundary too.
    """
    from app.models.analysis import ExecutionPlanItem

    plan_id = input_data.get("execution_plan_id")
    if not plan_id:
        raise ValueError("A plan-origin writer run requires 'execution_plan_id'")

    plan = db.query(ExecutionPlanItem).filter(ExecutionPlanItem.execution_plan_id == plan_id).first()
    if plan is None:
        raise ValueError(f"Execution plan {plan_id} not found")
    if plan.plan_status != "approved" or plan.human_approval_status != "approved":
        raise ValueError(
            f"Execution plan {plan_id} is not approved "
            f"(status '{plan.plan_status}', approval '{plan.human_approval_status}')"
        )
    if plan.full_plan_payload != input_data.get("execution_plan"):
        raise ValueError(f"Input plan for {plan_id} does not match the approved stored plan")


def run_writer(db: DBSession, input_data: dict) -> dict:
    request_text = input_data.get("request", "")
    if not request_text:
        raise ValueError("Missing 'request' field in input_data")

    if input_data.get("execution_plan"):
        _assert_approved_plan(db, input_data)

    brand_input = input_data.get("brand") or ""
    brand = detect_brand(brand_input) if brand_input else detect_brand(request_text)
    content_type = input_data.get("content_type")

    # 1. Governing doctrine: writer playbook + brand module (+ structure doc).
    config = BRAND_CONFIG.get(brand)
    governing_nums: list[str] = ["100"]  # Master Content Doctrine always applies
    if config:
        governing_nums += [config["writer_doc"], config["brand_module"]]
    structure_num = structure_doc_for(content_type)
    if structure_num and structure_num not in governing_nums:
        governing_nums.append(structure_num)

    for num in WRITER_CORE_DOCS + kb_docs_for(brand, "writer"):
        if num not in governing_nums:
            governing_nums.append(num)

    governing_context, provenance = load_governing_docs(
        db, governing_nums, max_chars_each=get_settings().agent_doc_max_chars
    )

    # 2. Supplementary retrieval for anything the governing docs don't cover.
    supplement_query = f"{request_text} {content_type or ''} {brand}".strip()
    supplement_context, sources = build_retrieval_context(
        db,
        supplement_query,
        top_k=6,
        doc_numbers=input_data.get("applicable_docs") or None,
    )
    loaded_numbers = {p["doc_number"] for p in provenance}
    extra_sources = [s for s in sources if s["doc_number"] not in loaded_numbers]

    # 3. Market data (GSC/GA4/calls/leads/competitors) if available.
    market_context, market_sources = build_market_context(db, brand) if brand else ("", [])
    learning_context, learning_sources = build_learning_context(db, brand) if brand else ("", [])

    user_message = f"""## Governing Doctrine (source of truth — comply exactly)
{governing_context}
{CACHE_BREAK}
## Supplementary Doctrine Excerpts
{supplement_context if extra_sources else "(none beyond governing docs)"}

{"## Supporting Market Data" + chr(10) + market_context if market_context else ""}

{"## Performance Memory — what past published content measured (be informed, do NOT copy)" + chr(10) + learning_context if learning_context else ""}

## Writing Request
{request_text}

Brand: {brand}
Content type: {content_type or "determine from request"}
"""

    execution_plan = input_data.get("execution_plan")
    if execution_plan:
        locked = input_data.get("execution_plan_locked") or {}
        user_message += f"""
## Approved Execution Plan (Doc 153 Phase 2 — BINDING)
This is the human-approved plan. It is the brief, not a suggestion. Use its
structure, TL;DR, narrative roles, Payoff Law (pays_off/opens), keyword
bundle, competitor coverage, existing-content check, media plan, citation
blocks, schema plan, trust points, CTA plan, AEGIS guardians, zero-click
element, entity enforcement, internal links, prohibited moves, honesty
constraints, execution targets, and FAQ questions exactly as written. Do not
invent anything it does not contain.

```json
{json.dumps(execution_plan, indent=2, sort_keys=True)}
```

### Locked fields (must match exactly)
- H1: {locked.get("h1") or execution_plan.get("structure", {}).get("h1") or "(use plan H1)"}
- Meta title: {locked.get("meta_title") or "(derive from plan)"}
- Canonical URL: {input_data.get("canonical_url") or "(none)"}
- H2 order: keep the plan's order; never add, remove, or rename an H2.
"""

    revision_feedback = input_data.get("revision_feedback")
    if revision_feedback:
        user_message += f"""
## Revision Feedback — the previous draft FAILED audit. Fix every finding.
{revision_feedback}
"""

    user_message += "\nWrite the draft now, following the output format exactly."

    def _parse(response: str) -> tuple[dict, str]:
        meta_raw, content = parse_meta_content_response(response)
        try:
            parsed_meta = WriterMeta(**meta_raw).model_dump()
        except ValidationError as e:
            raise ValueError(f"Writer meta block failed validation: {e}") from e
        if not content.strip():
            raise ValueError("Writer returned an empty article body")
        return parsed_meta, content

    # One repair attempt: a malformed meta block re-prompts with the errors
    # instead of failing the whole job.
    meta, content_markdown = generate_validated(
        call_llm,
        system_prompt=WRITER_SYSTEM_PROMPT,
        user_message=user_message,
        validate=_parse,
        max_tokens=16000,
    )

    execution_plan = input_data.get("execution_plan")
    if execution_plan:
        # Doc 153's JSON Drift Prevention Rule: the approved plan owns these
        # fields, so the plan wins over the model's meta block.
        structure = execution_plan.get("structure") or {}
        locked = input_data.get("execution_plan_locked") or {}
        if structure.get("h1"):
            meta["title"] = structure["h1"]
        if locked.get("meta_title"):
            meta["meta_title"] = locked["meta_title"]

    output = {**meta, "content_markdown": content_markdown}
    if execution_plan:
        output["execution_plan_id"] = input_data.get("execution_plan_id")

    return {
        "agent": "writer",
        "brand": brand,
        "provenance": provenance,
        "supplementary_sources": extra_sources,
        "market_sources": market_sources,
        "learning_sources": learning_sources,
        "output": output,
    }
