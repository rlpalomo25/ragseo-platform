"""Rule-based scoring: apply Doc 300 decision trees to keyword signals."""

from typing import Any

from app.services.analysis.fusion import KeywordSignal


def compute_revenue_signal(signal: KeywordSignal) -> tuple[str, str]:
    """
    Apply Doc 300's revenue signal decision tree.

    Returns:
        (revenue_signal, reason)
        revenue_signal in ["high", "medium", "low", "conflicting"]
        reason: human-readable explanation from the decision tree
    """
    # Doc 300 decision tree:
    # 1. Real leads/calls → high
    # 2. Conversion data but weak correlation → medium
    # 3. Volume but no conversion → medium
    # 4. Conflicting signals → low
    # 5. Else → low

    leads = signal.leads.get("leads", 0) or 0
    calls = signal.calls.get("calls", 0) or 0
    ga4_conversions = signal.ga4.get("conversions") or 0
    gsc_impressions = signal.gsc.get("impressions") or 0
    ahrefs_volume = signal.ahrefs.get("volume")
    ubersuggest_volume = signal.ubersuggest.get("volume")

    # Step 1: Real leads/calls
    if leads > 0 or calls > 0:
        reason = f"Real conversions: {leads} leads, {calls} calls"
        return ("high", reason)

    # Step 2: GA4 conversions (even if weak correlation)
    if ga4_conversions > 0:
        reason = f"Conversion data: {ga4_conversions} conversions in last 7 days"
        return ("medium", reason)

    # Step 3: Volume but no conversion
    volume = ahrefs_volume or ubersuggest_volume or 0
    if volume and volume > 0 and gsc_impressions and gsc_impressions > 0:
        reason = f"Search volume but no conversions: {gsc_impressions} GSC impressions, estimated {volume} monthly volume"
        return ("medium", reason)

    # Step 4: Conflicting signals (e.g., high volume but no impressions)
    if (ahrefs_volume or ubersuggest_volume) and not gsc_impressions:
        reason = "Conflicting signals: keyword volume estimated but not ranking"
        return ("low", reason)

    # Step 5: Else (no signals at all, or only position data)
    if gsc_impressions and gsc_impressions > 0:
        reason = f"Ranking traffic only: {gsc_impressions} impressions with no conversion data"
        return ("low", reason)

    reason = "Insufficient data to determine revenue signal"
    return ("low", reason)


def compute_data_confidence(signal: KeywordSignal) -> str:
    """
    Apply Doc 300's data confidence table.

    Returns:
        "high", "medium", or "low"
    """
    # Doc 300 confidence:
    # - HIGH: leads/calls correlate with traffic, or multiple data sources agree
    # - MEDIUM: volume only, or conversion but weak correlation
    # - LOW: conflicting signals or missing critical data

    has_leads = (signal.leads.get("leads") or 0) > 0
    has_calls = (signal.calls.get("calls") or 0) > 0
    has_ga4_conversions = (signal.ga4.get("conversions") or 0) > 0
    has_gsc_traffic = (signal.gsc.get("impressions") or 0) > 0
    has_serp_data = bool(signal.serp)
    has_volume_estimate = (signal.ahrefs.get("volume") or signal.ubersuggest.get("volume") or 0) > 0

    # HIGH: leads/calls + traffic correlation
    if (has_leads or has_calls) and has_gsc_traffic:
        return "high"

    # HIGH: multiple data sources (GA4 + GSC + SERP)
    sources_count = sum([
        1 for s in [has_gsc_traffic, has_ga4_conversions, has_serp_data, has_volume_estimate]
        if s
    ])
    if sources_count >= 3:
        return "high"

    # MEDIUM: single source or conversion + traffic
    if has_ga4_conversions or (has_gsc_traffic and has_volume_estimate):
        return "medium"

    # MEDIUM: traffic from GSC only
    if has_gsc_traffic:
        return "medium"

    # LOW: conflicting or missing
    return "low"


def compute_requires_human_review(signal: KeywordSignal, revenue_signal: str) -> bool:
    """
    Apply Doc 300's human-review triggers.

    Returns:
        True if this keyword should be flagged for human review
    """
    # Doc 300 triggers:
    # - Revenue signal is LOW and confidence is LOW
    # - Conflicting signals (volume but no ranking, or ranking but no volume)
    # - Critical source is missing or blocked
    # - Leads/calls present but no traffic data to correlate

    has_leads = (signal.leads.get("leads") or 0) > 0
    has_calls = (signal.calls.get("calls") or 0) > 0
    has_gsc_traffic = (signal.gsc.get("impressions") or 0) > 0
    has_ga4_conversions = (signal.ga4.get("conversions") or 0) > 0
    has_volume_estimate = (signal.ahrefs.get("volume") or signal.ubersuggest.get("volume") or 0) > 0

    # Leads/calls without traffic correlation
    if (has_leads or has_calls) and not has_gsc_traffic:
        return True

    # Very few sources represented
    sources_count = len(signal.sources_present)
    if sources_count < 2:
        return True

    # Conflicting signals
    if has_volume_estimate and not has_gsc_traffic:
        return True

    # Revenue is low and confidence is low
    confidence = compute_data_confidence(signal)
    if revenue_signal == "low" and confidence == "low":
        return True

    return False


def compute_opportunity_flags(signal: KeywordSignal) -> list[str]:
    """
    Compute opportunity flags for a keyword.

    Returns:
        List of flag strings: "near_page_1", "high_impressions_low_ctr", etc.
    """
    flags = []

    position = signal.gsc.get("position")
    impressions = signal.gsc.get("impressions") or 0
    ctr = signal.gsc.get("ctr") or 0
    ai_overview = signal.serp.get("ai_overview", False)
    serp_gaps = signal.serp.get("content_gaps", [])

    # Near page 1 (position 4–20)
    if position and 4 <= position <= 20:
        flags.append("near_page_1")

    # High impressions but low CTR
    if impressions > 100 and ctr and ctr < 0.05:
        flags.append("high_impressions_low_ctr")

    # AI Overview present but we're not cited
    if ai_overview:
        # TODO: check if we're cited in the AI Overview
        # For now, flag all keywords with AI Overview
        flags.append("ai_overview_gap")

    # Content gaps in SERP
    if serp_gaps and len(serp_gaps) > 0:
        flags.append("content_gap")

    # TODO: check priority keywords from context
    # For now, skip the priority flag

    return flags


def compute_rank_score(
    signal: KeywordSignal,
    revenue_signal: str,
    data_confidence: str,
    flags: list[str],
) -> float:
    """
    Compute a rank score for sorting keywords by opportunity.

    Returns:
        0.0–100.0, where higher is more important
    """
    score = 0.0

    # Revenue signal (40 points max)
    revenue_weights = {"high": 40, "medium": 25, "low": 10, "conflicting": 5}
    score += revenue_weights.get(revenue_signal, 0)

    # Data confidence (30 points max)
    confidence_weights = {"high": 30, "medium": 15, "low": 5}
    score += confidence_weights.get(data_confidence, 0)

    # Flags (20 points max)
    score += len(flags) * 2

    # Traffic volume (10 points max)
    impressions = signal.gsc.get("impressions") or 0
    if impressions > 1000:
        score += 10
    elif impressions > 100:
        score += 5

    return min(score, 100.0)


def score_signal(signal: KeywordSignal) -> dict[str, Any]:
    """
    Apply all scoring rules to a keyword signal.

    Returns:
        dict with computed fields:
            - revenue_signal
            - revenue_signal_reason
            - data_confidence
            - requires_human_review
            - flags
            - rank_score
    """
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
    }
