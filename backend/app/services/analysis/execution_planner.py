"""Doc 153 Execution Plan generation, validation, fallback, and persistence.

Wires SERP intelligence from two sources:
  1. ``AnalysisKeywordSignal`` — per-keyword summary persisted during the analysis run.
  2. ``serp_report.build_report()`` — full SERP run detail from Google Drive exports
     including content gaps, related questions, competitor coverage, AI overview,
     dominant formats, and top URLs.

Both sources are optional. When SERP data is present it is injected into the LLM
prompt so the Execution Planner can make informed structure decisions per Doc 153
Steps 0A (Intent Gate), 0B (Existing Content Check), 0D (Competitor Coverage Map),
and Step 1 (Structure Generation).
"""

import json
import logging
from typing import Any
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models import (
    AnalysisKeywordSignal,
    ExecutionPlanBatch,
    ExecutionPlanItem,
    RouterDecision,
    StrategicDirectiveBatch,
)
from app.schemas.execution_plan import (
    ExecutionPlanBatch as ExecutionPlanBatchSchema,
)
from app.schemas.page_map import PageMapMatch
from app.services.agents.llm_output import extract_json, generate_validated
from app.services.analysis.page_map import (
    match_keywords,
)
from app.services.analysis.page_map import (
    normalise_keyword as normalise_page_map_keyword,
)
from app.services.doctrine import load_governing_docs
from app.services.llm_client import call_llm

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# SERP intelligence collection
# ---------------------------------------------------------------------------

def _collect_serp_intelligence(
    db: DBSession,
    run_id: str,
    keywords: list[str],
) -> dict[str, dict[str, Any]]:
    """Gather SERP data for each keyword from persisted signals and the live report.

    Returns ``{keyword_lower: {<merged SERP fields>}}`` for every keyword that
    has at least one SERP data point. Keywords with no SERP data are omitted.
    """
    serp_by_keyword: dict[str, dict[str, Any]] = {}
    normalised = {kw.strip().lower() for kw in keywords}

    # --- Source 1: persisted AnalysisKeywordSignal (fast, always available) ---
    signals = (
        db.query(AnalysisKeywordSignal)
        .filter(
            AnalysisKeywordSignal.run_id == run_id,
            AnalysisKeywordSignal.keyword.in_(normalised),
        )
        .all()
    )
    for sig in signals:
        kw = sig.keyword.strip().lower()
        has_serp = (
            sig.serp_page_type is not None
            or sig.serp_our_position is not None
            or sig.serp_content_gaps
        )
        if not has_serp:
            continue
        serp_by_keyword[kw] = {
            "page_type": sig.serp_page_type,
            "ai_overview": sig.serp_ai_overview,
            "our_position": sig.serp_our_position,
            "top_competitor": sig.serp_top_competitor,
            "content_gaps": sig.serp_content_gaps or [],
            "question_count": sig.serp_question_count,
            "provenance": sig.serp_provenance or "AnalysisKeywordSignal",
        }

    # --- Source 2: full SERP report from Drive (richer detail, may fail) ---
    try:
        from app.services.serp_report import build_report

        report = build_report()
        runs = (report or {}).get("runs") or []
        for run in runs:
            kw = (run.get("keyword") or "").strip().lower()
            if kw not in normalised:
                continue
            if run.get("parse_status") not in ("parsed", "text_fallback"):
                continue

            ai = run.get("ai_overview") or {}
            content_gaps = run.get("content_gaps") or []
            related_questions = run.get("related_questions") or []
            competitor_coverage = run.get("competitor_coverage") or []
            dominant_formats = run.get("dominant_formats") or []
            top_urls = run.get("top_urls") or []
            page_type = (run.get("page_type") or {})

            existing = serp_by_keyword.get(kw, {})
            existing.update({
                "page_type_detail": {
                    "primary_type": page_type.get("primary_type"),
                    "confidence": page_type.get("confidence"),
                    "evidence": page_type.get("evidence", []),
                },
                "content_gaps": content_gaps[:10],
                "related_questions": [
                    (q.get("question") if isinstance(q, dict) else str(q))
                    for q in related_questions[:15]
                ],
                "competitor_coverage": [
                    {
                        "point": c.get("point") or c.get("theme") or str(c),
                        "frequency": c.get("frequency"),
                    }
                    for c in (competitor_coverage[:10] if isinstance(competitor_coverage, list) else [])
                ],
                "dominant_formats": [
                    f.get("format") if isinstance(f, dict) else str(f)
                    for f in dominant_formats[:5]
                ],
                "top_urls": [
                    {"url": u.get("url"), "domain": u.get("domain")}
                    for u in top_urls[:5]
                ],
                "ai_overview_detail": {
                    "present": bool(ai.get("present")),
                    "summary": (ai.get("summary") or "")[:500],
                    "cited_sources": ai.get("cited_sources", [])[:5],
                },
                "analysis_date": run.get("analysis_date"),
                "provenance": f"SERP report run {run.get('run_id')}",
            })
            serp_by_keyword[kw] = existing
    except Exception:
        logger.debug("SERP report unavailable for execution planner — using persisted signals only")

    return serp_by_keyword


# ---------------------------------------------------------------------------
# Page Map matching (Doc 153 Step 0 / Step 0B)
# ---------------------------------------------------------------------------

def _collect_page_map_matches(
    db: DBSession,
    run_id: str,
    directives: list[Any],
) -> dict[str, PageMapMatch]:
    """Resolve each directive keyword against the persisted Page Map.

    Domain evidence comes from the run's ``AnalysisKeywordSignal`` rows. A
    keyword that appears under more than one domain is routed to human review
    rather than guessed.
    """
    keywords = [d.keyword for d in directives]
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

    return match_keywords(
        db,
        keywords,
        {key: sorted(values) for key, values in domains_by_keyword.items()},
        resolve_ambiguous_domain=False,
    )


def _sync_page_map_open_questions(
    questions: list[str],
    match: PageMapMatch,
) -> list[str]:
    """Keep Page Map open questions consistent with the resolved match."""
    cleaned = [
        q for q in questions
        if "Page Map validation" not in q and "Page Map" not in q
    ]
    if match.status == "review_required":
        cleaned.insert(
            0,
            f"[BLOCKS HANDOFF] Page Map review required: {match.existing_content_check}",
        )
    elif match.status == "cannibalization_risk":
        cleaned.insert(
            0,
            f"[BLOCKS HANDOFF] Cannibalization risk: {match.existing_content_check}",
        )
    elif match.status == "new_page" and not match.canonical_url_valid:
        cleaned.insert(
            0,
            "[BLOCKS HANDOFF] Proposed canonical URL is invalid: "
            + "; ".join(match.canonical_url_issues),
        )
    return cleaned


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


def _fallback_skeleton(
    directive: Any,
    serp: dict[str, Any] | None = None,
    page_map: PageMapMatch | None = None,
) -> dict[str, Any]:
    """Produce a deterministic skeleton, enriched with SERP and Page Map data."""
    page_type = directive.recommended_asset if directive.recommended_asset in ("pillar", "cluster", "local") else "cluster"
    subtype_map = {
        "pillar": "guide_pillar",
        "cluster": "mechanism",
        "local": "local_geographic",
    }

    open_questions: list[str] = []

    intent_parts = [f"Review required: {directive.keyword} routed as {directive.directive_type}."]
    above_fold_faqs: list[str] = []

    if serp:
        serp_pt = serp.get("page_type_detail", {}).get("primary_type") or serp.get("page_type")
        if serp_pt:
            intent_parts.append(f"SERP dominant page type: {serp_pt}.")
        our_pos = serp.get("our_position")
        if our_pos is not None:
            intent_parts.append(f"Current position: {our_pos}.")
        ai_present = (serp.get("ai_overview_detail") or {}).get("present") or serp.get("ai_overview")
        if ai_present:
            intent_parts.append("AI Overview is present for this query.")

        questions = serp.get("related_questions") or []
        above_fold_faqs = [str(q) for q in questions[:3] if q]

        gaps = serp.get("content_gaps") or []
        if gaps:
            open_questions.append(
                f"[non-blocking] {len(gaps)} content gap(s) identified in SERP analysis — address in H2 structure."
            )
        open_questions.append("[non-blocking] Keyword bundle volumes not yet available.")
    else:
        open_questions.append("[non-blocking] Keyword bundle and SERP intelligence not yet available.")

    if page_map is None:
        open_questions.insert(
            0,
            "[BLOCKS HANDOFF] Page Map validation and canonical URL confirmation required.",
        )
        existing_content_check = "Not yet performed. Required before full plan generation."
        canonical_url = None
        page_map_status = None
    else:
        existing_content_check = page_map.existing_content_check
        canonical_url = page_map.canonical_url
        page_map_status = page_map.status
        if page_map.status in ("review_required", "cannibalization_risk"):
            open_questions.insert(
                0,
                f"[BLOCKS HANDOFF] Page Map review required: {page_map.existing_content_check}",
            )
        elif page_map.status == "new_page":
            intent_parts.append(
                f"Net-new page; proposed canonical URL {page_map.canonical_url}."
            )
            if not page_map.canonical_url_valid:
                open_questions.insert(
                    0,
                    "[BLOCKS HANDOFF] Proposed canonical URL is invalid: "
                    + "; ".join(page_map.canonical_url_issues),
                )
        else:
            intent_parts.append(
                f"Existing page matched at {page_map.canonical_url}; refresh instead of duplicating."
            )

    if not above_fold_faqs:
        above_fold_faqs = ["What is the current status of this page plan?"]

    open_questions.append(
        "[non-blocking] Human approval of skeleton direction required before full plan generation."
    )

    key_takeaways = [
        "This execution plan requires human review before proceeding.",
        (
            f"Page Map: {page_map.existing_content_check}"
            if page_map is not None
            else "Evidence and Page Map validation are not yet complete."
        ),
        "The strategic direction must be confirmed before structure is finalized.",
        "No production content should be created from this skeleton.",
    ]

    return {
        "intent_verdict": " ".join(intent_parts),
        "page_type": page_type,
        "page_subtype": subtype_map.get(page_type, "mechanism"),
        "archetype_primary": "explainer",
        "archetype_secondary": None,
        "h1": f"{directive.keyword.title()}: What You Need to Know",
        "meta_title": f"{directive.keyword.title()} Guide"[:60],
        "win_vector": "Win vector pending human review and evidence validation.",
        "content_angle": directive.content_angle if hasattr(directive, "content_angle") else "Pending strategic direction.",
        "key_takeaways": key_takeaways,
        "above_fold_faqs": above_fold_faqs,
        "h2_sections": [
            {
                "h2": "Overview",
                "h3_subsections": [],
                "narrative_role": "hook",
                "keyword_target": directive.keyword,
                "strategic_why": "Placeholder pending human review and full plan generation.",
            }
        ],
        "primary_keyword": directive.keyword,
        "secondary_keywords": [],
        "existing_content_check": existing_content_check,
        "canonical_url": canonical_url,
        "page_map_status": page_map_status,
        "page_map_match": page_map.model_dump(mode="json") if page_map else None,
        "open_questions": open_questions,
    }


def _fallback(
    directive: Any,
    serp: dict[str, Any] | None = None,
    page_map: PageMapMatch | None = None,
    brand: str | None = None,
) -> dict[str, Any]:
    """Produce a constrained execution plan, enriched with SERP/Page Map data."""
    review = directive.requires_human_review or directive.handoff_agent == "human-review"
    page_type = directive.recommended_asset if directive.recommended_asset in ("pillar", "cluster", "local") else "cluster"
    resolved_brand = brand or "assigned-brand-review"
    single_brand = resolved_brand not in ("generic", "assigned-brand-review")
    rejection_reasons = [
        "Deterministic fallback: LLM unavailable or output invalid.",
        "Full plan generation requires human approval of skeleton first.",
    ] if not review else [
        "Deterministic fallback: directive requires human review.",
        "Page Map and evidence validation must complete before plan generation.",
    ]
    if page_map is not None and page_map.status in ("review_required", "cannibalization_risk"):
        rejection_reasons.append(f"Page Map: {page_map.existing_content_check}")
    return {
        "strategic_directive_id": str(directive.id),
        "execution_plan_id": f"ep-{str(directive.id)[:12]}",
        "keyword": directive.keyword,
        "plan_status": "skeleton",
        "page_type": page_type,
        "page_subtype": {"pillar": "guide_pillar", "cluster": "mechanism", "local": "local_geographic"}.get(page_type, "mechanism"),
        "brand": resolved_brand,
        "brand_deployment_mode": "single-brand" if single_brand else "multi-brand",
        "skeleton": _fallback_skeleton(directive, serp=serp, page_map=page_map),
        "full_plan_payload": None,
        "canonical_url": page_map.canonical_url if page_map else None,
        "page_map_status": page_map.status if page_map else None,
        "page_map_match": page_map.model_dump(mode="json") if page_map else None,
        "requires_human_review": True,
        "human_approval_status": "pending",
        "confidence": min(float(directive.confidence), 0.25),
        "rejection_reasons": rejection_reasons,
    }


def _prompt(
    doctrine: str,
    directives: list[Any],
    serp_data: dict[str, dict[str, Any]],
    page_map_data: dict[str, PageMapMatch],
    brands: dict[str, str] | None = None,
) -> str:
    brands = brands or {}
    payload = []
    for d in directives:
        entry: dict[str, Any] = {
            "strategic_directive_id": str(d.id),
            "keyword": d.keyword,
            "brand": brands.get(str(d.id)) or "",
            "directive_type": d.directive_type,
            "priority": d.priority,
            "business_objective": d.business_objective,
            "content_angle": d.content_angle,
            "target_audience": d.target_audience,
            "recommended_asset": d.recommended_asset,
            "evidence_requirements": d.evidence_requirements,
            "prohibited_claims": d.prohibited_claims,
            "handoff_agent": d.handoff_agent,
            "confidence": d.confidence,
            "requires_human_review": d.requires_human_review,
        }
        kw_serp = serp_data.get(d.keyword.strip().lower())
        if kw_serp:
            entry["serp_intelligence"] = kw_serp
        kw_page_map = page_map_data.get(normalise_page_map_keyword(d.keyword))
        if kw_page_map:
            entry["page_map_match"] = kw_page_map.model_dump(mode="json")
        payload.append(entry)

    has_serp = any("serp_intelligence" in p for p in payload)
    has_page_map = any("page_map_match" in p for p in payload)
    serp_instructions = ""
    if has_serp:
        serp_instructions = """
SERP Intelligence is attached per directive where available. Use it for:
- Step 0A (Intent Gate): page_type, our_position, and AI overview status inform ranking status.
- Step 0D (Competitor Coverage Map): content_gaps and competitor_coverage show what the
  ranking field covers. Address high-frequency competitor points in the H2 structure.
- Step 1 (Structure Generation): dominant_formats and related_questions inform H2/H3
  choices. Use above_fold_faqs from related_questions where PAA data exists.
- Do NOT copy SERP data verbatim into the plan. Use it to inform structure decisions.
- Do NOT invent SERP data for keywords that have no serp_intelligence attached.
"""

    page_map_instructions = ""
    if has_page_map:
        page_map_instructions = """
Page Map resolution is attached per directive where available (Doc 153 Step 0 / Step 0B):
- Use page_map_match.canonical_url as the plan's canonical_url. Do not invent a different URL.
- When page_map_match.status = "matched": this is a REFRESH of an existing page. Keep the
  existing URL, state the existing-content finding in existing_content_check, and do not
  plan a duplicate page.
- When page_map_match.status = "new_page": state in existing_content_check that no existing
  page was found (this is a valid stated result). Treat the canonical_url as a proposal that
  requires human approval.
- When page_map_match.status = "cannibalization_risk" or "review_required": keep the Page
  Map issue in open_questions with a [BLOCKS HANDOFF] tag. Do not invent a match.
- Fill existing_content_check from page_map_match.existing_content_check. Do not claim
  already_owned/must_not_contradict findings that the Page Map evidence does not support.
"""

    return f"""Apply Doc 153 Execution Plan Generator to these validated Doc 304 Strategic Directives.

Return JSON only, using exactly this wrapper and field shape:
{{"execution_plan_schema_version":"1.0","plans":[
  {{
    "strategic_directive_id":"<id copied from the directive>",
    "execution_plan_id":"ep-<first 12 characters of that id>",
    "keyword":"<the directive keyword, lowercased>",
    "plan_status":"skeleton",
    "page_type":"pillar|cluster|local",
    "page_subtype":"guide_pillar|technology_architecture_pillar|early_resolution_pillar|local_geographic|mechanism|comparison|pricing|symptom|installation|faq|b2b|unresolved",
    "brand":"<copy the directive's brand field verbatim; never invent a domain>",
    "brand_deployment_mode":"multi-brand|single-brand",
    "skeleton":{{
      "intent_verdict":"...",
      "page_type":"pillar|cluster|local",
      "page_subtype":"<same as above>",
      "archetype_primary":"<one Doc 153 archetype, e.g. explainer, buyer_guide, mechanism_deep_dive>",
      "archetype_secondary":null,
      "h1":"...",
      "meta_title":"<=60 chars",
      "win_vector":"...",
      "content_angle":"...",
      "key_takeaways":["...","...","...","..."],
      "above_fold_faqs":["..."],
      "h2_sections":[{{"h2":"...","h3_subsections":["..."],"narrative_role":"...","keyword_target":"...","strategic_why":"..."}}],
      "primary_keyword":"<the directive keyword, lowercased>",
      "secondary_keywords":["..."],
      "existing_content_check":"...",
      "open_questions":["[BLOCKS HANDOFF] ... or [non-blocking] ..."]
    }},
    "requires_human_review":true,
    "confidence":0.0
  }}
]}}

The skeleton fields belong inside "skeleton", not at the top level of the plan.
Do not add canonical_url, page_map_status, page_map_match, human_approval_status,
rejection_reasons, or full_plan_payload: the server fills those from Page Map evidence.
key_takeaways must contain exactly 4 items. meta_title must be <=60 characters.

Generate Phase 1 skeleton plans (direction checkpoint) only.
Do NOT generate full plan content. This is the skeleton checkpoint (Doc 153 Step 0C).
Do NOT invent Page Map matches or keyword volumes not present in the evidence.
Route unresolved items to open_questions with [BLOCKS HANDOFF] or [non-blocking] tags.
Every strategic_directive_id must match one supplied directive.
{page_map_instructions}
{serp_instructions}
Governing doctrine:
{doctrine}

Strategic Directives:
{json.dumps(payload, indent=2)}
"""


def is_fallback_skeleton(skeleton: dict[str, Any] | None) -> bool:
    """True only if ``skeleton`` matches the known deterministic-fallback fingerprint
    produced by :func:`_fallback_skeleton` (single "Overview" section, the fixed
    "pending human review" win vector).

    Used to stop a placeholder skeleton (produced when the LLM was unavailable
    or its output was invalid) from being approved or sent into Doc 153 Phase 2
    full-plan generation as if it were a real direction checkpoint. A missing
    skeleton (``None``) is a *different* condition — callers that care about
    that check it themselves; this helper only matches the specific fingerprint.
    """
    if not skeleton:
        return False
    h2_sections = skeleton.get("h2_sections") or []
    return (
        len(h2_sections) == 1
        and h2_sections[0].get("h2") == "Overview"
        and skeleton.get("win_vector") == "Win vector pending human review and evidence validation."
    )


def _brands_for_directives(db: DBSession, directives: list[Any]) -> dict[str, str]:
    """Resolve each directive's brand from its Router Decision.

    Doc 304 directives carry no brand, and the planner's own prompt used to ask
    the model to infer one from the keyword — it returned a domain
    (``micromeshgutterguards.com``) instead of a brand key. The Router Decision
    already resolved the brand from the Intel Pack evidence, so reuse that
    deterministically and keep the LLM from guessing.
    """
    decision_ids = {str(d.router_decision_id) for d in directives}
    if not decision_ids:
        return {}
    rows = db.query(RouterDecision).filter(RouterDecision.id.in_(decision_ids)).all()
    by_decision = {str(row.id): row.brand for row in rows}
    return {str(d.id): by_decision.get(str(d.router_decision_id), "") for d in directives}


def generate_execution_plans(db: DBSession, run_id: str) -> ExecutionPlanBatch | None:
    directive_batch = (
        db.query(StrategicDirectiveBatch)
        .filter_by(run_id=run_id)
        .order_by(StrategicDirectiveBatch.created_at.desc())
        .first()
    )
    if not directive_batch or not directive_batch.directives:
        return None

    doctrine, provenance = load_governing_docs(db, ["153", "193", "304", "155"], max_chars_each=get_settings().agent_doc_max_chars)
    directives = list(directive_batch.directives)
    expected_ids = {str(d.id) for d in directives}

    keywords = [d.keyword for d in directives]
    brands = _brands_for_directives(db, directives)
    serp_data = _collect_serp_intelligence(db, run_id, keywords)
    serp_keywords_with_data = list(serp_data.keys())
    page_map_data = _collect_page_map_matches(db, run_id, directives)
    page_map_status_counts: dict[str, int] = {}
    for match in page_map_data.values():
        page_map_status_counts[match.status] = page_map_status_counts.get(match.status, 0) + 1

    fallback = False
    errors: list[dict] = []
    validated: ExecutionPlanBatchSchema | None = None

    try:
        settings = get_settings()
        if not settings.anthropic_api_key:
            raise RuntimeError("Execution Planner unavailable")

        def _validate(response: str) -> ExecutionPlanBatchSchema:
            result = ExecutionPlanBatchSchema.model_validate(extract_json(response) or {})
            actual_ids = {p.strategic_directive_id for p in result.plans}
            if actual_ids != expected_ids or len(result.plans) != len(directives):
                raise ValueError(
                    "Execution Plan output must contain exactly one plan per Strategic Directive "
                    f"(expected ids: {sorted(expected_ids)})"
                )
            return result

        validated = generate_validated(
            call_llm,
            system_prompt="You are Doc 153 Execution Plan Generator. Return only valid JSON.",
            user_message=_prompt(doctrine, directives, serp_data, page_map_data, brands),
            validate=_validate,
            model=settings.llm_model,
            max_tokens=settings.llm_plan_max_tokens,
        )
    except Exception as exc:
        fallback = True
        errors = [{"message": str(exc)}] if not isinstance(exc, ValidationError) else _errors(exc)
        payload = {
            "execution_plan_schema_version": "1.0",
            "plans": [
                _fallback(
                    d,
                    serp=serp_data.get(d.keyword.strip().lower()),
                    page_map=page_map_data.get(normalise_page_map_keyword(d.keyword)),
                    brand=brands.get(str(d.id)) or None,
                )
                for d in directives
            ],
        }
        try:
            validated = ExecutionPlanBatchSchema.model_validate(payload)
        except ValidationError as fallback_exc:
            errors.extend(_errors(fallback_exc))
            validated = None

    # Page Map and brand are deterministic evidence. The router already
    # resolved the brand; never let the planner replace it with a guess (the
    # model previously returned a domain string, which degraded the writer to
    # generic doctrine).
    if validated is not None:
        for plan in validated.plans:
            resolved_brand = brands.get(plan.strategic_directive_id)
            if resolved_brand:
                plan.brand = resolved_brand
                plan.brand_deployment_mode = (
                    "multi-brand" if resolved_brand == "generic" else "single-brand"
                )

    # The Page Map match is deterministic evidence, so it always overrides any
    # match the LLM may have paraphrased. This keeps canonical URLs and the
    # existing-content finding grounded in the real Page Map.
    if validated is not None:
        for plan in validated.plans:
            match = page_map_data.get(normalise_page_map_keyword(plan.keyword))
            if match is None:
                continue
            plan.canonical_url = match.canonical_url
            plan.page_map_status = match.status
            plan.page_map_match = match.model_dump(mode="json")
            plan.requires_human_review = plan.requires_human_review or match.requires_human_review
            if plan.skeleton is not None:
                plan.skeleton.canonical_url = match.canonical_url
                plan.skeleton.page_map_status = match.status
                plan.skeleton.page_map_match = match.model_dump(mode="json")
                plan.skeleton.existing_content_check = match.existing_content_check
                plan.skeleton.open_questions = _sync_page_map_open_questions(
                    list(plan.skeleton.open_questions), match
                )

    status = "partial" if fallback else "generated"
    if validated is None:
        status = "rejected"
    source_snapshot = {
        "run_id": str(run_id),
        "strategic_directive_batch_id": str(directive_batch.id),
        "directive_count": len(directives),
        "phase": "skeleton",
        "serp_keywords_available": serp_keywords_with_data,
        "serp_coverage": f"{len(serp_keywords_with_data)} of {len(directives)} keywords have SERP intelligence.",
        "page_map_status_counts": page_map_status_counts,
        "page_map_domains": sorted({m.domain for m in page_map_data.values() if m.domain}),
        "page_map_coverage": (
            f"{sum(1 for m in page_map_data.values() if m.status in ('matched', 'new_page'))} "
            f"of {len(directives)} keywords resolved against the Page Map."
        ),
        "evidence_boundary": (
            "SERP intelligence and Page Map matching were injected for keywords with "
            "available evidence. Page Map status is deterministic; canonical URLs are "
            "not inferred when evidence is missing. No keyword volume data added."
            if serp_keywords_with_data or page_map_status_counts
            else "No SERP, Page Map, PAA, or keyword volume data available for the Execution Planner."
        ),
    }
    batch = ExecutionPlanBatch(
        id=uuid4(),
        run_id=run_id,
        strategic_directive_batch_id=directive_batch.id,
        status=status,
        validation_errors=errors or None,
        doctrine_provenance=provenance,
        source_snapshot=source_snapshot,
        payload=validated.model_dump(mode="json") if validated else None,
    )
    db.add(batch)
    db.flush()

    if validated:
        directives_by_id = {str(d.id): d for d in directives}
        for plan in validated.plans:
            directive = directives_by_id.get(plan.strategic_directive_id)
            if directive is None:
                continue
            db.add(
                ExecutionPlanItem(
                    id=uuid4(),
                    batch_id=batch.id,
                    strategic_directive_id=directive.id,
                    execution_plan_id=plan.execution_plan_id,
                    keyword=plan.keyword,
                    plan_status=plan.plan_status,
                    page_type=plan.page_type,
                    page_subtype=plan.page_subtype,
                    brand=plan.brand,
                    brand_deployment_mode=plan.brand_deployment_mode,
                    skeleton=plan.skeleton.model_dump(mode="json") if plan.skeleton else None,
                    full_plan_payload=plan.full_plan_payload,
                    canonical_url=plan.canonical_url,
                    page_map_status=plan.page_map_status,
                    page_map_match=plan.page_map_match,
                    page_map_confirmed=False,
                    requires_human_review=plan.requires_human_review,
                    human_approval_status=plan.human_approval_status,
                    confidence=plan.confidence,
                    priority=directive.priority,
                    rejection_reasons=plan.rejection_reasons,
                )
            )
    return batch
