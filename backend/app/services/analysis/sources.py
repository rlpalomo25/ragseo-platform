"""Source adapters: collect normalized data from each reporting source."""

from dataclasses import dataclass
from datetime import datetime, timedelta, UTC
from typing import Any

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models import (
    CallTracking,
    KeywordEstimate,
    LeadSummary,
    SearchConsoleDim,
    Ga4DailyMetric,
    UbersuggestKeyword,
)
from app.services import ahrefs_report
from app.services.ga4_report import get_ga4_report
from app.services.gsc_report import get_gsc_report, GscReportUnavailable
from app.services.serp_report import build_report as build_serp_report
from app.services.visby_modules import module_rows


@dataclass
class SourceRow:
    """One row of data from a source: a keyword with metrics from that source."""

    keyword: str
    domain: str
    metrics: dict[str, Any]  # source-specific metrics
    provenance: str  # human-readable source identifier


@dataclass
class SourceResult:
    """Result from one source adapter."""

    source_name: str  # "gsc", "ga4", "serp", "ahrefs", "ubersuggest", "visby", "leads", "calls"
    status: str  # "ok", "empty", "disabled", "blocked", "error"
    period: str | None  # e.g., "28 days", "7 days", "Drive exports"
    rows: list[SourceRow]  # all keywords and their metrics
    provenance: str  # source identifier
    note: str  # human-readable explanation
    error: str | None = None  # if status == "error"


def _gsc_adapter(db: DBSession, domain: str) -> SourceResult:
    """Collect GSC data: 28-day window, query × page dimensions."""
    try:
        # get_gsc_report handles caching and 28-day default window
        gsc_data = get_gsc_report(db, domain=domain, range_key="28d")
        if not gsc_data or not gsc_data.get("queries"):
            return SourceResult(
                source_name="gsc",
                status="empty",
                period="28 days",
                rows=[],
                provenance="Google Search Console",
                note="No data for this domain in the last 28 days.",
            )

        rows = []
        for query in gsc_data.get("queries", []):
            keyword = query.get("query", "").strip().lower()
            if not keyword:
                continue

            # GSC query object has clicks, impressions, ctr, position, pages
            pages = query.get("pages", [])
            page_list = [p.get("page", "") for p in pages if p.get("page")]

            row = SourceRow(
                keyword=keyword,
                domain=domain,
                metrics={
                    "clicks": query.get("clicks"),
                    "impressions": query.get("impressions"),
                    "ctr": query.get("ctr"),
                    "position": query.get("position"),
                    "pages": page_list,
                },
                provenance="SearchConsoleDim (28 days)",
            )
            rows.append(row)

        return SourceResult(
            source_name="gsc",
            status="ok",
            period="28 days",
            rows=rows,
            provenance="Google Search Console",
            note=f"{len(rows)} unique queries",
        )
    except GscReportUnavailable as e:
        return SourceResult(
            source_name="gsc",
            status="error",
            period=None,
            rows=[],
            provenance="Google Search Console",
            note="Failed to retrieve GSC data.",
            error=str(e),
        )
    except Exception as e:
        return SourceResult(
            source_name="gsc",
            status="error",
            period=None,
            rows=[],
            provenance="Google Search Console",
            note="Unexpected error retrieving GSC data.",
            error=str(e),
        )


def _ga4_adapter(db: DBSession, domain: str) -> SourceResult:
    """Collect GA4 data: 7-day window, landing page + conversions."""
    try:
        ga4_data = get_ga4_report(db, domain=domain, range_key="7d")
        if not ga4_data or not ga4_data.get("landing_pages"):
            return SourceResult(
                source_name="ga4",
                status="empty",
                period="7 days",
                rows=[],
                provenance="Google Analytics 4",
                note="No landing page data in the last 7 days.",
            )

        rows = []
        for landing_page_obj in ga4_data.get("landing_pages", []):
            page = landing_page_obj.get("page", "").strip()
            if not page:
                continue

            # Extract keywords from the landing page or use the page itself as a keyword proxy
            # For now, we'll use the page URL as a keyword for grouping with GSC
            keyword = page.lower()

            row = SourceRow(
                keyword=keyword,
                domain=domain,
                metrics={
                    "sessions": landing_page_obj.get("sessions"),
                    "conversions": landing_page_obj.get("conversions"),
                    "conversion_rate": landing_page_obj.get("conversion_rate"),
                    "landing_page": page,
                },
                provenance="GA4 (7 days)",
            )
            rows.append(row)

        return SourceResult(
            source_name="ga4",
            status="ok",
            period="7 days",
            rows=rows,
            provenance="Google Analytics 4",
            note=f"{len(rows)} landing pages with traffic",
        )
    except Exception as e:
        return SourceResult(
            source_name="ga4",
            status="error",
            period=None,
            rows=[],
            provenance="Google Analytics 4",
            note="Failed to retrieve GA4 data.",
            error=str(e),
        )


def _serp_adapter(db: DBSession, domain: str) -> SourceResult:
    """Collect SERP data: Drive-backed keyword SERP exports."""
    try:
        serp_data = build_serp_report()
        if not serp_data or not serp_data.get("keywords"):
            return SourceResult(
                source_name="serp",
                status="empty",
                period="Drive exports",
                rows=[],
                provenance="SERP Drive Reports",
                note="No SERP data found in the Drive folder.",
            )

        rows = []
        for keyword_obj in serp_data.get("keywords", []):
            keyword = keyword_obj.get("keyword", "").strip().lower()
            # Filter by domain if present in the keyword data
            if keyword_obj.get("domain") and keyword_obj.get("domain") != domain:
                continue
            if not keyword:
                continue

            row = SourceRow(
                keyword=keyword,
                domain=domain,
                metrics={
                    "page_type": keyword_obj.get("page_type"),
                    "ai_overview": keyword_obj.get("ai_overview", False),
                    "our_position": keyword_obj.get("our_position"),
                    "top_competitor": keyword_obj.get("top_competitor"),
                    "content_gaps": keyword_obj.get("content_gaps", []),
                    "question_count": keyword_obj.get("question_count"),
                },
                provenance="SERP Drive Export",
            )
            rows.append(row)

        return SourceResult(
            source_name="serp",
            status="ok",
            period="Drive exports",
            rows=rows,
            provenance="SERP Drive Reports",
            note=f"{len(rows)} keywords from SERP exports",
        )
    except Exception as e:
        return SourceResult(
            source_name="serp",
            status="error",
            period=None,
            rows=[],
            provenance="SERP Drive Reports",
            note="Failed to retrieve SERP data.",
            error=str(e),
        )


def _ahrefs_adapter(db: DBSession, domain: str) -> SourceResult:
    """Collect Ahrefs data: live API report (blocked on paid key)."""
    settings = get_settings()
    if not settings.source_enabled("ahrefs"):
        return SourceResult(
            source_name="ahrefs",
            status="disabled",
            period=None,
            rows=[],
            provenance="Ahrefs",
            note="Ahrefs reporting is disabled in settings.",
        )

    if not settings.ahrefs_api_key or settings.ahrefs_api_key.startswith("free-"):
        return SourceResult(
            source_name="ahrefs",
            status="blocked",
            period=None,
            rows=[],
            provenance="Ahrefs",
            note="Ahrefs API requires a paid account. Free-tier keys are not supported.",
        )

    try:
        ahrefs_data = ahrefs_report.build_report()
        if not ahrefs_data or not ahrefs_data.get("keywords"):
            return SourceResult(
                source_name="ahrefs",
                status="empty",
                period="Real-time",
                rows=[],
                provenance="Ahrefs",
                note="No keyword data found from Ahrefs.",
            )

        rows = []
        for keyword_obj in ahrefs_data.get("keywords", []):
            keyword = keyword_obj.get("keyword", "").strip().lower()
            if not keyword:
                continue

            row = SourceRow(
                keyword=keyword,
                domain=domain,
                metrics={
                    "volume": keyword_obj.get("volume"),
                    "difficulty": keyword_obj.get("difficulty"),
                    "traffic_potential": keyword_obj.get("traffic_potential"),
                    "trend": keyword_obj.get("trend"),
                },
                provenance="Ahrefs API",
            )
            rows.append(row)

        return SourceResult(
            source_name="ahrefs",
            status="ok",
            period="Real-time",
            rows=rows,
            provenance="Ahrefs",
            note=f"{len(rows)} keywords from Ahrefs",
        )
    except Exception as e:
        return SourceResult(
            source_name="ahrefs",
            status="error",
            period=None,
            rows=[],
            provenance="Ahrefs",
            note="Failed to retrieve Ahrefs data.",
            error=str(e),
        )


def _ubersuggest_adapter(db: DBSession, domain: str) -> SourceResult:
    """Collect Ubersuggest data: keyword estimates from the KBT table."""
    try:
        rows_found = db.query(UbersuggestKeyword).filter_by(domain=domain).all()
        if not rows_found:
            return SourceResult(
                source_name="ubersuggest",
                status="empty",
                period="KBT snapshots",
                rows=[],
                provenance="Ubersuggest",
                note="No keyword data in the Ubersuggest table for this domain.",
            )

        rows = []
        for kw_obj in rows_found:
            keyword = (kw_obj.keyword or "").strip().lower()
            if not keyword:
                continue

            row = SourceRow(
                keyword=keyword,
                domain=domain,
                metrics={
                    "volume": kw_obj.search_volume,
                    "difficulty": kw_obj.seo_difficulty,
                    "trend": kw_obj.trend,
                },
                provenance="Ubersuggest KBT",
            )
            rows.append(row)

        return SourceResult(
            source_name="ubersuggest",
            status="ok",
            period="KBT snapshots",
            rows=rows,
            provenance="Ubersuggest",
            note=f"{len(rows)} keywords from Ubersuggest",
        )
    except Exception as e:
        return SourceResult(
            source_name="ubersuggest",
            status="error",
            period=None,
            rows=[],
            provenance="Ubersuggest",
            note="Failed to retrieve Ubersuggest data.",
            error=str(e),
        )


def _visby_adapter(db: DBSession, domain: str) -> SourceResult:
    """Collect Visby data: AI visibility and citations from module tables."""
    try:
        # Get all modules for this domain
        rows = []
        from app.services.visby_modules import MODULES

        for module_name in MODULES:
            try:
                module_rows_data = module_rows(db, module=module_name, domain=domain, limit=100)
                for row_obj in module_rows_data:
                    # Visby modules have insight/topic/keyword fields
                    keyword = (row_obj.get("insight") or row_obj.get("topic") or row_obj.get("keyword", "")).strip().lower()
                    if not keyword:
                        continue

                    row = SourceRow(
                        keyword=keyword,
                        domain=domain,
                        metrics={
                            "module": module_name,
                            "ai_visibility": row_obj.get("ai_visibility"),
                            "citation_count": row_obj.get("citation_count"),
                        },
                        provenance="Visby Module",
                    )
                    rows.append(row)
            except Exception:
                # Skip individual modules that fail
                pass

        if not rows:
            return SourceResult(
                source_name="visby",
                status="empty",
                period="Visby snapshots",
                rows=[],
                provenance="Visby",
                note="No Visby module data for this domain.",
            )

        return SourceResult(
            source_name="visby",
            status="ok",
            period="Visby snapshots",
            rows=rows,
            provenance="Visby",
            note=f"{len(rows)} topics from Visby",
        )
    except Exception as e:
        return SourceResult(
            source_name="visby",
            status="error",
            period=None,
            rows=[],
            provenance="Visby",
            note="Failed to retrieve Visby data.",
            error=str(e),
        )


def _leads_adapter(db: DBSession, domain: str) -> SourceResult:
    """Collect lead data: last 7 days."""
    try:
        cutoff = datetime.now(UTC) - timedelta(days=7)
        leads = db.query(LeadSummary).filter(
            LeadSummary.domain == domain,
            LeadSummary.observed_at >= cutoff,
        ).all()

        if not leads:
            return SourceResult(
                source_name="leads",
                status="empty",
                period="7 days",
                rows=[],
                provenance="Lead Summaries",
                note="No leads in the last 7 days.",
            )

        # Group leads by keyword if available
        rows = []
        for lead in leads:
            keyword = (lead.keyword or "").strip().lower()
            if not keyword:
                continue

            row = SourceRow(
                keyword=keyword,
                domain=domain,
                metrics={"leads": 1},  # one lead per row
                provenance="LeadSummary (7 days)",
            )
            rows.append(row)

        return SourceResult(
            source_name="leads",
            status="ok",
            period="7 days",
            rows=rows,
            provenance="Lead Summaries",
            note=f"{len(leads)} leads from the last 7 days",
        )
    except Exception as e:
        return SourceResult(
            source_name="leads",
            status="error",
            period=None,
            rows=[],
            provenance="Lead Summaries",
            note="Failed to retrieve lead data.",
            error=str(e),
        )


def _calls_adapter(db: DBSession, domain: str) -> SourceResult:
    """Collect call data: last 7 days."""
    try:
        cutoff = datetime.now(UTC) - timedelta(days=7)
        calls = db.query(CallTracking).filter(
            CallTracking.domain == domain,
            CallTracking.call_date >= cutoff,
        ).all()

        if not calls:
            return SourceResult(
                source_name="calls",
                status="empty",
                period="7 days",
                rows=[],
                provenance="Call Tracking",
                note="No calls in the last 7 days.",
            )

        # Group calls by keyword if available
        rows = []
        for call in calls:
            keyword = (call.keyword or "").strip().lower()
            if not keyword:
                continue

            row = SourceRow(
                keyword=keyword,
                domain=domain,
                metrics={"calls": 1},
                provenance="CallTracking (7 days)",
            )
            rows.append(row)

        return SourceResult(
            source_name="calls",
            status="ok",
            period="7 days",
            rows=rows,
            provenance="Call Tracking",
            note=f"{len(calls)} calls from the last 7 days",
        )
    except Exception as e:
        return SourceResult(
            source_name="calls",
            status="error",
            period=None,
            rows=[],
            provenance="Call Tracking",
            note="Failed to retrieve call data.",
            error=str(e),
        )


def collect_all_sources(db: DBSession, domain: str) -> dict[str, SourceResult]:
    """Collect data from all seven sources for a given domain."""
    return {
        "gsc": _gsc_adapter(db, domain),
        "ga4": _ga4_adapter(db, domain),
        "serp": _serp_adapter(db, domain),
        "ahrefs": _ahrefs_adapter(db, domain),
        "ubersuggest": _ubersuggest_adapter(db, domain),
        "visby": _visby_adapter(db, domain),
        "leads": _leads_adapter(db, domain),
        "calls": _calls_adapter(db, domain),
    }
