"""Analysis runner: orchestrate collection, fusion, and scoring."""

import logging
from datetime import datetime, UTC
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session as DBSession

from app.models import AnalysisRun, AnalysisKeywordSignal, AnalysisContext
from app.services.analysis.sources import collect_all_sources
from app.services.analysis.fusion import fuse_sources, KeywordSignal
from app.services.analysis.rules import score_signal
from app.services.doctrine import detect_brand

logger = logging.getLogger(__name__)


BRAND_DOMAINS = {
    "mastershield": "mastershield.com",
    "kleangutter": "kleangutter.com",
    "mmgg": "mmgg.dev",
}


def _load_active_roster(context: AnalysisContext) -> set[str]:
    """Load active roster keywords from context (normalized)."""
    roster = set()
    for item in context.active_roster:
        kw = (item.get("keyword") or "").strip().lower()
        if kw:
            roster.add(kw)
    return roster


def run_analysis(db: DBSession, started_by: str) -> AnalysisRun:
    """
    Execute a full analysis run:
    1. Load context (roster, phase, priority)
    2. For each domain: collect from all sources, fuse by keyword, score
    3. Store the run with all keyword signals
    4. Return the run record

    Args:
        db: database session
        started_by: "admin" or "weekly_schedule"

    Returns:
        AnalysisRun with status "completed" or "failed"
    """
    run_id = uuid4()
    logger.info(f"Starting analysis run {run_id}, started_by={started_by}")

    # Load current context
    context = db.query(AnalysisContext).filter_by(is_current=True).first()
    if not context:
        logger.error("No active analysis context found. Creating empty context.")
        context = AnalysisContext(
            id=uuid4(),
            is_current=True,
            version=1,
            updated_at=datetime.now(UTC),
            updated_by="system",
            active_roster=[],
            build_phase=1,
            priority_keywords=[],
            priority_notes=None,
        )
        db.add(context)
        db.commit()

    active_roster = _load_active_roster(context)
    logger.info(f"Active roster has {len(active_roster)} keywords")

    # Create the run record
    run = AnalysisRun(
        id=run_id,
        status="running",
        started_at=datetime.now(UTC),
        completed_at=None,
        started_by=started_by,
        summary=None,
        error_message=None,
        source_coverage={},
        context_snapshot_id=context.id,
        keyword_count=0,
        high_revenue_count=0,
        near_page1_count=0,
        requires_review_count=0,
    )
    db.add(run)
    db.flush()
    logger.info(f"Created run record {run_id}")

    try:
        all_signals = {}
        source_coverage = {}

        # For each domain, collect and score
        for brand, domain in BRAND_DOMAINS.items():
            logger.info(f"Analyzing {domain} ({brand})")

            # Collect from all sources
            source_results = collect_all_sources(db, domain)

            # Update coverage
            for source_name, result in source_results.items():
                source_coverage[f"{source_name}_{domain}"] = {
                    "status": result.status,
                    "period": result.period,
                    "count": len(result.rows),
                    "note": result.note,
                    "error": result.error,
                }
                logger.info(f"  {source_name}: {result.status} ({len(result.rows)} rows)")

            # Fuse and score
            signals = fuse_sources(source_results, brand, domain)
            logger.info(f"  Fused into {len(signals)} unique keywords for {domain}")

            for keyword, signal in signals.items():
                # Skip keywords already on the roster
                if keyword in active_roster:
                    logger.debug(f"  Skipping {keyword} (on active roster)")
                    signal.already_on_roster = True
                    continue

                # Score the signal
                score_dict = score_signal(signal)
                signal_obj = AnalysisKeywordSignal(
                    id=uuid4(),
                    run_id=run_id,
                    keyword=signal.keyword,
                    domain=signal.domain,
                    brand=signal.brand,
                    # GSC
                    gsc_clicks=signal.gsc.get("clicks"),
                    gsc_impressions=signal.gsc.get("impressions"),
                    gsc_ctr=signal.gsc.get("ctr"),
                    gsc_position=signal.gsc.get("position"),
                    gsc_pages=signal.gsc.get("pages"),
                    gsc_provenance="SearchConsoleDim (28 days)" if signal.gsc else None,
                    # GA4
                    ga4_sessions=signal.ga4.get("sessions"),
                    ga4_conversions=signal.ga4.get("conversions"),
                    ga4_conversion_rate=signal.ga4.get("conversion_rate"),
                    ga4_landing_pages=signal.ga4.get("landing_page"),
                    ga4_provenance="GA4 (7 days)" if signal.ga4 else None,
                    # SERP
                    serp_page_type=signal.serp.get("page_type"),
                    serp_ai_overview=signal.serp.get("ai_overview"),
                    serp_our_position=signal.serp.get("our_position"),
                    serp_top_competitor=signal.serp.get("top_competitor"),
                    serp_content_gaps=signal.serp.get("content_gaps"),
                    serp_question_count=signal.serp.get("question_count"),
                    serp_provenance="SERP Drive Export" if signal.serp else None,
                    # Ahrefs
                    ahrefs_volume=signal.ahrefs.get("volume"),
                    ahrefs_difficulty=signal.ahrefs.get("difficulty"),
                    ahrefs_traffic_potential=signal.ahrefs.get("traffic_potential"),
                    ahrefs_trend=signal.ahrefs.get("trend"),
                    ahrefs_provenance="Ahrefs API" if signal.ahrefs else None,
                    # Ubersuggest
                    ubersuggest_volume=signal.ubersuggest.get("volume"),
                    ubersuggest_difficulty=signal.ubersuggest.get("difficulty"),
                    ubersuggest_trend=signal.ubersuggest.get("trend"),
                    ubersuggest_provenance="Ubersuggest KBT" if signal.ubersuggest else None,
                    # Visby
                    visby_ai_visibility=signal.visby.get("ai_visibility"),
                    visby_citation_count=signal.visby.get("citation_count"),
                    visby_provenance="Visby AI Visibility" if signal.visby else None,
                    # Leads & calls
                    leads_count=signal.leads.get("leads"),
                    leads_provenance="LeadSummary (7 days)" if signal.leads else None,
                    calls_count=signal.calls.get("calls"),
                    calls_provenance="CallTracking (7 days)" if signal.calls else None,
                    # Scores
                    revenue_signal=score_dict["revenue_signal"],
                    revenue_signal_reason=score_dict["revenue_signal_reason"],
                    data_confidence=score_dict["data_confidence"],
                    requires_human_review=score_dict["requires_human_review"],
                    flags=score_dict["flags"],
                    rank_score=score_dict["rank_score"],
                    already_on_roster=False,
                )
                db.add(signal_obj)
                all_signals[keyword] = signal_obj

        # Update run counts
        run.source_coverage = source_coverage
        run.keyword_count = len(all_signals)
        run.high_revenue_count = sum(1 for s in all_signals.values() if s.revenue_signal == "high")
        run.near_page1_count = sum(1 for s in all_signals.values() if s.flags and "near_page_1" in s.flags)
        run.requires_review_count = sum(1 for s in all_signals.values() if s.requires_human_review)

        run.summary = (
            f"{run.keyword_count} keywords analysed, {run.high_revenue_count} high revenue, "
            f"{run.near_page1_count} near page 1, {run.requires_review_count} flagged for review"
        )
        run.status = "completed"
        run.completed_at = datetime.now(UTC)

        db.commit()
        logger.info(f"Completed run {run_id}: {run.summary}")

        return run

    except Exception as e:
        logger.exception(f"Error in analysis run {run_id}: {e}")
        run.status = "failed"
        run.error_message = str(e)
        run.completed_at = datetime.now(UTC)
        db.commit()
        raise
