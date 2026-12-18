"""Doc 300 Intel Pack contract tests."""

from datetime import date

import pytest
from app.schemas.intel_pack import IntelPackBatch
from app.services.analysis.intel_pack import _fallback_pack, _make_pack_ids_unique
from pydantic import ValidationError


def _pack(number: int = 1) -> dict:
    return {
        "intel_pack_id": f"INT-gutter-guards-20261202-{number:02d}",
        "keyword": f"gutter guards {number}",
        "keyword_type": "category",
        "opportunity_type": "cluster_expansion",
        "seasonality": "evergreen",
        "recommended_action": "new_cluster_article",
        "priority_rank": number,
        "win_vector": "Competitors miss the mechanism. We explain the difference.",
        "pillar_alignment": "Category pillar — supports evaluation intent.",
        "cluster_role": "core",
        "revenue_signal": "medium",
        "revenue_justification": "Search evidence indicates consideration intent.",
        "search_volume": "N/A searches/month",
        "volume_trend": "stable",
        "competitive_gap": "Competitor evidence is incomplete.",
        "top_competitor": "Not available",
        "data_confidence": "low",
        "brand_deployment_recommendation": {
            "mode": "single-brand",
            "reason": "Human review is required.",
        },
        "requires_human_review": True,
        "human_review_reason": "Search evidence is incomplete.",
        "created_date": "2026-12-02",
    }


def test_requires_exactly_two_packs():
    payload = {
        "batch_id": "BATCH-20261202-01",
        "batch_priority": "revenue",
        "schema_version": "1.0",
        "created_date": "2026-12-02",
        "intel_packs": [_pack(1), _pack(2)],
    }
    assert len(IntelPackBatch.model_validate(payload).intel_packs) == 2


@pytest.mark.parametrize("count", [0, 1, 3])
def test_rejects_wrong_pack_count(count: int):
    payload = {
        "batch_id": "BATCH-20261202-01",
        "batch_priority": "revenue",
        "schema_version": "1.0",
        "created_date": "2026-12-02",
        "intel_packs": [_pack(index + 1) for index in range(count)],
    }
    with pytest.raises(ValidationError, match="exactly two"):
        IntelPackBatch.model_validate(payload)


def test_rejects_invalid_search_volume():
    payload = {
        "batch_id": "BATCH-20261202-01",
        "batch_priority": "revenue",
        "schema_version": "1.0",
        "created_date": "2026-12-02",
        "intel_packs": [_pack(1), _pack(2)],
    }
    payload["intel_packs"][0]["search_volume"] = "unknown"
    with pytest.raises(ValidationError, match="search_volume"):
        IntelPackBatch.model_validate(payload)


def test_fallback_is_explicitly_review_required():
    class Signal:
        keyword = "gutter guards"
        brand = "mastershield"
        revenue_signal = "low"
        revenue_signal_reason = "No keyword-level conversion evidence."
        data_confidence = "low"
        serp_top_competitor = None
        dataforseo_volume = None
        dataforseo_trend = None
        ubersuggest_volume = None
        ahrefs_volume = None
        ubersuggest_trend = None
        ahrefs_trend = None

    result = _fallback_pack(Signal(), 1, date(2026, 12, 2).isoformat())
    assert result["search_volume"] == "N/A searches/month"
    assert result["requires_human_review"] is True


def test_pack_ids_are_reassigned_when_payload_repeats_an_existing_id(db_session):
    payload = {
        "batch_id": "BATCH-20261202-01",
        "batch_priority": "revenue",
        "schema_version": "1.0",
        "created_date": "2026-12-02",
        "intel_packs": [_pack(1), _pack(2)],
    }
    payload["intel_packs"][1]["intel_pack_id"] = payload["intel_packs"][0]["intel_pack_id"]
    validated = IntelPackBatch.model_validate(payload)

    _make_pack_ids_unique(db_session, validated, "2026-12-02")

    assert validated.intel_packs[0].intel_pack_id != validated.intel_packs[1].intel_pack_id


def test_intel_pack_prompt_states_hard_field_constraints():
    from app.services.analysis.intel_pack import _prompt

    prompt = _prompt("doctrine", [{"keyword": "gutter guards"}], "2026-12-11", 1)

    assert '"win_vector"' in prompt
    assert "at most TWO sentences" in prompt
    assert "exactly ONE sentence" in prompt
    assert '"search_volume": "<digits with commas> searches/month OR N/A searches/month"' in prompt
    assert "Do not add fields" in prompt
