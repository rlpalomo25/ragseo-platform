"""Keyword bundle safety rails."""

from types import SimpleNamespace

from app.services.analysis.keyword_bundles import _fallback_groups, intent_family


def _signal(keyword: str, score: float = 50):
    return SimpleNamespace(
        keyword=keyword,
        domain="mastershield.com",
        brand="mastershield",
        rank_score=score,
        revenue_signal="medium",
        gsc_impressions=100,
        gsc_clicks=5,
        dataforseo_volume=300,
        dataforseo_difficulty=40,
        serp_question_count=2,
        flags=None,
    )


def test_intent_family_keeps_pricing_separate_from_installation():
    assert intent_family("gutter guard cost") == "pricing"
    assert intent_family("gutter guard installation") == "installation"


def test_fallback_selects_highest_ranked_keyword_as_main():
    bundles = _fallback_groups(
        [
            _signal("best gutter guards", 20),
            _signal("best gutter guard system", 80),
            _signal("gutter guard installation cost", 60),
        ]
    )

    main_keywords = {bundle["main_keyword"] for bundle in bundles}
    assert "best gutter guard system" in main_keywords
    assert "gutter guard installation cost" in main_keywords


def test_fallback_does_not_duplicate_keywords():
    bundles = _fallback_groups(
        [_signal("gutter guard cost", 80), _signal("gutter guard price", 70)]
    )
    members = [member["keyword"] for bundle in bundles for member in bundle["members"]]
    assert len(members) == len(set(members))
