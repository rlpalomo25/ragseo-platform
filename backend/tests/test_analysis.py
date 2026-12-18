"""Analysis phase tests."""

from app.services.analysis.fusion import KeywordSignal, normalize_keyword
from app.services.analysis.rules import (
    compute_data_confidence,
    compute_opportunity_flags,
    compute_revenue_signal,
    score_signal,
)


class TestKeywordNormalization:
    def test_normalize_keyword(self):
        assert normalize_keyword("  GUTTER GUARDS  ") == "gutter guards"
        assert normalize_keyword("GUtTeR GUaRdS") == "gutter guards"
        assert normalize_keyword("") == ""
        assert normalize_keyword("  ") == ""


class TestRevenueSignal:
    def test_high_leads(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test",
            leads={"leads": 5}
        )
        signal.leads = {"leads": 5}
        revenue, reason = compute_revenue_signal(signal)
        assert revenue == "high"
        assert "leads" in reason.lower()

    def test_high_calls(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test",
            calls={"calls": 3}
        )
        signal.calls = {"calls": 3}
        revenue, reason = compute_revenue_signal(signal)
        assert revenue == "high"
        assert "calls" in reason.lower()

    def test_low_no_data(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test"
        )
        revenue, _reason = compute_revenue_signal(signal)
        assert revenue == "low"

    def test_medium_measured_traffic(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test",
            gsc={"impressions": 120, "clicks": 4},
        )
        signal.gsc = {"impressions": 120, "clicks": 4}
        revenue, reason = compute_revenue_signal(signal)
        assert revenue == "medium"
        assert "traffic" in reason.lower()


class TestDataConfidence:
    def test_high_leads_plus_traffic(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test",
            gsc={"impressions": 100},
            leads={"leads": 1}
        )
        signal.gsc = {"impressions": 100}
        signal.leads = {"leads": 1}
        signal.sources_present.add("gsc")
        signal.sources_present.add("leads")
        confidence = compute_data_confidence(signal)
        assert confidence == "high"

    def test_medium_gsc_only(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test",
            gsc={"impressions": 50}
        )
        signal.gsc = {"impressions": 50}
        signal.sources_present.add("gsc")
        confidence = compute_data_confidence(signal)
        assert confidence == "medium"

    def test_low_no_data(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test"
        )
        confidence = compute_data_confidence(signal)
        assert confidence == "low"


class TestOpportunityFlags:
    def test_near_page_1(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test",
            gsc={"position": 10}
        )
        signal.gsc = {"position": 10}
        flags = compute_opportunity_flags(signal)
        assert "near_page_1" in flags

    def test_high_impressions_low_ctr(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test",
            gsc={"impressions": 200, "ctr": 0.03}
        )
        signal.gsc = {"impressions": 200, "ctr": 0.03}
        flags = compute_opportunity_flags(signal)
        assert "high_impressions_low_ctr" in flags

    def test_no_flags(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test",
            gsc={"impressions": 10, "ctr": 0.5}
        )
        signal.gsc = {"impressions": 10, "ctr": 0.5}
        flags = compute_opportunity_flags(signal)
        assert len(flags) == 0


class TestScoreSignal:
    def test_full_scoring(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test"
        )
        signal.gsc = {"impressions": 150, "clicks": 10, "position": 8}
        signal.leads = {"leads": 2}
        signal.sources_present = {"gsc", "leads"}

        result = score_signal(signal)

        assert result["revenue_signal"] == "high"
        assert result["data_confidence"] == "high"
        assert result["requires_human_review"] is False
        assert isinstance(result["rank_score"], float)
        assert result["rank_score"] > 0
        assert result["recommendation_tier"] == "conversion_signal"

    def test_low_evidence_is_research_only(self):
        signal = KeywordSignal(
            keyword="test",
            domain="example.com",
            brand="test",
            gsc={"impressions": 2, "clicks": 0},
        )

        result = score_signal(signal)

        assert result["recommendation_tier"] == "research_only"
