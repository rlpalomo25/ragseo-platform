"""Analysis Overseer: orchestrates collect → fuse → analyst → validate → store.

The overseer is a deterministic state machine, NOT an LLM. It:
  1. Collects data from all sources (Phase A — existing).
  2. Fuses metrics by keyword (existing).
  3. Packages evidence and sends batches to the Analyst LLM.
  4. Validates the analyst's output (schema, completeness).
  5. Retries failed batches with error feedback (up to 2 retries).
  6. Stores validated results.
  7. Generates an executive summary.

If the LLM is unavailable (no API key, timeout, etc.), falls back to
the deterministic rule engine so analysis never silently fails.
"""

import hashlib
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models import AnalysisContext, AnalysisKeywordSignal, AnalysisRun, AnalystResultCache
from app.services.analysis.fusion import KeywordSignal, fuse_sources
from app.services.analysis.rules import score_signal
from app.services.analysis.sources import ANALYSIS_DOMAINS, collect_all_sources

logger = logging.getLogger(__name__)

BATCH_SIZE = 25
MAX_RETRIES = 2

DOMAIN_BRANDS = {
    "mastershield.com": "mastershield",
    "kleangutter.com": "kleangutter",
    "micromeshgutterguards.com": "mmgg",
}


def _active_roster(context: AnalysisContext) -> set[str]:
    roster: set[str] = set()
    for item in context.active_roster or []:
        kw = (item.get("keyword") or "").strip().lower()
        if kw:
            roster.add(kw)
    return roster


def _priority_keywords(context: AnalysisContext) -> set[str]:
    priority: set[str] = set()
    for item in context.priority_keywords or []:
        kw = (item.get("keyword") or "").strip().lower()
        if kw:
            priority.add(kw)
    return priority


def _ensure_context(db: DBSession) -> AnalysisContext:
    context = db.query(AnalysisContext).filter_by(is_current=True).first()
    if context is not None:
        return context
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
    db.refresh(context)
    return context


def _signal_to_evidence(signal: KeywordSignal) -> dict:
    """Convert a KeywordSignal into a plain dict for the analyst."""
    evidence: dict[str, Any] = {}
    if signal.gsc:
        evidence["gsc"] = signal.gsc
    if signal.ga4:
        evidence["ga4"] = signal.ga4
    if signal.serp:
        evidence["serp"] = signal.serp
    if signal.ahrefs:
        evidence["ahrefs"] = signal.ahrefs
    if signal.ubersuggest:
        evidence["ubersuggest"] = signal.ubersuggest
    if signal.dataforseo:
        evidence["dataforseo"] = signal.dataforseo
    if signal.visby:
        evidence["visby"] = signal.visby
    if signal.leads:
        evidence["leads"] = signal.leads
    if signal.calls:
        evidence["calls"] = signal.calls
    return evidence


def _compute_rank_score(
    revenue_signal: str, data_confidence: str, flags: list[str], impressions: int,
) -> float:
    """Compute rank score from analyst output (same formula as rules.py)."""
    score = 0.0
    score += {"high": 50, "medium": 30, "low": 10, "conflicting": 5}.get(revenue_signal, 0)
    score += {"high": 30, "medium": 18, "low": 6}.get(data_confidence, 0)
    score += min(len(flags) * 4, 12)
    if impressions >= 1000:
        score += 8
    elif impressions >= 100:
        score += 4
    return min(score, 100.0)


def _try_analyst_batch(
    db: DBSession,
    batch: list[dict],
    domain: str,
    brand: str,
    priority: set[str],
    build_phase: int,
    domain_context: dict | None = None,
    model: str | None = None,
) -> list[dict] | None:
    """Try to get analyst LLM results for a batch. Returns None on failure."""
    settings = get_settings()
    if not settings.anthropic_api_key:
        logger.info("No Anthropic API key — skipping analyst for batch")
        return None

    try:
        from app.services.agents.analyst import analyze_keyword_batch

        results = analyze_keyword_batch(
            db=db,
            keywords=batch,
            domain=domain,
            brand=brand,
            priority_keywords=priority,
            build_phase=build_phase,
            domain_context=domain_context,
            model=model,
        )
        # Convert to dicts for the overseer
        return [r.model_dump() for r in results]

    except SoftTimeLimitExceeded:
        raise  # never swallow the Celery time limit
    except Exception as exc:
        logger.warning(
            "Analyst batch failed for %s (%d keywords): %s",
            domain, len(batch), exc,
        )
        return None


def _analyst_cache_key(
    *,
    domain: str,
    brand: str,
    keyword: str,
    evidence: dict,
    is_priority: bool,
    build_phase: int,
    domain_context: dict | None,
    model: str,
) -> str:
    """Fingerprint of every input that shapes one keyword's Analyst result."""
    canonical = json.dumps(
        {
            "domain": domain,
            "brand": brand,
            "keyword": keyword.strip().lower(),
            "evidence": evidence,
            "priority": bool(is_priority),
            "build_phase": build_phase,
            "domain_context": domain_context or {},
            "model": model,
        },
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def _analyst_cache_lookup(
    db: DBSession, keys: dict[str, str]
) -> dict[str, dict]:
    """Return {lowercase keyword: cached result} for fingerprint hits."""
    if not keys:
        return {}
    rows = (
        db.query(AnalystResultCache)
        .filter(AnalystResultCache.cache_key.in_(list(keys.values())))
        .all()
    )
    by_key = {row.cache_key: row for row in rows}
    return {
        keyword: by_key[key].result
        for keyword, key in keys.items()
        if key in by_key
    }


def _analyst_cache_store(
    db: DBSession,
    *,
    domain: str,
    items: dict[str, tuple[str, dict]],
    model: str,
) -> None:
    """Upsert fresh Analyst results so later runs can reuse them."""
    for keyword, (cache_key, result) in items.items():
        row = (
            db.query(AnalystResultCache)
            .filter_by(cache_key=cache_key)
            .one_or_none()
        )
        if row is None:
            row = AnalystResultCache(
                id=uuid4(), cache_key=cache_key, domain=domain,
                keyword=keyword, model=model, result=result,
            )
            db.add(row)
        else:
            row.result = result
            row.model = model
            row.keyword = keyword
    db.commit()


def _triage_select(
    evidence_list: list[tuple[str, Any, dict]],
    priority: set[str],
    cap: int,
) -> set[str]:
    """Pick which keywords get an LLM Analyst call when a cap is set.

    Priority keywords always go first, then by measured opportunity
    (impressions + clicks weight). Keywords not selected keep working via
    the deterministic fallback in Step 4 — they are still stored.
    """
    if cap <= 0 or len(evidence_list) <= cap:
        return {keyword for keyword, _, _ in evidence_list}

    def score(item: tuple[str, Any, dict]) -> tuple[int, float]:
        keyword, _signal, ev = item
        gsc = ev.get("gsc") or {}
        opportunity = float(gsc.get("impressions") or 0) + 25.0 * float(gsc.get("clicks") or 0)
        return (1 if keyword in priority else 0, opportunity)

    ranked = sorted(evidence_list, key=score, reverse=True)
    return {keyword for keyword, _, _ in ranked[:cap]}


def _run_analyst_batches(
    batches: list[list[dict]],
    *,
    domain: str,
    brand: str,
    priority: set[str],
    build_phase: int,
    domain_context: dict | None,
    model: str | None,
    concurrency: int,
    session_factory=None,
) -> tuple[dict[str, dict], bool]:
    """Run Analyst batches in parallel; each worker owns a DB session.

    Batches are independent (same domain, disjoint keywords), so results
    merge trivially. Returns ({lowercase keyword: result}, any_batch_failed).
    """
    if session_factory is None:
        from app.database import SessionLocal

        session_factory = SessionLocal

    def run_one(batch: list[dict]) -> list[dict] | None:
        result = None
        for _attempt in range(MAX_RETRIES + 1):
            session = session_factory()
            try:
                result = _try_analyst_batch(
                    session, batch, domain, brand, priority, build_phase,
                    domain_context, model=model,
                )
            finally:
                session.close()
            if result is not None:
                break
        return result

    results: dict[str, dict] = {}
    any_failed = False
    workers = max(1, concurrency)
    if workers == 1 or len(batches) <= 1:
        outcomes = [run_one(batch) for batch in batches]
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            outcomes = list(pool.map(run_one, batches))
    for _batch, result in zip(batches, outcomes, strict=True):
        if result is None:
            any_failed = True
            continue
        for item in result:
            results[item["keyword"].lower().strip()] = item
    return results, any_failed


def _try_run_summary(
    db: DBSession,
    run: AnalysisRun,
    all_signals: list[AnalysisKeywordSignal],
) -> dict | None:
    """Try to generate an executive summary. Returns None on failure."""
    settings = get_settings()
    if not settings.anthropic_api_key:
        return None

    try:
        from app.services.agents.analyst import generate_run_summary

        total_impressions = sum(
            kw.gsc_impressions or 0 for kw in all_signals
        )
        total_clicks = sum(kw.gsc_clicks or 0 for kw in all_signals)
        from app.services.analysis.metrics import weighted_avg_position

        avg_position, _ = weighted_avg_position(all_signals)

        # Domain breakdown
        domain_map: dict[str, dict] = {}
        for kw in all_signals:
            key = kw.domain
            if key not in domain_map:
                domain_map[key] = {
                    "domain": kw.domain, "brand": kw.brand,
                    "count": 0, "high_revenue": 0,
                }
            domain_map[key]["count"] += 1
            if kw.revenue_signal == "high":
                domain_map[key]["high_revenue"] += 1

        # Top opportunities
        top = sorted(all_signals, key=lambda k: k.rank_score or 0, reverse=True)[:10]
        top_opps = [
            {
                "keyword": kw.keyword,
                "domain": kw.domain,
                "rank_score": kw.rank_score,
                "revenue_signal": kw.revenue_signal,
                "recommendation": kw.analyst_recommendation or "",
            }
            for kw in top
        ]

        return generate_run_summary(
            db=db,
            stats={
                "keyword_count": run.keyword_count,
                "high_revenue_count": run.high_revenue_count,
                "near_page1_count": run.near_page1_count,
                "requires_review_count": run.requires_review_count,
                "total_impressions": total_impressions,
                "total_clicks": total_clicks,
                "avg_position": avg_position,
            },
            domain_breakdown=list(domain_map.values()),
            top_opportunities=top_opps,
        )

    except SoftTimeLimitExceeded:
        raise  # never swallow the Celery time limit
    except Exception as exc:
        logger.warning("Run summary generation failed: %s", exc)
        return None


# A run older than the analysis task's hard limit (65 min) that still says
# "running" was killed; it must not block new runs forever.
ACTIVE_RUN_WINDOW_MINUTES = 70


def active_run(db: DBSession) -> AnalysisRun | None:
    """Return a run that is genuinely still in progress, if any."""
    from datetime import timedelta

    cutoff = datetime.now(UTC) - timedelta(minutes=ACTIVE_RUN_WINDOW_MINUTES)
    return (
        db.query(AnalysisRun)
        .filter(AnalysisRun.status == "running", AnalysisRun.started_at >= cutoff)
        .order_by(AnalysisRun.started_at.desc())
        .first()
    )


def run_analysis(db: DBSession, started_by: str) -> AnalysisRun:
    """Full analysis pipeline with overseer orchestration.

    Steps:
      1. Collect sources for each domain.
      2. Fuse by keyword.
      3. Send batches to analyst LLM (with retry).
      4. Fall back to deterministic rules on LLM failure.
      5. Store all results.
      6. Generate executive summary.
    """
    run_id = uuid4()
    context = _ensure_context(db)
    roster = _active_roster(context)
    priority = _priority_keywords(context)

    run = AnalysisRun(
        id=run_id,
        status="running",
        started_at=datetime.now(UTC),
        started_by=started_by,
        source_coverage={},
        context_snapshot_id=context.id,
        keyword_count=0,
        high_revenue_count=0,
        near_page1_count=0,
        requires_review_count=0,
    )
    db.add(run)
    # Commit now so the UI sees a "running" run and a crash can still mark it
    # failed (a flushed-only row vanished on rollback).
    db.commit()

    try:
        coverage: dict[str, dict] = {}
        all_stored: list[AnalysisKeywordSignal] = []
        seen: set[tuple[str, str]] = set()
        analyst_used = False
        analyst_failed_domains: list[str] = []

        # ── Step 1 & 2: Collect and fuse per domain ──
        domain_fused: dict[str, dict[str, KeywordSignal]] = {}
        for domain in ANALYSIS_DOMAINS:
            brand = DOMAIN_BRANDS[domain]
            results = collect_all_sources(db, domain)
            for name, result in results.items():
                coverage[f"{name}:{domain}"] = result.coverage()
            domain_fused[domain] = fuse_sources(results, brand=brand, domain=domain)

        # ── Step 3: Analyst LLM batches ──
        for domain, signals in domain_fused.items():
            brand = DOMAIN_BRANDS[domain]
            domain_context = {}
            # GA4 is intentionally domain-level. Pass it to the Analyst as
            # context without pretending it belongs to any one keyword.
            ga4_coverage = coverage.get(f"ga4:{domain}") or {}
            if ga4_coverage.get("totals"):
                domain_context["ga4_last_7_days"] = ga4_coverage["totals"]

            # Build evidence list (excluding roster keywords)
            evidence_list: list[tuple[str, KeywordSignal, dict]] = []
            for keyword, signal in signals.items():
                if keyword in roster:
                    continue
                if (keyword, domain) in seen:
                    continue
                seen.add((keyword, domain))
                ev = _signal_to_evidence(signal)
                ev["keyword"] = keyword
                evidence_list.append((keyword, signal, ev))

            # Batch and send to analyst. Speed levers (all config-gated):
            # triage cap -> fingerprint cache lookup -> parallel batch calls.
            # Anything not answered here falls through to the deterministic
            # fallback in Step 4, exactly as a failed batch did before.
            settings = get_settings()
            analyst_model = settings.analyst_model or settings.llm_model
            selected = _triage_select(
                evidence_list, priority, settings.analyst_max_keywords_per_domain
            )
            if len(selected) < len(evidence_list):
                logger.info(
                    "Analyst triage for %s: %d of %d keywords get LLM calls (cap %d)",
                    domain, len(selected), len(evidence_list),
                    settings.analyst_max_keywords_per_domain,
                )

            cache_keys: dict[str, str] = {}
            if settings.anthropic_api_key and settings.analyst_cache_enabled:
                cache_keys = {
                    keyword.lower(): _analyst_cache_key(
                        domain=domain, brand=brand, keyword=keyword, evidence=ev,
                        is_priority=keyword in priority,
                        build_phase=context.build_phase,
                        domain_context=domain_context, model=analyst_model,
                    )
                    for keyword, _signal, ev in evidence_list
                    if keyword in selected
                }

            analyst_results: dict[str, dict] = {}
            if cache_keys:
                analyst_results.update(_analyst_cache_lookup(db, cache_keys))
                if analyst_results:
                    logger.info(
                        "Analyst cache hits for %s: %d/%d keywords",
                        domain, len(analyst_results), len(cache_keys),
                    )

            miss_evidence = [
                ev for keyword, _signal, ev in evidence_list
                if keyword in selected and keyword.lower() not in analyst_results
            ]
            batches = [
                miss_evidence[i:i + BATCH_SIZE]
                for i in range(0, len(miss_evidence), BATCH_SIZE)
            ]
            if batches and settings.anthropic_api_key:
                fresh_results, any_failed = _run_analyst_batches(
                    batches,
                    domain=domain, brand=brand, priority=priority,
                    build_phase=context.build_phase,
                    domain_context=domain_context, model=analyst_model,
                    concurrency=settings.analyst_concurrency,
                )
                if fresh_results:
                    analyst_used = True
                    analyst_results.update(fresh_results)
                    if cache_keys:
                        try:
                            _analyst_cache_store(
                                db, domain=domain,
                                items={
                                    kw: (cache_keys[kw], res)
                                    for kw, res in fresh_results.items()
                                    if kw in cache_keys
                                },
                                model=analyst_model,
                            )
                        except Exception as exc:  # cache is an optimisation, never fatal
                            db.rollback()
                            logger.warning("Analyst cache store failed for %s: %s", domain, exc)
                if any_failed and domain not in analyst_failed_domains:
                    analyst_failed_domains.append(domain)
            elif batches and domain not in analyst_failed_domains:
                analyst_failed_domains.append(domain)

            # ── Step 4 & 5: Store results ──
            for keyword, signal, _ in evidence_list:
                analyst_data = analyst_results.get(keyword)

                if analyst_data:
                    # Analyst provided the analysis
                    rev_signal = analyst_data["revenue_signal"]
                    rev_reason = analyst_data["revenue_signal_reason"]
                    confidence = analyst_data["data_confidence"]
                    review = analyst_data["requires_human_review"]
                    flags = analyst_data.get("flags", [])
                    recommendation = analyst_data.get("recommendation", "")
                    insight = analyst_data.get("insight", "")
                else:
                    # Fallback: deterministic rules
                    if keyword in priority:
                        signal.serp.setdefault("priority", True)
                    deterministic = score_signal(signal)
                    rev_signal = deterministic["revenue_signal"]
                    rev_reason = deterministic["revenue_signal_reason"]
                    confidence = deterministic["data_confidence"]
                    review = deterministic["requires_human_review"]
                    flags_str = deterministic["flags"]
                    flags = flags_str.split(",") if flags_str else []
                    recommendation = ""
                    insight = ""
                    rev_reason += " [Deterministic fallback — analyst unavailable]"

                # Priority flag injection
                if keyword in priority and "priority_keyword" not in flags:
                    flags.append("priority_keyword")

                impressions = int(signal.gsc.get("impressions") or 0)
                rank_score = _compute_rank_score(
                    rev_signal, confidence, flags, impressions,
                )

                flags_str = ",".join(flags) if flags else None

                row = AnalysisKeywordSignal(
                    id=uuid4(),
                    run_id=run_id,
                    keyword=keyword,
                    domain=domain,
                    brand=brand,
                    gsc_clicks=signal.gsc.get("clicks"),
                    gsc_impressions=signal.gsc.get("impressions"),
                    gsc_ctr=signal.gsc.get("ctr"),
                    gsc_position=signal.gsc.get("position"),
                    gsc_pages=signal.gsc.get("pages"),
                    gsc_provenance="SearchConsoleDim" if signal.gsc else None,
                    ga4_sessions=signal.ga4.get("sessions"),
                    ga4_conversions=signal.ga4.get("conversions"),
                    ga4_conversion_rate=signal.ga4.get("conversion_rate"),
                    ga4_landing_pages=signal.ga4.get("landing_pages"),
                    ga4_provenance="GA4 (7 days)" if signal.ga4 else None,
                    serp_page_type=signal.serp.get("page_type"),
                    serp_ai_overview=signal.serp.get("ai_overview"),
                    serp_our_position=signal.serp.get("our_position"),
                    serp_top_competitor=signal.serp.get("top_competitor"),
                    serp_content_gaps=signal.serp.get("content_gaps"),
                    serp_question_count=signal.serp.get("question_count"),
                    serp_provenance="SERP Drive Export" if signal.serp else None,
                    ahrefs_volume=signal.ahrefs.get("volume"),
                    ahrefs_difficulty=signal.ahrefs.get("difficulty"),
                    ahrefs_traffic_potential=signal.ahrefs.get("traffic_potential"),
                    ahrefs_trend=signal.ahrefs.get("trend"),
                    ahrefs_provenance="Ahrefs API" if signal.ahrefs else None,
                    ubersuggest_volume=signal.ubersuggest.get("volume"),
                    ubersuggest_difficulty=signal.ubersuggest.get("difficulty"),
                    ubersuggest_trend=signal.ubersuggest.get("trend"),
                    ubersuggest_provenance="Ubersuggest KBT" if signal.ubersuggest else None,
                    dataforseo_volume=signal.dataforseo.get("volume"),
                    dataforseo_difficulty=signal.dataforseo.get("difficulty"),
                    dataforseo_cpc=signal.dataforseo.get("cpc"),
                    dataforseo_trend=signal.dataforseo.get("trend"),
                    dataforseo_provenance="DataForSEO API" if signal.dataforseo else None,
                    visby_ai_visibility=signal.visby.get("ai_visibility"),
                    visby_citation_count=signal.visby.get("citation_count"),
                    visby_provenance="Visby" if signal.visby else None,
                    leads_count=signal.leads.get("leads"),
                    leads_provenance="LeadSummary" if signal.leads else None,
                    calls_count=signal.calls.get("calls"),
                    calls_provenance="CallTracking (7 days)" if signal.calls else None,
                    revenue_signal=rev_signal,
                    revenue_signal_reason=rev_reason,
                    data_confidence=confidence,
                    requires_human_review=review,
                    flags=flags_str,
                    rank_score=rank_score,
                    already_on_roster=False,
                    analyst_recommendation=recommendation or None,
                    analyst_insight=insight or None,
                )
                db.add(row)
                all_stored.append(row)

        # ── Counts ──
        high_revenue = sum(1 for r in all_stored if r.revenue_signal == "high")
        near_page1 = sum(
            1 for r in all_stored if r.flags and "near_page_1" in r.flags
        )
        needs_review = sum(1 for r in all_stored if r.requires_human_review)

        run.source_coverage = coverage
        run.keyword_count = len(all_stored)
        run.high_revenue_count = high_revenue
        run.near_page1_count = near_page1
        run.requires_review_count = needs_review

        db.commit()  # keyword signals are durable even if a later stage dies

        # ── Step 6: Executive summary ──
        summary_result = _try_run_summary(db, run, all_stored)
        if summary_result:
            run.analyst_summary = summary_result.get("summary")
            run.analyst_top_actions = summary_result.get("top_actions", [])

        db.commit()

        # ── Step 7: Doc 300 Intel Pack ──
        intel_pack_status = "unavailable"
        try:
            from app.services.analysis.intel_pack import generate_intel_pack

            intel_batch = generate_intel_pack(db, run)
            if intel_batch is not None:
                intel_pack_status = intel_batch.status
        except SoftTimeLimitExceeded:
            raise  # never swallow the Celery time limit
        except Exception:
            logger.exception("Intel Pack generation failed for run %s", run_id)

        db.commit()

        router_status = "unavailable"
        try:
            from app.services.analysis.router_decision import generate_router_decision

            router_batch = generate_router_decision(db, run_id)
            if router_batch is not None:
                router_status = router_batch.status
        except SoftTimeLimitExceeded:
            raise  # never swallow the Celery time limit
        except Exception:
            logger.exception("Router Decision generation failed for run %s", run_id)

        db.commit()

        strategist_status = "unavailable"
        try:
            from app.services.analysis.strategist import generate_strategic_directives

            strategist_batch = generate_strategic_directives(db, run_id)
            if strategist_batch is not None:
                strategist_status = strategist_batch.status
        except SoftTimeLimitExceeded:
            raise  # never swallow the Celery time limit
        except Exception:
            logger.exception("Strategist generation failed for run %s", run_id)

        db.commit()

        execution_plan_status = "unavailable"
        try:
            from app.services.analysis.execution_planner import generate_execution_plans

            execution_plan_batch = generate_execution_plans(db, run_id)
            if execution_plan_batch is not None:
                execution_plan_status = execution_plan_batch.status
        except SoftTimeLimitExceeded:
            raise  # never swallow the Celery time limit
        except Exception:
            logger.exception("Execution Plan generation failed for run %s", run_id)

        # Build run summary text
        method = "analyst" if analyst_used else "deterministic"
        fallback_note = ""
        if analyst_failed_domains:
            fallback_note = (
                f" Analyst unavailable for {', '.join(analyst_failed_domains)}"
                " — deterministic fallback used."
            )
        run.summary = (
            f"{run.keyword_count} keywords analysed ({method}), "
            f"{run.high_revenue_count} high revenue, "
            f"{run.near_page1_count} near page 1, "
            f"{run.requires_review_count} flagged for review."
            f"{fallback_note}"
            f" Intel Pack: {intel_pack_status}."
            f" Router Decision: {router_status}."
            f" Strategist: {strategist_status}."
            f" Execution Plan: {execution_plan_status}."
        )
        run.status = "completed"
        run.completed_at = datetime.now(UTC)
        db.commit()
        logger.info("Analysis run %s completed: %s", run_id, run.summary)
        return run

    except Exception as exc:
        logger.exception("Analysis run %s failed", run_id)
        db.rollback()
        run = db.query(AnalysisRun).filter_by(id=run_id).first()
        if run is not None:
            run.status = "failed"
            run.error_message = str(exc)
            run.completed_at = datetime.now(UTC)
            db.commit()
        raise
