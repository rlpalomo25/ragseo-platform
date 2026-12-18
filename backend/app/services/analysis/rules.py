"""Rule-based scoring: apply Doc 300 decision trees to keyword signals.

Doc 300's core ordering is respected: real leads/calls outrank search volume,
conversion data outranks traffic estimates. Where a source does not measure a
keyword (GA4 and lead summaries are domain-level in this platform), that fact
lowers confidence instead of being guessed at.
"""

import math
from typing import Any

from app.services.analysis.fusion import KeywordSignal

MIN_RECOMMENDATION_IMPRESSIONS = 25
MIN_RECOMMENDATION_VOLUME = 100


def _has_conversion_data(signal: KeywordSignal) -> bool:
    return bool(signal.leads.get("leads") or signal.calls.get("calls"))


def _keyword_conversions(signal: KeywordSignal) -> int:
    return int(signal.calls.get("calls") or 0) + int(signal.leads.get("leads") or 0)


def compute_revenue_signal(signal: KeywordSignal) -> tuple[str, str]:
    """Doc 300 revenue-signal decision tree.

    Returns (signal, reason) where signal is high | medium | low | conflicting.
    """
    leads = int(signal.leads.get("leads") or 0)
    calls = int(signal.calls.get("calls") or 0)
    impressions = int(signal.gsc.get("impressions") or 0)
    clicks = int(signal.gsc.get("clicks") or 0)
    volume = signal.dataforseo.get("volume")
    if volume is None:
        volume = signal.ahrefs.get("volume")
    if volume is None:
        volume = signal.ubersuggest.get("volume")

    # 1. Real leads/calls
    if leads or calls:
        parts = []
        if leads:
            parts.append(f"{leads} leads")
        if calls:
            parts.append(f"{calls} calls")
        return "high", "Real conversions recorded: " + ", ".join(parts) + "."

    # 2. Conversion data but weak correlation: measured traffic with no conversion
    #    evidence yet (GA4 conversions are domain-level, so not claimable here).
    if impressions or clicks:
        if volume:
            return (
                "medium",
                f"Measured search traffic ({impressions} impressions, {clicks} clicks) "
                f"with a {volume} volume estimate, but no keyword-level conversions.",
            )
        return (
            "medium",
            f"Measured search traffic ({impressions} impressions, {clicks} clicks) "
            "but no keyword-level conversions.",
        )

    # 3. Volume but no conversion and no measured traffic
    if volume:
        return (
            "low",
            f"Estimated volume of {volume} but no measured search traffic or conversions.",
        )

    # 4. SERP-only presence: market exists, nothing measured for us
    if signal.serp:
        return (
            "low",
            "SERP data exists but no measured traffic or conversion signal for this keyword.",
        )

    # 5. No signal
    return "low", "Insufficient data to determine a revenue signal."


def compute_data_confidence(signal: KeywordSignal) -> str:
    """Doc 300 confidence table applied to the sources we actually have."""
    has_gsc = bool(signal.gsc.get("impressions") or signal.gsc.get("clicks"))
    has_serp = bool(signal.serp)
    has_volume = bool(
        signal.dataforseo.get("volume")
        or signal.ahrefs.get("volume")
        or signal.ubersuggest.get("volume")
    )
    has_conversions = _has_conversion_data(signal)

    # HIGH: conversions corroborated by measured traffic.
    if has_conversions and has_gsc:
        return "high"

    # HIGH: three independent measured/estimated sources agree.
    if sum([has_gsc, has_serp, has_volume, has_conversions]) >= 3:
        return "high"

    # MEDIUM: measured traffic plus one supporting source.
    if has_gsc and (has_serp or has_volume):
        return "medium"

    # MEDIUM: measured traffic alone.
    if has_gsc:
        return "medium"

    # LOW: estimates or market data without any measured traffic.
    return "low"


def compute_requires_human_review(signal: KeywordSignal, revenue_signal: str) -> bool:
    """Doc 300 human-review triggers."""
    has_gsc = bool(signal.gsc.get("impressions") or signal.gsc.get("clicks"))
    has_conversions = _has_conversion_data(signal)
    has_volume = bool(
        signal.dataforseo.get("volume")
        or signal.ahrefs.get("volume")
        or signal.ubersuggest.get("volume")
    )

    # Conversions without any measured traffic to correlate against.
    if has_conversions and not has_gsc:
        return True

    # Conflicting: an estimate exists but nothing measured.
    if has_volume and not has_gsc:
        return True

    # Low revenue on low confidence.
    return bool(revenue_signal == "low" and compute_data_confidence(signal) == "low")


def compute_opportunity_flags(signal: KeywordSignal) -> list[str]:
    """Opportunity flags derived only from measured fields."""
    flags: list[str] = []

    position = signal.gsc.get("position")
    impressions = int(signal.gsc.get("impressions") or 0)
    ctr = signal.gsc.get("ctr")
    serp = signal.serp or {}

    if position is not None and 4 <= position <= 20:
        flags.append("near_page_1")

    if impressions > 100 and ctr is not None and ctr < 0.05:
        flags.append("high_impressions_low_ctr")

    if serp.get("ai_overview") and not serp.get("ai_cited"):
        flags.append("ai_overview_gap")

    if int(serp.get("gap_count") or 0) > 0:
        flags.append("content_gap")

    if serp.get("our_position") and serp.get("our_position") > 20:
        flags.append("weak_serp_position")

    return flags


def compute_rank_score(
    signal: KeywordSignal,
    revenue_signal: str,
    data_confidence: str,
    flags: list[str],
) -> float:
    """Composite 0-100 rank score: revenue first, then confidence, then flags."""
    score = 0.0
    score += {"high": 50, "medium": 30, "low": 10, "conflicting": 5}.get(revenue_signal, 0)
    score += {"high": 30, "medium": 18, "low": 6}.get(data_confidence, 0)
    score += min(len(flags) * 4, 12)

    impressions = int(signal.gsc.get("impressions") or 0)
    clicks = int(signal.gsc.get("clicks") or 0)
    volume = (
        signal.dataforseo.get("volume")
        or signal.ahrefs.get("volume")
        or signal.ubersuggest.get("volume")
        or 0
    )
    # Demand and measured traffic must matter. Previously one impression at
    # position 10 scored the same as a genuinely useful near-page-one query.
    score += min(math.log10(max(float(volume), 0) + 1) * 5, 20)
    score += min(math.log10(impressions + 1) * 3, 12)
    score += min(clicks * 2, 8)
    return min(score, 100.0)


def recommendation_tier(signal: KeywordSignal) -> tuple[str, str]:
    """Classify whether a keyword has enough evidence to enter article recommendations."""
    leads = int(signal.leads.get("leads") or 0)
    calls = int(signal.calls.get("calls") or 0)
    clicks = int(signal.gsc.get("clicks") or 0)
    impressions = int(signal.gsc.get("impressions") or 0)
    volume = (
        signal.dataforseo.get("volume")
        or signal.ahrefs.get("volume")
        or signal.ubersuggest.get("volume")
    )
    if leads or calls:
        return "conversion_signal", "Keyword-level leads or calls are recorded."
    if clicks > 0 or impressions >= MIN_RECOMMENDATION_IMPRESSIONS:
        return "measured_demand", (
            f"Measured search demand: {impressions} impressions and {clicks} clicks."
        )
    if volume is not None and float(volume) >= MIN_RECOMMENDATION_VOLUME:
        return "estimated_demand", f"Estimated search volume: {int(volume)}."
    return "research_only", (
        "Insufficient demand evidence: fewer than 25 impressions, no clicks, "
        "and no volume estimate of at least 100."
    )


def score_signal(signal: KeywordSignal) -> dict[str, Any]:
    """Apply every Doc 300 rule to one keyword signal."""
    revenue_signal, revenue_reason = compute_revenue_signal(signal)
    data_confidence = compute_data_confidence(signal)
    requires_review = compute_requires_human_review(signal, revenue_signal)
    flags = compute_opportunity_flags(signal)
    rank_score = compute_rank_score(signal, revenue_signal, data_confidence, flags)
    return {
        "revenue_signal": revenue_signal,
        "revenue_signal_reason": revenue_reason,
        "data_confidence": data_confidence,
        "requires_human_review": requires_review,
        "flags": ",".join(flags) if flags else None,
        "rank_score": rank_score,
        "recommendation_tier": recommendation_tier(signal)[0],
        "recommendation_reason": recommendation_tier(signal)[1],
    }
