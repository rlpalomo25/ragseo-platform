"""DataForSEO keyword report: replaces the Ubersuggest placeholder.

A refresh (admin-only, the only step that spends money) pulls:

* ranked keywords for each domain in ``DATAFORSEO_DOMAINS`` (DataForSEO Labs
  ``ranked_keywords``), with the domain's position, URL and estimated traffic;
* keyword metrics for ``DATAFORSEO_KEYWORDS`` not already covered
  (DataForSEO Labs ``keyword_overview``).

Both return Google Ads search volume (12-month average) with monthly history,
CPC, competition and keyword difficulty. The result is stored as a dated
snapshot; viewing the report or running an analysis reads the newest snapshot
and never calls the API. Every value is a vendor estimate.
"""

from __future__ import annotations

import calendar
import re
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.dataforseo import DataForSeoSnapshot
from app.services.dataforseo_client import (
    DataForSeoApiError,
    DataForSeoBudgetExhausted,
    DataForSeoClient,
    DataForSeoError,
)

RANKED_PATH = "/v3/dataforseo_labs/google/ranked_keywords/live"
OVERVIEW_PATH = "/v3/dataforseo_labs/google/keyword_overview/live"
OVERVIEW_BATCH = 700  # documented per-request maximum
MAX_KEYWORD_LENGTH = 200
ATTRIBUTION = "Data by DataForSEO"
ESTIMATE_NOTE = (
    "DataForSEO values are estimates (Google Ads volume and DataForSEO Labs "
    "difficulty/traffic). They are kept separate from measured GSC/GA4 KPIs."
)
VOLUME_NOTE = (
    "Search volume is Google's average monthly searches over the 12 months "
    "before the latest month in the history."
)


def build_report(client: DataForSeoClient | None = None, settings=None) -> dict[str, Any]:
    """Call DataForSEO and return the parsed report (not yet stored)."""
    settings = settings or get_settings()
    client = client or DataForSeoClient(settings=settings)
    location = settings.dataforseo_location_code
    language = settings.dataforseo_language_code
    history_months = max(int(settings.dataforseo_history_months or 12), 1)
    limit = min(max(int(settings.dataforseo_ranked_limit or 1), 1), 1000)

    keywords: dict[str, dict[str, Any]] = {}
    domains: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    for domain in settings.dataforseo_domain_list:
        summary: dict[str, Any] = {"domain": domain, "error": None}
        try:
            response = client.post(
                RANKED_PATH,
                [
                    {
                        "target": domain,
                        "location_code": location,
                        "language_code": language,
                        "limit": limit,
                        "order_by": ["ranked_serp_element.serp_item.etv,desc"],
                    }
                ],
            )
        except DataForSeoApiError as exc:
            if exc.auth_failed or exc.out_of_funds:
                raise
            summary["error"] = str(exc)
            errors.append({"source": f"Ranked keywords · {domain}", "error": str(exc)})
            domains.append(summary)
            continue
        except DataForSeoBudgetExhausted as exc:
            summary["error"] = str(exc)
            errors.append({"source": f"Ranked keywords · {domain}", "error": str(exc)})
            domains.append(summary)
            continue

        result = response["result"]
        organic = ((result.get("metrics") or {}).get("organic")) or {}
        items = result.get("items") or []
        summary.update(
            {
                "total_ranked": _int(result.get("total_count")),
                "fetched": len(items),
                "estimated_traffic": _float(organic.get("etv")),
                "pos_1": _int(organic.get("pos_1")),
                "pos_2_3": _int(organic.get("pos_2_3")),
                "pos_4_10": _int(organic.get("pos_4_10")),
                "pos_11_20": _int(organic.get("pos_11_20")),
                "cost_usd": response["cost"],
            }
        )
        domains.append(summary)
        for item in items:
            data = item.get("keyword_data") or {}
            record = _merge_keyword(keywords, data.get("keyword"), data, history_months)
            if record is None:
                continue
            serp = (item.get("ranked_serp_element") or {}).get("serp_item") or {}
            record["positions"].append(
                {
                    "domain": domain,
                    "position": _int(serp.get("rank_group")),
                    "rank_absolute": _int(serp.get("rank_absolute")),
                    "url": _text(serp.get("url")),
                    "type": _text(serp.get("type")),
                    "estimated_traffic": _float(serp.get("etv")),
                }
            )
            _add_source(record, f"domain:{domain}")

    explicit = [k for k in (_clean(k) for k in settings.dataforseo_keyword_list) if k]
    missing = [k for k in dict.fromkeys(explicit) if k.casefold() not in keywords]
    for start in range(0, len(missing), OVERVIEW_BATCH):
        batch = missing[start : start + OVERVIEW_BATCH]
        try:
            response = client.post(
                OVERVIEW_PATH,
                [{"keywords": batch, "location_code": location, "language_code": language}],
            )
        except DataForSeoApiError as exc:
            if exc.auth_failed or exc.out_of_funds:
                raise
            errors.append({"source": "Keyword overview", "error": str(exc)})
            break
        except DataForSeoBudgetExhausted as exc:
            errors.append({"source": "Keyword overview", "error": str(exc)})
            break
        for item in response["result"].get("items") or []:
            _merge_keyword(keywords, item.get("keyword"), item, history_months)
    for keyword in explicit:
        record = keywords.get(keyword.casefold())
        if record is not None:
            _add_source(record, "explicit")

    rows = sorted(keywords.values(), key=_sort_key)
    for row in rows:
        row["best_position"] = min(
            (p["position"] for p in row["positions"] if p["position"] is not None),
            default=None,
        )
    period_start, period_end, history_start, history_end = _periods(rows)
    volumes = [row["volume"] for row in rows if row["volume"] is not None]
    difficulties = [row["difficulty"] for row in rows if row["difficulty"] is not None]
    cpcs = [row["cpc"] for row in rows if row["cpc"] is not None]
    updated = [row["data_updated_at"] for row in rows if row["data_updated_at"]]
    return {
        "provider": "DataForSEO",
        "attribution": ATTRIBUTION,
        "estimate_note": ESTIMATE_NOTE,
        "volume_note": VOLUME_NOTE,
        "generated_at": datetime.now(UTC).isoformat(),
        "location_code": location,
        "language_code": language,
        "domains": settings.dataforseo_domain_list,
        # Reporting window, same fields as the other sources: volume is a
        # 12-month average ending with the latest month in the history.
        "period_start": period_start,
        "period_end": period_end,
        "window_type": "range" if period_start else "snapshot",
        "history_start": history_start,
        "history_end": history_end,
        "data_updated_at": max(updated) if updated else None,
        "summary": {
            "keywords": len(rows),
            "total_volume": sum(volumes) if volumes else None,
            "avg_difficulty": round(sum(difficulties) / len(difficulties), 1)
            if difficulties
            else None,
            "avg_cpc": round(sum(cpcs) / len(cpcs), 2) if cpcs else None,
            "ranked_for_tracked_domains": sum(1 for row in rows if row["positions"]),
            "top_3": sum(
                1 for row in rows if row["best_position"] is not None and row["best_position"] <= 3
            ),
            "errors": len(errors),
            "api_calls": client.calls,
            "cost_usd": round(client.cost_spent, 5),
        },
        "domain_summaries": domains,
        "errors": errors,
        "keywords": rows,
    }


def refresh(db: DBSession, created_by: str | None = None, client: DataForSeoClient | None = None) -> dict[str, Any]:
    """Pull from DataForSEO, store the snapshot and return it."""
    settings = get_settings()
    client = client or DataForSeoClient(settings=settings)
    try:
        report = build_report(client, settings)
    finally:
        client.close()
    if not report["keywords"] and report["errors"]:
        raise DataForSeoError(
            "DataForSEO returned no keywords: "
            + "; ".join(f"{e['source']}: {e['error']}" for e in report["errors"])
        )
    snapshot = DataForSeoSnapshot(
        collected_at=datetime.fromisoformat(report["generated_at"]),
        location_code=report["location_code"],
        language_code=report["language_code"],
        domains=report["domains"],
        keyword_count=len(report["keywords"]),
        cost_usd=report["summary"]["cost_usd"],
        status="partial" if report["errors"] else "ok",
        created_by=created_by,
        report=report,
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return serialize(snapshot)


def latest_snapshot(db: DBSession) -> DataForSeoSnapshot | None:
    return db.query(DataForSeoSnapshot).order_by(DataForSeoSnapshot.collected_at.desc()).first()


def latest(db: DBSession) -> dict[str, Any] | None:
    snapshot = latest_snapshot(db)
    return serialize(snapshot) if snapshot else None


def history(db: DBSession, limit: int = 20) -> list[dict[str, Any]]:
    rows = (
        db.query(DataForSeoSnapshot)
        .order_by(DataForSeoSnapshot.collected_at.desc())
        .limit(max(1, min(limit, 100)))
        .all()
    )
    return [
        {
            "snapshot_id": str(row.id),
            "collected_at": _iso(row.collected_at),
            "keyword_count": row.keyword_count,
            "cost_usd": row.cost_usd,
            "status": row.status,
            "domains": row.domains,
        }
        for row in rows
    ]


def keyword_history(db: DBSession, keyword: str, limit: int = 50) -> list[dict[str, Any]]:
    """One keyword's metrics across stored pulls, oldest first."""
    key = keyword.strip().casefold()
    rows = (
        db.query(DataForSeoSnapshot)
        .order_by(DataForSeoSnapshot.collected_at.desc())
        .limit(max(1, min(limit, 200)))
        .all()
    )
    points = []
    for row in reversed(rows):
        for item in (row.report or {}).get("keywords") or []:
            if item.get("key") == key:
                points.append(
                    {
                        "collected_at": _iso(row.collected_at),
                        "volume": item.get("volume"),
                        "cpc": item.get("cpc"),
                        "competition": item.get("competition"),
                        "difficulty": item.get("difficulty"),
                        "best_position": item.get("best_position"),
                    }
                )
                break
    return points


def serialize(snapshot: DataForSeoSnapshot) -> dict[str, Any]:
    report = dict(snapshot.report or {})
    report.update(
        snapshot_id=str(snapshot.id),
        collected_at=_iso(snapshot.collected_at),
        cost_usd=snapshot.cost_usd,
        status=snapshot.status,
    )
    return report


# --------------------------------------------------------------- parsing


def _merge_keyword(
    keywords: dict[str, dict[str, Any]], raw: Any, data: dict[str, Any], history_months: int
) -> dict[str, Any] | None:
    keyword = _clean(raw)
    if not keyword:
        return None
    key = keyword.casefold()
    record = keywords.get(key)
    if record is None:
        info = data.get("keyword_info") or {}
        props = data.get("keyword_properties") or {}
        intent = (data.get("search_intent_info") or {}).get("main_intent")
        trend = info.get("search_volume_trend") or {}
        record = {
            "key": key,
            "keyword": keyword,
            "volume": _int(info.get("search_volume")),
            "cpc": _round(info.get("cpc"), 2),
            "competition": _round(info.get("competition"), 3),
            "competition_level": _text(info.get("competition_level")),
            "difficulty": _int(props.get("keyword_difficulty")),
            "intent": _text(intent),
            "monthly_searches": _monthly(info.get("monthly_searches"), history_months),
            "trend_pct": {
                "monthly": _int(trend.get("monthly")),
                "quarterly": _int(trend.get("quarterly")),
                "yearly": _int(trend.get("yearly")),
            },
            "trend": _trend_label(trend),
            "data_updated_at": _text(info.get("last_updated_time")),
            "positions": [],
            "sources": [],
        }
        keywords[key] = record
    return record


def _monthly(raw: Any, months: int) -> list[dict[str, Any]]:
    points = []
    for row in raw or []:
        try:
            year, month = int(row["year"]), int(row["month"])
        except (KeyError, TypeError, ValueError):
            continue
        points.append({"month": f"{year:04d}-{month:02d}", "volume": _int(row.get("search_volume"))})
    points.sort(key=lambda p: p["month"])
    return points[-months:]


def _trend_label(trend: dict[str, Any]) -> str | None:
    value = trend.get("quarterly")
    if value is None:
        value = trend.get("yearly")
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    if value >= 10:
        return "rising"
    if value <= -10:
        return "declining"
    return "stable"


def _periods(rows: list[dict[str, Any]]) -> tuple[str | None, str | None, str | None, str | None]:
    months = sorted({p["month"] for row in rows for p in row["monthly_searches"]})
    if not months:
        return None, None, None, None
    latest_year, latest_month = (int(x) for x in months[-1].split("-"))
    end = date(latest_year, latest_month, calendar.monthrange(latest_year, latest_month)[1])
    start_index = latest_year * 12 + (latest_month - 1) - 11
    start = date(start_index // 12, start_index % 12 + 1, 1)
    first_year, first_month = (int(x) for x in months[0].split("-"))
    return start.isoformat(), end.isoformat(), date(first_year, first_month, 1).isoformat(), end.isoformat()


def _add_source(record: dict[str, Any], source: str) -> None:
    if source not in record["sources"]:
        record["sources"].append(source)


def _sort_key(row: dict[str, Any]) -> tuple:
    return (-(row["volume"] if row["volume"] is not None else -1), row["keyword"])


def _clean(value: Any) -> str | None:
    text = re.sub(r"\s+", " ", str(value or "")).strip().lower()
    if len(text) < 2 or len(text) > MAX_KEYWORD_LENGTH:
        return None
    return text


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime) and value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.isoformat()


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _int(value: Any) -> int | None:
    try:
        return int(round(float(value))) if value is not None else None
    except (TypeError, ValueError):
        return None


def _float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _round(value: Any, digits: int) -> float | None:
    number = _float(value)
    return round(number, digits) if number is not None else None
