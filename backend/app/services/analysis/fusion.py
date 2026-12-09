"""Keyword fusion: combine signals from all sources by keyword and brand."""

from dataclasses import dataclass, field
from typing import Any

from app.services.analysis.sources import SourceResult, SourceRow, normalize_keyword


@dataclass
class KeywordSignal:
    """Combined signal for one keyword across all sources."""

    keyword: str  # normalized: lowercase, trimmed
    domain: str
    brand: str

    # Per-source metrics (None if source didn't provide)
    gsc: dict[str, Any] = field(default_factory=dict)
    ga4: dict[str, Any] = field(default_factory=dict)
    serp: dict[str, Any] = field(default_factory=dict)
    ahrefs: dict[str, Any] = field(default_factory=dict)
    ubersuggest: dict[str, Any] = field(default_factory=dict)
    dataforseo: dict[str, Any] = field(default_factory=dict)
    visby: dict[str, Any] = field(default_factory=dict)
    leads: dict[str, Any] = field(default_factory=dict)
    calls: dict[str, Any] = field(default_factory=dict)

    # Source availability
    sources_present: set[str] = field(default_factory=set)  # which sources contributed

    def merge_row(self, source_name: str, row: SourceRow) -> None:
        """Merge data from a source row into this signal."""
        if source_name == "gsc":
            self.gsc = row.metrics
            self.sources_present.add("gsc")
        elif source_name == "ga4":
            self.ga4 = row.metrics
            self.sources_present.add("ga4")
        elif source_name == "serp":
            self.serp = row.metrics
            self.sources_present.add("serp")
        elif source_name == "ahrefs":
            self.ahrefs = row.metrics
            self.sources_present.add("ahrefs")
        elif source_name == "ubersuggest":
            self.ubersuggest = row.metrics
            self.sources_present.add("ubersuggest")
        elif source_name == "dataforseo":
            self.dataforseo = row.metrics
            self.sources_present.add("dataforseo")
        elif source_name == "visby":
            self.visby = row.metrics
            self.sources_present.add("visby")
        elif source_name == "leads":
            self.leads = row.metrics
            self.sources_present.add("leads")
        elif source_name == "calls":
            self.calls = row.metrics
            self.sources_present.add("calls")


def fuse_sources(
    source_results: dict[str, SourceResult],
    brand: str,
    domain: str,
) -> dict[str, KeywordSignal]:
    """
    Combine signals from all sources by keyword.

    Args:
        source_results: dict mapping source name to SourceResult
        brand: brand key (e.g., "mastershield")
        domain: domain (e.g., "mastershield.com")

    Returns:
        dict mapping normalized keyword to KeywordSignal
    """
    signals: dict[str, KeywordSignal] = {}

    for source_name, result in source_results.items():
        # Skip sources that didn't collect data
        if result.status not in ("ok",):
            continue

        for row in result.rows:
            # Normalize the keyword
            normalized_kw = normalize_keyword(row.keyword)
            if not normalized_kw:
                continue

            # Create or retrieve the signal for this keyword
            if normalized_kw not in signals:
                signals[normalized_kw] = KeywordSignal(
                    keyword=normalized_kw,
                    domain=domain,
                    brand=brand,
                )

            # Merge this source's data into the signal
            signals[normalized_kw].merge_row(source_name, row)

    return signals


def link_ga4_to_gsc(signals: dict[str, KeywordSignal]) -> None:
    """
    Post-processing: link GA4 conversions to GSC queries via landing pages.

    For each signal:
    - If it has GA4 landing_page data, try to find a matching GSC query
    - Annotate the GSC query with the GA4 conversion data
    """
    # For now, this is a placeholder. In a full implementation, we would:
    # 1. For each signal with GA4 data (landing_page metric)
    # 2. Find signals with GSC data (gsc_pages metric)
    # 3. If a landing page URL matches a GSC query's pages, link the conversion data

    # This requires URL matching logic and may be deferred to Phase B
    # For Phase A, GA4 and GSC signals are separate but can be found together
    # by the scoring rules.
    pass
