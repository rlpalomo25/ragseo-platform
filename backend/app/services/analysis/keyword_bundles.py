"""LLM-assisted keyword bundling with deterministic safety rails."""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import AnalysisKeywordSignal, AnalysisRun, KeywordBundle, KeywordBundleMember
from app.services.agents.llm_output import extract_json
from app.services.llm_client import call_llm

logger = logging.getLogger(__name__)

INTENT_RULES = {
    "pricing": {"cost", "price", "pricing", "expensive", "fee", "quote"},
    "installation": {"install", "installation", "installer", "installers", "fit"},
    "comparison": {"best", "vs", "versus", "compare", "difference", "alternative"},
    "local": {"near", "local", "city", "service", "company"},
    "faq": {"how", "what", "why", "when", "can", "do", "does", "should"},
    "problem": {"clog", "clogged", "leak", "overflow", "fail", "failure", "damage", "moss"},
}


def _tokens(keyword: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", keyword.lower()) if len(token) > 2}


def intent_family(keyword: str) -> str:
    words = _tokens(keyword)
    for family, markers in INTENT_RULES.items():
        if words & markers:
            return family
    return "mechanism"


def _page_subtype(family: str) -> str:
    return {"problem": "symptom", "faq": "faq", "comparison": "comparison", "pricing": "pricing",
            "installation": "installation"}.get(family, "mechanism")


def _similarity(left: str, right: str) -> float:
    a, b = _tokens(left), _tokens(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _signal_payload(signal: AnalysisKeywordSignal) -> dict[str, Any]:
    return {
        "keyword": signal.keyword,
        "domain": signal.domain,
        "brand": signal.brand,
        "rank_score": signal.rank_score,
        "revenue_signal": signal.revenue_signal,
        "gsc_impressions": signal.gsc_impressions,
        "gsc_clicks": signal.gsc_clicks,
        "dataforseo_volume": signal.dataforseo_volume,
        "dataforseo_difficulty": signal.dataforseo_difficulty,
        "serp_question_count": signal.serp_question_count,
        "flags": signal.flags,
    }


def _fallback_groups(signals: list[AnalysisKeywordSignal]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str], list[AnalysisKeywordSignal]] = defaultdict(list)
    for signal in signals:
        groups[(signal.domain, signal.brand, intent_family(signal.keyword))].append(signal)
    bundles: list[dict[str, Any]] = []
    for (domain, brand, family), candidates in groups.items():
        candidates.sort(key=lambda item: item.rank_score or 0, reverse=True)
        while candidates:
            main = candidates.pop(0)
            members = [main]
            attached: list[AnalysisKeywordSignal] = []
            for candidate in candidates:
                if _similarity(main.keyword, candidate.keyword) >= 0.28:
                    attached.append(candidate)
            for candidate in attached:
                candidates.remove(candidate)
                members.append(candidate)
            bundles.append({
                "domain": domain,
                "brand": brand,
                "intent_family": family,
                "main_keyword": main.keyword,
                "members": [
                    {"keyword": item.keyword, "role": "main" if item is main else "cluster",
                     "evidence_score": 1.0 if item is main else _similarity(main.keyword, item.keyword),
                     "evidence": ["rank_score"] if item is main else ["same_intent", "lexical_similarity"]}
                    for item in members
                ],
            })
    return bundles


def _llm_groups(signals: list[AnalysisKeywordSignal]) -> list[dict[str, Any]]:
    payload = [_signal_payload(signal) for signal in signals]
    prompt = """Group these already-collected SEO keyword signals into page-intent bundles.
Return JSON only: {"bundles":[{"main_keyword":"exact input keyword","cluster_keywords":["exact input keywords"],"intent_family":"pricing|installation|comparison|local|faq|problem|mechanism","reason":"brief"}]}.
Rules: use only exact input keywords; one main keyword per bundle; do not merge different intents;
do not invent volume or SERP evidence; keep uncertain keywords out of a bundle."""
    response = call_llm(
        system_prompt="You are a strict SEO keyword clustering analyst. Output valid JSON only.",
        user_message=prompt + "\n\nSignals:\n" + str(payload),
        max_tokens=5000,
    )
    parsed = extract_json(response)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("bundles"), list):
        raise ValueError("Keyword bundler returned no valid bundles array")
    known = {signal.keyword: signal for signal in signals}
    result: list[dict[str, Any]] = []
    used: set[str] = set()
    for raw in parsed["bundles"]:
        if not isinstance(raw, dict):
            continue
        main = str(raw.get("main_keyword", "")).strip().lower()
        members = [str(value).strip().lower() for value in raw.get("cluster_keywords", [])]
        if main not in known or main in used:
            continue
        family = str(raw.get("intent_family") or intent_family(main))
        valid = [main]
        for keyword in members:
            if keyword in known and keyword not in used and intent_family(keyword) == family:
                valid.append(keyword)
        selected_main = max(valid, key=lambda keyword: known[keyword].rank_score or 0)
        used.update(valid)
        result.append({
            "domain": known[main].domain,
            "brand": known[main].brand,
            "intent_family": family,
            "main_keyword": selected_main,
            "reason": str(raw.get("reason", ""))[:500],
            "members": [
                {"keyword": keyword, "role": "main" if keyword == selected_main else "cluster",
                 "evidence_score": 1.0 if keyword == selected_main else _similarity(selected_main, keyword),
                 "evidence": ["rank_score"] if keyword == selected_main else ["llm_intent_match"]}
                for keyword in valid
            ],
        })
    return result


def build_keyword_bundles(db: Session, run: AnalysisRun) -> list[KeywordBundle]:
    signals = (
        db.query(AnalysisKeywordSignal)
        .filter(AnalysisKeywordSignal.run_id == run.id)
        .order_by(AnalysisKeywordSignal.rank_score.desc())
        .all()
    )
    db.query(KeywordBundle).filter(KeywordBundle.run_id == run.id).delete(synchronize_session=False)
    db.flush()
    if not signals:
        return []
    proposed: list[dict[str, Any]] = []
    method = "llm_validated"
    by_scope: dict[tuple[str, str], list[AnalysisKeywordSignal]] = defaultdict(list)
    for signal in signals:
        by_scope[(signal.domain, signal.brand)].append(signal)
    for scoped_signals in by_scope.values():
        try:
            proposed.extend(_llm_groups(scoped_signals))
        except Exception:
            logger.exception(
                "LLM keyword bundling failed for %s; using deterministic fallback",
                scoped_signals[0].domain,
            )
            proposed.extend(_fallback_groups(scoped_signals))
            method = "llm_validated_with_fallback"

    by_keyword = {signal.keyword: signal for signal in signals}
    rows: list[KeywordBundle] = []
    for item in proposed:
        members = item["members"]
        main = by_keyword[item["main_keyword"]]
        score = sum(float(member["evidence_score"]) for member in members) / max(len(members), 1) * 100
        row = KeywordBundle(
            run_id=run.id,
            domain=main.domain,
            brand=main.brand,
            main_keyword=main.keyword,
            intent_family=item["intent_family"],
            page_type="cluster",
            page_subtype=_page_subtype(item["intent_family"]),
            bundle_score=round(score, 2),
            confidence="high" if method == "llm_validated" and len(members) > 1 else "medium",
            page_map_status="review_required",
            requires_human_review=True,
            method=method,
            evidence={"reason": item.get("reason", ""), "member_count": len(members)},
        )
        row.members = [
            KeywordBundleMember(
                keyword=member["keyword"],
                role=member["role"],
                evidence_score=member["evidence_score"],
                evidence=member["evidence"],
                rank_score=by_keyword[member["keyword"]].rank_score,
                search_volume=by_keyword[member["keyword"]].dataforseo_volume,
            )
            for member in members
        ]
        db.add(row)
        rows.append(row)
    db.commit()
    return rows


def serialize_bundle(row: KeywordBundle) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "domain": row.domain,
        "brand": row.brand,
        "main_keyword": row.main_keyword,
        "intent_family": row.intent_family,
        "page_type": row.page_type,
        "page_subtype": row.page_subtype,
        "bundle_score": row.bundle_score,
        "confidence": row.confidence,
        "page_map_status": row.page_map_status,
        "requires_human_review": row.requires_human_review,
        "method": row.method,
        "evidence": row.evidence,
        "members": [
            {
                "keyword": member.keyword,
                "role": member.role,
                "evidence_score": member.evidence_score,
                "evidence": member.evidence,
                "rank_score": member.rank_score,
                "search_volume": member.search_volume,
            }
            for member in row.members
        ],
    }


def bundles_for_run(db: Session, run_id: UUID) -> list[dict[str, Any]]:
    rows = db.query(KeywordBundle).filter(KeywordBundle.run_id == run_id).order_by(KeywordBundle.bundle_score.desc()).all()
    return [serialize_bundle(row) for row in rows]
