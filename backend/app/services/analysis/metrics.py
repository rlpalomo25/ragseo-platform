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
