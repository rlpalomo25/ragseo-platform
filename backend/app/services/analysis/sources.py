"""Source adapters: collect normalized data from each reporting source.

Keyword-level rows are returned for sources that carry a keyword (GSC queries,
SERP runs, Ahrefs/Ubersuggest keywords, call search queries). Sources that only
measure at domain level (GA4, lead summaries) return their totals separately so
nothing is ever attributed to a keyword by guesswork.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, UTC
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models import (
    CallTracking,
    ExternalExport,
    Ga4DailyMetric,
    LeadSummary,
    SearchConsoleDim,
    UbersuggestKeyword,
)
from app.services import ahrefs_report
from app.services.serp_report import build_report as build_serp_report
from app.services.visby_modules import MODULES, module_rows


MASTERSHIELD = "mastershield.com"
KLEANGUTTER = "kleangutter.com"

# All domains an analysis run covers. Micro-mesh belongs to the MMGG group and
# is reported under the mastershield brand family for the trade audience.
ANALYSIS_DOMAINS = (MASTERSHIELD, KLEANGUTTER, "micromeshgutterguards.com")


def normalize_keyword(value: str | None) -> str:
    """Doc 300 normalization: lowercase and trim. Nothing else is altered.

    Values longer than 200 characters are rejected as malformed: one SERP
    export folder contains a paragraph where a keyword should be, and Doc 300
    forbids inventing a shorter substitute.
    """
    if not value:
        return ""
    text = str(value).strip().lower()
    if len(text) > 200:
        return ""
    return text


@dataclass
class SourceRow:
    """One keyword row from a source."""

    keyword: str
    domain: str
    metrics: dict[str, Any]
    provenance: str


@dataclass
class SourceResult:
    """Result from one source adapter."""

    source_name: str
    status: str  # ok | empty | disabled | blocked | error
    period: str | None
    rows: list[SourceRow]
    provenance: str
    note: str
    error: str | None = None
    totals: dict[str, Any] = field(default_factory=dict)
    # Machine-readable reporting window, so sources collected on different
    # dates are never presented as if they were synchronised.
    # window_type: "range" (metrics summed/averaged over start..end) or
    # "snapshot" (point-in-time observations dated start..end).
    period_start: str | None = None
    period_end: str | None = None
    window_type: str | None = None
    collected_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def coverage(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "period": self.period,
            "period_start": self.period_start,
            "period_end": self.period_end,
            "window_type": self.window_type,
            "collected_at": self.collected_at,
            "count": len(self.rows),
            "note": self.note,
            "error": self.error,
            "totals": self.totals or None,
        }


def _iso_day(value: Any) -> str | None:
    """Return YYYY-MM-DD for a date, datetime or ISO string; None if unknown."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    if len(text) >= 10:
        try:
            return date.fromisoformat(text[:10]).isoformat()
        except ValueError:
            return None
    return None


def _day_bounds(values: list[Any]) -> tuple[str | None, str | None]:
    days = sorted(d for d in (_iso_day(v) for v in values) if d)
    return (days[0], days[-1]) if days else (None, None)


def _latest_export_id(db: DBSession, domain: str, dim_type: str) -> str | None:
    row = (
        db.query(SearchConsoleDim.export_id)
        .join(ExternalExport, ExternalExport.id == SearchConsoleDim.export_id)
        .filter(SearchConsoleDim.domain == domain, SearchConsoleDim.dim_type == dim_type)
        .order_by(ExternalExport.exported_at.desc().nullslast())
        .first()
    )
    return row[0] if row else None


def _gsc_adapter(db: DBSession, domain: str) -> SourceResult:
    """GSC query rows (28-day window, latest measured export)."""
    try:
        export_id = _latest_export_id(db, domain, "query")
        if export_id is None:
            return SourceResult(
                source_name="gsc", status="empty", period="28 days", rows=[],
                provenance="Google Search Console",
                note="No GSC query rows stored for this domain.",
            )

        dims = (
            db.query(SearchConsoleDim)
            .filter(
                SearchConsoleDim.domain == domain,
                SearchConsoleDim.dim_type == "query",
                SearchConsoleDim.export_id == export_id,
            )
            .all()
        )
        export = db.query(ExternalExport).filter(ExternalExport.id == export_id).first()
        period = "28 days"
        period_start = _iso_day(export.period_from) if export else None
        period_end = _iso_day(export.period_to) if export else None
        if export and export.period_from and export.period_to:
            period = (
                f"{export.period_from.date().isoformat()} to "
                f"{export.period_to.date().isoformat()}"
            )

        rows: list[SourceRow] = []
        for dim in dims:
            keyword = normalize_keyword(dim.key)
            if not keyword:
                continue
            rows.append(
                SourceRow(
                    keyword=keyword,
                    domain=domain,
                    metrics={
                        "clicks": dim.clicks,
                        "impressions": dim.impressions,
                        "ctr": dim.ctr,
                        "position": dim.position,
                    },
                    provenance=f"SearchConsoleDim export {str(export_id)[:8]}",
                )
            )

        if not rows:
            return SourceResult(
                source_name="gsc", status="empty", period=period, rows=[],
                provenance="Google Search Console",
                note="The latest GSC export has no query rows.",
            )
        return SourceResult(
            source_name="gsc", status="ok", period=period, rows=rows,
            provenance="Google Search Console",
            period_start=period_start, period_end=period_end, window_type="range",
            note=f"{len(rows)} measured queries (searched pages are not split per query).",
        )
    except Exception as exc:  # noqa: BLE001 - one source must never fail the run
        return SourceResult(
            source_name="gsc", status="error", period=None, rows=[],
            provenance="Google Search Console", note="GSC read failed.", error=str(exc),
        )


def _ga4_adapter(db: DBSession, domain: str) -> SourceResult:
    """GA4 domain totals (7 days). GA4 has no keyword dimension here."""
    try:
        since = date.today() - timedelta(days=7)
        sessions, key_events, days, first_day, last_day = (
            db.query(
                func.coalesce(func.sum(Ga4DailyMetric.sessions), 0),
                func.coalesce(func.sum(Ga4DailyMetric.key_events), 0),
                func.count(Ga4DailyMetric.id),
                func.min(Ga4DailyMetric.day),
                func.max(Ga4DailyMetric.day),
            )
            .filter(Ga4DailyMetric.domain == domain, Ga4DailyMetric.day >= since)
            .one()
        )
        if not days:
            return SourceResult(
                source_name="ga4", status="empty", period="7 days", rows=[],
                provenance="Google Analytics 4",
                note="No GA4 daily rows in the last 7 days.",
            )
        return SourceResult(
            source_name="ga4", status="ok", period=f"last 7 days (from {since.isoformat()})",
            rows=[], provenance="Google Analytics 4",
            period_start=_iso_day(first_day), period_end=_iso_day(last_day), window_type="range",
            note=(
                f"{days} daily rows; {sessions} sessions, {key_events} key events. "
                "GA4 is domain-level here, so it is never attributed to a keyword."
            ),
            totals={"sessions": int(sessions), "key_events": int(key_events), "days": int(days)},
        )
    except Exception as exc:  # noqa: BLE001
        return SourceResult(
            source_name="ga4", status="error", period=None, rows=[], provenance="Google Analytics 4",
            note="GA4 read failed.", error=str(exc),
        )


def _serp_adapter(db: DBSession, domain: str) -> SourceResult:
    """SERP market runs from the Drive export (keyword-level)."""
    try:
        report = build_serp_report()
        runs = (report or {}).get("runs") or []
        if not runs:
            return SourceResult(
                source_name="serp", status="empty", period="Drive exports", rows=[],
                provenance="SERP Drive Reports", note="No SERP runs found in the Drive folder.",
            )

        rows: list[SourceRow] = []
        for run in runs:
            keyword = normalize_keyword(run.get("keyword"))
            if not keyword:
                continue
            page_type = (run.get("page_type") or {}).get("primary_type")
            ai = run.get("ai_overview") or {}
            gaps = run.get("content_gaps") or []
            questions = run.get("related_questions") or []

            our_position = None
            for tracked in run.get("tracked_positions") or []:
                if tracked.get("domain") == domain and tracked.get("found"):
                    our_position = tracked.get("position")
                    break

            top_urls = run.get("top_urls") or []
            top_domain = None
            for entry in top_urls:
                entry_domain = entry.get("domain")
                if entry_domain and entry_domain != domain:
                    top_domain = entry_domain
                    break

            rows.append(
                SourceRow(
                    keyword=keyword,
                    domain=domain,
                    metrics={
                        "page_type": page_type,
                        "ai_overview": bool(ai.get("present")),
                        "ai_cited": any(
                            c.get("domain") == domain
                            for c in (ai.get("citations") or [])
                        ),
                        "our_position": our_position,
                        "top_competitor": top_domain,
                        "content_gaps": [str(g)[:300] for g in gaps[:5]],
                        "gap_count": len(gaps),
                        "question_count": len(questions),
                        "analysis_date": run.get("analysis_date"),
                    },
                    provenance=f"SERP run {run.get('run_id')}",
                )
            )

        serp_start, serp_end = _day_bounds([r.metrics.get("analysis_date") for r in rows])
        return SourceResult(
            source_name="serp", status="ok", period="Drive exports", rows=rows,
            provenance="SERP Drive Reports",
            period_start=serp_start, period_end=serp_end, window_type="snapshot",
            note=(
                f"{len(rows)} analysed SERP runs. Market data, not tied to one domain. "
                "Malformed runs whose keyword is actually a paragraph are skipped."
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return SourceResult(
            source_name="serp", status="error", period=None, rows=[],
            provenance="SERP Drive Reports", note="SERP read failed.", error=str(exc),
        )


def _ahrefs_adapter(db: DBSession, domain: str) -> SourceResult:
    """Ahrefs keyword metrics via the live report (paid key required)."""
    settings = get_settings()
    if not settings.source_enabled("ahrefs"):
        return SourceResult(
            source_name="ahrefs", status="disabled", period=None, rows=[],
            provenance="Ahrefs", note="Ahrefs is disabled by the kill switch.",
        )
    if not settings.ahrefs_api_key:
        return SourceResult(
            source_name="ahrefs", status="disabled", period=None, rows=[],
            provenance="Ahrefs", note="No Ahrefs API key configured.",
        )

    try:
        report = ahrefs_report.build_report()
    except ahrefs_report.AhrefsAuthError as exc:
        return SourceResult(
            source_name="ahrefs", status="blocked", period=None, rows=[],
            provenance="Ahrefs",
            note="Ahrefs rejected the API key (paid plan required).",
            error=str(exc),
        )
    except Exception as exc:  # noqa: BLE001
        return SourceResult(
            source_name="ahrefs", status="error", period=None, rows=[],
            provenance="Ahrefs", note="Ahrefs read failed.", error=str(exc),
        )

    runs = (report or {}).get("runs") or []
    if not runs:
        return SourceResult(
            source_name="ahrefs", status="empty", period="Live API", rows=[],
            provenance="Ahrefs", note="Ahrefs returned no keyword rows.",
        )

    target_domains = {domain, "micromeshgutterguards.com"} if domain == MASTERSHIELD else {domain}
    rows: list[SourceRow] = []
    for run in runs:
        keyword = normalize_keyword(run.get("keyword"))
        if not keyword:
            continue
        sources = run.get("sources") or []
        if sources and not any(
            target_domains & {s.split(":", 1)[1]} for s in sources if s.startswith("domain:")
        ):
            # Keep market keywords too, but only when they explicitly target us.
            if not any(s in {"drive", "serp"} for s in sources):
                continue
        metrics = run.get("metrics") or {}
        if metrics.get("volume") is None and metrics.get("difficulty") is None:
            continue
        rows.append(
            SourceRow(
                keyword=keyword,
                domain=domain,
                metrics={
                    "volume": metrics.get("volume"),
                    "difficulty": metrics.get("difficulty"),
                    "traffic_potential": metrics.get("traffic"),
                    "best_position": metrics.get("best_position"),
                },
                provenance="Ahrefs API",
            )
        )

    if not rows:
        return SourceResult(
            source_name="ahrefs", status="empty", period="Live API", rows=[],
            provenance="Ahrefs", note="No keyword estimates target this domain.",
        )
    return SourceResult(
        source_name="ahrefs", status="ok", period="Live API", rows=rows,
        provenance="Ahrefs",
        period_start=date.today().isoformat(), period_end=date.today().isoformat(),
        window_type="snapshot", note=f"{len(rows)} keyword estimates from Ahrefs.",
    )


def _ubersuggest_adapter(db: DBSession, domain: str) -> SourceResult:
    """Ubersuggest keyword estimates stored in the KBT table."""
    try:
        latest = (
            db.query(func.max(UbersuggestKeyword.observed_at))
            .filter(UbersuggestKeyword.domain == domain)
            .scalar()
        )
        if latest is None:
            return SourceResult(
                source_name="ubersuggest", status="empty", period="KBT snapshots", rows=[],
                provenance="Ubersuggest", note="No Ubersuggest keyword rows for this domain.",
            )
        items = (
            db.query(UbersuggestKeyword)
            .filter(
                UbersuggestKeyword.domain == domain,
                UbersuggestKeyword.observed_at >= latest - timedelta(days=30),
            )
            .all()
        )
        rows: list[SourceRow] = []
        for item in items:
            keyword = normalize_keyword(item.keyword)
            if not keyword:
                continue
            rows.append(
                SourceRow(
                    keyword=keyword, domain=domain,
                    metrics={"volume": item.volume, "difficulty": item.difficulty},
                    provenance="Ubersuggest KBT",
                )
            )
        return SourceResult(
            source_name="ubersuggest", status="ok", period="Latest KBT snapshot", rows=rows,
            provenance="Ubersuggest",
            period_start=_iso_day(latest - timedelta(days=30)), period_end=_iso_day(latest),
            window_type="snapshot", note=f"{len(rows)} estimated keywords.",
        )
    except Exception as exc:  # noqa: BLE001
        return SourceResult(
            source_name="ubersuggest", status="error", period=None, rows=[],
            provenance="Ubersuggest", note="Ubersuggest read failed.", error=str(exc),
        )


def _dataforseo_adapter(db: DBSession, domain: str) -> SourceResult:
    """DataForSEO keyword estimates from the newest stored snapshot.

    Reads the database only; it never calls (or pays for) the API. Keywords
    are kept when the domain ranks for them, or when they were listed
    explicitly in DATAFORSEO_KEYWORDS (market keywords with no ranking yet).
    """
    from app.services import dataforseo_report

    try:
        snapshot = dataforseo_report.latest_snapshot(db)
        if snapshot is None:
            settings = get_settings()
            status = "empty" if settings.source_enabled("dataforseo") else "disabled"
            return SourceResult(
                source_name="dataforseo", status=status, period=None, rows=[],
                provenance="DataForSEO",
                note="No DataForSEO snapshot stored yet." if status == "empty"
                else "DataForSEO is disabled by the kill switch.",
            )
        report = snapshot.report or {}
        target_domains = (
            {domain, "micromeshgutterguards.com"} if domain == MASTERSHIELD else {domain}
        )
        rows: list[SourceRow] = []
        for item in report.get("keywords") or []:
            keyword = normalize_keyword(item.get("keyword"))
            if not keyword:
                continue
            positions = [
                p for p in item.get("positions") or [] if p.get("domain") in target_domains
            ]
            if not positions and "explicit" not in (item.get("sources") or []):
                continue
            if item.get("volume") is None and item.get("difficulty") is None:
                continue
            ranked = [p["position"] for p in positions if p.get("position") is not None]
            rows.append(
                SourceRow(
                    keyword=keyword,
                    domain=domain,
                    metrics={
                        "volume": item.get("volume"),
                        "difficulty": item.get("difficulty"),
                        "cpc": item.get("cpc"),
                        "competition": item.get("competition"),
                        "competition_level": item.get("competition_level"),
                        "trend": item.get("trend"),
                        "best_position": min(ranked) if ranked else None,
                        "estimated_traffic": sum(
                            p.get("estimated_traffic") or 0 for p in positions
                        ) if positions else None,
                    },
                    provenance="DataForSEO API",
                )
            )
        collected = _iso_day(snapshot.collected_at)
        common = dict(
            source_name="dataforseo", provenance="DataForSEO",
            period="12-month average volume",
            period_start=report.get("period_start") or collected,
            period_end=report.get("period_end") or collected,
            window_type=report.get("window_type") or "snapshot",
            collected_at=(
                snapshot.collected_at.isoformat() if snapshot.collected_at else datetime.now(UTC).isoformat()
            ),
        )
        if not rows:
            return SourceResult(
                status="empty", rows=[], note="No DataForSEO keywords target this domain.", **common
            )
        return SourceResult(
            status="ok", rows=rows,
            note=f"{len(rows)} keyword estimates from DataForSEO (pulled {collected}).", **common
        )
    except Exception as exc:  # noqa: BLE001
        return SourceResult(
            source_name="dataforseo", status="error", period=None, rows=[],
            provenance="DataForSEO", note="DataForSEO read failed.", error=str(exc),
        )


def _visby_adapter(db: DBSession, domain: str) -> SourceResult:
    """Visby AI-visibility module rows (keyed by topic/insight)."""
    try:
        rows: list[SourceRow] = []
        observed: list[Any] = []
        for module in MODULES:
            for item in module_rows(db, module=module, domain=domain, limit=100):
                observed.append(item.get("data_as_of") or item.get("observed_at"))
                keyword = normalize_keyword(
                    item.get("keyword") or item.get("topic") or item.get("insight")
                )
                if not keyword:
                    continue
                rows.append(
                    SourceRow(
                        keyword=keyword, domain=domain,
                        metrics={"module": module},
                        provenance=f"Visby {module}",
                    )
                )
        if not rows:
            return SourceResult(
                source_name="visby", status="empty", period="Visby snapshots", rows=[],
                provenance="Visby", note="No Visby module rows for this domain.",
            )
        visby_start, visby_end = _day_bounds(observed)
        return SourceResult(
            source_name="visby", status="ok", period="Visby snapshots", rows=rows,
            provenance="Visby",
            period_start=visby_start, period_end=visby_end, window_type="snapshot", note=f"{len(rows)} AI-visibility rows.",
        )
    except Exception as exc:  # noqa: BLE001
        return SourceResult(
            source_name="visby", status="error", period=None, rows=[],
            provenance="Visby", note="Visby read failed.", error=str(exc),
        )


def _leads_adapter(db: DBSession, domain: str) -> SourceResult:
    """Lead summaries (domain-level weekly totals; no keyword column exists)."""
    try:
        since = date.today() - timedelta(days=7)
        forms, calls, weeks = (
            db.query(
                func.coalesce(func.sum(LeadSummary.form_fills), 0),
                func.coalesce(func.sum(LeadSummary.vapi_calls), 0),
                func.count(LeadSummary.id),
            )
            .filter(LeadSummary.domain == domain)
            .filter((LeadSummary.week_end.is_(None)) | (LeadSummary.week_end >= since))
            .one()
        )
        if not weeks:
            return SourceResult(
                source_name="leads", status="empty", period="7 days", rows=[],
                provenance="Lead Summaries", note="No lead summary rows in the last 7 days.",
            )
        return SourceResult(
            source_name="leads", status="ok", period="7 days", rows=[],
            provenance="Lead Summaries",
            period_start=since.isoformat(), period_end=date.today().isoformat(), window_type="range",
            note=(
                f"{weeks} weekly summaries; {forms} form fills, {calls} calls. "
                "Domain-level only, so leads are not attributed to keywords."
            ),
            totals={"form_fills": int(forms), "vapi_calls": int(calls), "weeks": int(weeks)},
        )
    except Exception as exc:  # noqa: BLE001
        return SourceResult(
            source_name="leads", status="error", period=None, rows=[],
            provenance="Lead Summaries", note="Lead read failed.", error=str(exc),
        )


def _calls_adapter(db: DBSession, domain: str) -> SourceResult:
    """Call tracking rows, attributed only when a search query is recorded."""
    try:
        since = date.today() - timedelta(days=7)
        calls = (
            db.query(CallTracking)
            .filter(CallTracking.domain == domain)
            .filter((CallTracking.call_date.is_(None)) | (CallTracking.call_date >= since))
            .all()
        )
        if not calls:
            return SourceResult(
                source_name="calls", status="empty", period="7 days", rows=[],
                provenance="Call Tracking", note="No tracked calls in the last 7 days.",
            )
        by_keyword: dict[str, int] = {}
        unattributed = 0
        for call in calls:
            keyword = normalize_keyword(call.search_query)
            if not keyword:
                unattributed += 1
                continue
            by_keyword[keyword] = by_keyword.get(keyword, 0) + 1
        rows = [
            SourceRow(keyword=kw, domain=domain, metrics={"calls": n}, provenance="CallTracking (7 days)")
            for kw, n in by_keyword.items()
        ]
        note = f"{len(calls)} calls; {len(rows)} attributed to a search query"
        if unattributed:
            note += f", {unattributed} without one"
        return SourceResult(
            source_name="calls", status="ok", period="7 days", rows=rows,
            provenance="Call Tracking", note=note,
            period_start=since.isoformat(), period_end=date.today().isoformat(), window_type="range",
        )
    except Exception as exc:  # noqa: BLE001
        return SourceResult(
            source_name="calls", status="error", period=None, rows=[],
            provenance="Call Tracking", note="Call read failed.", error=str(exc),
        )


def collect_all_sources(db: DBSession, domain: str) -> dict[str, SourceResult]:
    """Collect data from every reporting source for one domain."""
    return {
        "gsc": _gsc_adapter(db, domain),
        "ga4": _ga4_adapter(db, domain),
        "serp": _serp_adapter(db, domain),
        "ahrefs": _ahrefs_adapter(db, domain),
        "ubersuggest": _ubersuggest_adapter(db, domain),
        "dataforseo": _dataforseo_adapter(db, domain),
        "visby": _visby_adapter(db, domain),
        "leads": _leads_adapter(db, domain),
        "calls": _calls_adapter(db, domain),
    }
