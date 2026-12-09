"""Shared aggregate metrics for analysis runs."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def weighted_avg_position(signals: Iterable[Any]) -> tuple[float | None, int]:
    """Return the impressions-weighted GSC position across tracked keywords.

    GSC reports average position weighted by impressions, so a keyword seen
    10,000 times counts more than one seen twice. Keywords without both a
    position and positive impressions are left out. Returns the rounded
    average (or ``None`` when nothing qualifies) and the keyword count used.
    """
    weighted_sum = 0.0
    weight_total = 0.0
    count = 0
    for kw in signals:
        position = kw.gsc_position
        impressions = kw.gsc_impressions
        if position is None or impressions is None or impressions <= 0:
            continue
        weighted_sum += position * impressions
        weight_total += impressions
        count += 1
    if not weight_total:
        return None, 0
    return round(weighted_sum / weight_total, 1), count


PERIOD_FIELDS = ("period", "period_start", "period_end", "window_type", "collected_at")


def coverage_period(coverage: dict[str, Any] | None) -> dict[str, Any] | None:
    """Return the reporting-period fields from one source coverage entry."""
    if not coverage:
        return None
    return {key: coverage.get(key) for key in PERIOD_FIELDS}


def source_periods(source_coverage: dict[str, Any] | None) -> dict[str, Any]:
    """Summarise each source's reporting period across domains for a run.

    Returns ``{"sources": {name: [{domain, status, period, ...}]},
    "aligned": bool | None, "undated": [names]}``. ``aligned`` is True only
    when every source with data and known dates covers the same start/end
    days, False when they differ, and None when fewer than two are dated.
    """
    sources: dict[str, list[dict[str, Any]]] = {}
    windows: set[tuple[str, str]] = set()
    dated: set[str] = set()
    undated: set[str] = set()
    for key, coverage in (source_coverage or {}).items():
        name, _, domain = key.partition(":")
        entry = {"domain": domain, "status": (coverage or {}).get("status", "empty")}
        entry.update(coverage_period(coverage) or {})
        sources.setdefault(name, []).append(entry)
        if entry["status"] != "ok":
            continue
        if entry.get("period_start") and entry.get("period_end"):
            windows.add((entry["period_start"], entry["period_end"]))
            dated.add(name)
        else:
            undated.add(name)
    for entries in sources.values():
        entries.sort(key=lambda e: e["domain"])
    aligned = None if len(dated) < 2 else len(windows) == 1
    return {"sources": sources, "aligned": aligned, "undated": sorted(undated - dated)}
