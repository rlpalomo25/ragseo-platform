"""Doc 300 Intel Pack generation, validation, and persistence."""

import json
import logging
import re
from datetime import date
from typing import Any
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models import AnalysisKeywordSignal, AnalysisRun, IntelPack, IntelPackBatch
from app.schemas.intel_pack import IntelPackBatch as IntelPackBatchSchema
from app.services.agents.llm_output import extract_json
from app.services.doctrine import load_governing_docs
from app.services.llm_client import call_llm

INTEL_DOCS = ["300", "111", "210", "150", "306"]  # Doc 210 restored from Drive (Dec 9, 2026)


logger = logging.getLogger(__name__)


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:48] or "keyword"


def _evidence(signal: AnalysisKeywordSignal) -> dict[str, Any]:
    """Return only measured keyword evidence; domain-level GA4 is excluded."""
    return {
        "keyword": signal.keyword,
        "domain": signal.domain,
        "brand": signal.brand,
        "revenue_signal": signal.revenue_signal,
        "revenue_signal_reason": signal.revenue_signal_reason,
        "data_confidence": signal.data_confidence,
        "rank_score": signal.rank_score,
        "gsc": {
            "clicks": signal.gsc_clicks,
            "impressions": signal.gsc_impressions,
            "position": signal.gsc_position,
        },
        "serp": {
            "our_position": signal.serp_our_position,
            "top_competitor": signal.serp_top_competitor,
            "content_gaps": signal.serp_content_gaps,
            "question_count": signal.serp_question_count,
        },
        "volume": signal.dataforseo_volume or signal.ubersuggest_volume or signal.ahrefs_volume,
        "volume_trend": signal.dataforseo_trend or signal.ubersuggest_trend or signal.ahrefs_trend,
        "analyst_insight": signal.analyst_insight,
        "analyst_recommendation": signal.analyst_recommendation,
    }


def _candidates(db: DBSession, run_id: str) -> list[AnalysisKeywordSignal]:
    return (
        db.query(AnalysisKeywordSignal)
        .filter(AnalysisKeywordSignal.run_id == run_id)
        .order_by(AnalysisKeywordSignal.rank_score.desc(), AnalysisKeywordSignal.keyword)
        .limit(2)
        .all()
    )


def _next_batch_number(db: DBSession, today: str) -> int:
    """Return a batch number that is unused even when earlier batches were deleted."""
    number = db.query(IntelPackBatch).filter(IntelPackBatch.created_date == today).count() + 1
    while (
        db.query(IntelPackBatch)
        .filter(IntelPackBatch.batch_id == f"BATCH-{today.replace('-', '')}-{number:02d}")
        .first()
    ):
        number += 1
    return number


def _make_pack_ids_unique(
    db: DBSession, validated: IntelPackBatchSchema, today: str
) -> None:
    """Preserve valid LLM IDs unless they collide with an earlier run."""
    used: set[str] = set()
    date_token = today.replace("-", "")
    for position, pack in enumerate(validated.intel_packs, 1):
        candidate = pack.intel_pack_id
        exists = (
            db.query(IntelPack)
            .filter(IntelPack.intel_pack_id == candidate)
            .first()
            is not None
        )
        if candidate in used or exists:
            suffix = position
            while True:
                candidate = f"INT-{_slug(pack.keyword)}-{date_token}-{suffix:02d}"
                if candidate not in used and not (
                    db.query(IntelPack)
                    .filter(IntelPack.intel_pack_id == candidate)
                    .first()
                ):
                    break
                suffix += 1
            pack.intel_pack_id = candidate
        used.add(candidate)


def _fallback_pack(
    signal: AnalysisKeywordSignal, position: int, today: str, batch_number: int = 1
) -> dict:
    volume = signal.dataforseo_volume or signal.ubersuggest_volume or signal.ahrefs_volume
    volume_text = (
        f"{int(volume):,} searches/month"
        if isinstance(volume, (int, float)) and volume >= 0
        else "N/A searches/month"
    )
    competitor = signal.serp_top_competitor or "Not available"
    return {
        "intel_pack_id": (
            f"INT-{_slug(signal.keyword)}-{today.replace('-', '')}-"
            f"{((batch_number - 1) * 2) + position:02d}"
        ),
        "keyword": signal.keyword,
        "keyword_type": "brand" if signal.brand in signal.keyword else "category",
        "opportunity_type": "cluster_expansion",
        "seasonality": "evergreen",
        "recommended_action": "defer_monitor",
        "priority_rank": position,
        "win_vector": "Competitor and mechanism evidence is incomplete. Human review is required before routing.",
        "pillar_alignment": "Unassigned — determine the pillar after governance and routing review.",
        "cluster_role": "core",
        "revenue_signal": signal.revenue_signal if signal.revenue_signal in {"high", "medium", "low"} else "low",
        "revenue_justification": "No keyword-level conversion evidence is available",
        "search_volume": volume_text,
        "volume_trend": signal.dataforseo_trend or signal.ubersuggest_trend or signal.ahrefs_trend or "stable",
        "competitive_gap": "Competitive gap is not established by the available evidence.",
        "top_competitor": competitor,
        "data_confidence": signal.data_confidence if signal.data_confidence in {"high", "medium", "low"} else "low",
        "brand_deployment_recommendation": {
            "mode": "single-brand",
            "reason": "Brand deployment requires Router review because the fallback lacks complete doctrine-grounded competitive evidence.",
        },
        "requires_human_review": True,
        "human_review_reason": "Fallback pack: keyword-level evidence is incomplete.",
        "created_date": today,
    }


def _serializable_errors(exc: ValidationError | None) -> list[dict]:
    if exc is None:
        return []
    return [
        {
            "type": error.get("type"),
            "loc": list(error.get("loc", [])),
            "msg": error.get("msg", "Validation failed"),
            "input": str(error.get("input"))[:300],
        }
        for error in exc.errors()
    ]


def _prompt(
    doctrine: str,
    evidence: list[dict[str, Any]],
    today: str,
    batch_number: int,
    validation_feedback: str | None = None,
) -> str:
    return f"""Produce the Doc 300 Phase 4 output from the evidence below.

Return JSON only, using this exact wrapper and field shape:
{{
  "batch_id": "BATCH-{today.replace('-', '')}-{batch_number:02d}",
  "batch_priority": "revenue|strategic|growth",
  "schema_version": "1.0",
  "created_date": "{today}",
  "intel_packs": [
    {{
      "intel_pack_id": "INT-<keyword-slug>-{today.replace('-', '')}-01",
      "keyword": "<lowercase keyword from the evidence>",
      "keyword_type": "brand|category|feature|cost|mechanism",
      "opportunity_type": "pillar_improvement|cluster_expansion",
      "seasonality": "evergreen|seasonal",
      "recommended_action": "new_cluster_article|targeted_improvement|substantial_refresh|justified_supporting_article|defer_monitor",
      "priority_rank": 1,
      "win_vector": "<at most TWO sentences>",
      "pillar_alignment": "...",
      "cluster_role": "pillar_support|comparison|core|problem",
      "revenue_signal": "high|medium|low",
      "revenue_justification": "<exactly ONE sentence>",
      "search_volume": "<digits with commas> searches/month OR N/A searches/month",
      "volume_trend": "up|down|stable",
      "competitive_gap": "<exactly ONE sentence>",
      "top_competitor": "... or Not available",
      "data_confidence": "high|medium|low",
      "brand_deployment_recommendation": {{"mode": "multi-brand|single-brand", "reason": "..."}},
      "requires_human_review": true,
      "human_review_reason": "<one line; required when requires_human_review is true>",
      "created_date": "{today}"
    }}
  ]
}}

Rules:
- Return exactly two Intel Pack objects ordered by priority.
- priority_rank MUST be 1 for the first object and 2 for the second object.
- intel_pack_id must match INT-[keyword-slug]-[YYYYMMDD]-NN (slug: lowercase a-z, 0-9, hyphens).
- opportunity_type: use cluster_expansion unless an existing Doc 210/201 finding justifies pillar_improvement.
- seasonality is independent of opportunity_type: evergreen|seasonal.
- recommended_action: pick one of the five enum values; this system does not route on it.
- win_vector: at most TWO sentences. revenue_justification and competitive_gap: exactly ONE sentence each.
  One sentence means one terminal period — never chain clauses with a second period.
- search_volume must be literally "1,316 searches/month" format or "N/A searches/month" — no other wording.
- human_review_reason is REQUIRED whenever requires_human_review is true (one line).
- Use only supplied evidence and the governing doctrine.
- Never invent search volume, competitors, leads, calls, or conversion data.
- If evidence is missing, use "N/A searches/month", state the gap explicitly, and set requires_human_review to true.
- Do not add fields that are not in the shape above.

Governing doctrine:
{doctrine}

Keyword evidence:
{json.dumps(evidence, indent=2)}
{f"Previous validation errors to correct:\\n{validation_feedback}" if validation_feedback else ""}
"""


def _generate_payload(
    db: DBSession,
    signals: list[AnalysisKeywordSignal],
    today: str,
    batch_number: int,
    validation_feedback: str | None = None,
) -> tuple[dict, list[dict], bool]:
    doctrine, provenance = load_governing_docs(
        db, INTEL_DOCS, max_chars_each=get_settings().agent_doc_max_chars
    )
    settings = get_settings()
    if not settings.anthropic_api_key:
        return {
            "batch_id": f"BATCH-{today.replace('-', '')}-{batch_number:02d}",
            "batch_priority": "revenue",
            "schema_version": "1.0",
            "created_date": today,
            "intel_packs": [
                _fallback_pack(signal, i + 1, today, batch_number)
                for i, signal in enumerate(signals)
            ],
        }, provenance, True

    response = call_llm(
        system_prompt="You are Doc 300. Return only a valid JSON object. Do not write a narrative.",
        user_message=_prompt(
            doctrine,
            [_evidence(signal) for signal in signals],
            today,
            batch_number,
            validation_feedback,
        ),
        model=settings.llm_model,
        max_tokens=settings.llm_plan_max_tokens,
    )
    payload = extract_json(response)
    if not payload:
        raise ValueError("Intel Pack Analyst returned no JSON object")
    return payload, provenance, False


def generate_intel_pack(db: DBSession, run: AnalysisRun) -> IntelPackBatch | None:
    """Generate and persist exactly two validated packs for a completed run."""
    # Intel Pack IDs are globally unique, while analysis runs can finish in
    # parallel. Hold a transaction-scoped advisory lock across allocation and
    # insert so two workers cannot both select the same free suffix.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('ragseo:intel_pack_generation'))"))
    signals = _candidates(db, run.id)
    today = date.today().isoformat()
    batch_number = _next_batch_number(db, today)
    provenance: list[dict] = []
    fallback = False
    validation_errors: list[dict] = []

    if len(signals) < 2:
        _, provenance = load_governing_docs(
            db, INTEL_DOCS, max_chars_each=get_settings().agent_doc_max_chars
        )
        batch = IntelPackBatch(
            id=uuid4(),
            run_id=run.id,
            batch_id=f"BATCH-{today.replace('-', '')}-{batch_number:02d}",
            batch_priority="revenue",
            schema_version="1.0",
            created_date=today,
            status="rejected",
            validation_errors=[{"message": "At least two eligible keyword signals are required."}],
            source_snapshot={"signals": [_evidence(signal) for signal in signals]},
            doctrine_provenance=provenance,
            payload=None,
        )
        db.add(batch)
        db.flush()
        return batch

    try:
        payload, provenance, fallback = _generate_payload(db, signals, today, batch_number)
        validated = IntelPackBatchSchema.model_validate(payload)
    except Exception as exc:
        if isinstance(exc, ValidationError):
            validation_errors = _serializable_errors(exc)
            if get_settings().anthropic_api_key:
                try:
                    payload, provenance, fallback = _generate_payload(
                        db,
                        signals,
                        today,
                        batch_number,
                        validation_feedback=json.dumps(validation_errors),
                    )
                    validated = IntelPackBatchSchema.model_validate(payload)
                except Exception as retry_exc:
                    validation_errors.extend(
                        [{"message": f"Validation retry failed: {retry_exc}"}]
                    )
                    validated = None
                else:
                    validation_errors = []
                    fallback = False
                    payload = validated.model_dump(mode="json")
            else:
                validated = None
        else:
            validation_errors = [{"message": str(exc)}]
            validated = None
        if not provenance:
            _, provenance = load_governing_docs(
                db, INTEL_DOCS, max_chars_each=get_settings().agent_doc_max_chars
            )
        if validated is None:
            try:
                payload = {
                    "batch_id": f"BATCH-{today.replace('-', '')}-{batch_number:02d}",
                    "batch_priority": "revenue",
                    "schema_version": "1.0",
                    "created_date": today,
                    "intel_packs": [
                        _fallback_pack(signal, i + 1, today, batch_number)
                        for i, signal in enumerate(signals)
                    ],
                }
                validated = IntelPackBatchSchema.model_validate(payload)
                fallback = True
            except ValidationError as fallback_exc:
                validation_errors.extend(_serializable_errors(fallback_exc))
                validated = None

    status = "partial" if fallback else "generated"
    if validated is None:
        status = "rejected"

    if validated:
        _make_pack_ids_unique(db, validated, today)

    batch = IntelPackBatch(
        id=uuid4(),
        run_id=run.id,
        batch_id=(
            validated.batch_id
            if validated
            else f"BATCH-{today.replace('-', '')}-{batch_number:02d}"
        ),
        batch_priority=(validated.batch_priority if validated else "revenue"),
        schema_version="1.0",
        created_date=today,
        status=status,
        validation_errors=validation_errors or None,
        source_snapshot={"signals": [_evidence(signal) for signal in signals]},
        doctrine_provenance=provenance,
        payload=validated.model_dump(mode="json") if validated else None,
    )
    db.add(batch)
    db.flush()

    if validated:
        for position, pack in enumerate(validated.intel_packs, 1):
            db.add(
                IntelPack(
                    id=uuid4(),
                    batch_id=batch.id,
                    priority_position=position,
                    intel_pack_id=pack.intel_pack_id,
                    keyword=pack.keyword,
                    keyword_type=pack.keyword_type,
                    win_vector=pack.win_vector,
                    pillar_alignment=pack.pillar_alignment,
                    cluster_role=pack.cluster_role,
                    revenue_signal=pack.revenue_signal,
                    revenue_justification=pack.revenue_justification,
                    search_volume=pack.search_volume,
                    volume_trend=pack.volume_trend,
                    competitive_gap=pack.competitive_gap,
                    top_competitor=pack.top_competitor,
                    data_confidence=pack.data_confidence,
                    brand_deployment_recommendation=pack.brand_deployment_recommendation.model_dump(),
                    requires_human_review=pack.requires_human_review,
                    evidence_snapshot=next(
                        (_evidence(signal) for signal in signals if signal.keyword == pack.keyword), {}
                    ),
                    doctrine_provenance=provenance,
                    created_date=pack.created_date,
                )
            )
    return batch
