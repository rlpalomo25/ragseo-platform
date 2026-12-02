"""Live Ahrefs reader report for the Reporting section.

This is an on-demand read, not the snapshot pipeline in ``ahrefs_sync``: the
fetched rows stay in a short-lived process cache and are never written to the
database. The kill switch, API key, monthly unit cap and the recorded
``AHREFS_MIRROR_APPROVED`` gate are still enforced before any request is sent.

The keyword universe combines two sources:

* top organic keywords for the domains in ``AHREFS_DOMAINS``, and
* the keywords already present in the Drive-backed SERP report.

Each keyword gets a SERP Overview call (top organic positions) and one batched
Keywords Explorer call supplies the keyword metrics. All values are Ahrefs
estimates; they never enter measured GSC/GA4 KPIs.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

from app.config import get_settings
from app.services.ahrefs_client import (
    AhrefsApiError,
    AhrefsBudgetExhausted,
    AhrefsClient,
    AhrefsError,
    AhrefsNotReady,
)

MAX_KEYWORD_LENGTH = 120
MAX_KEYWORDS_CEILING = 50
SERP_WORKERS = 4

_cache_lock = threading.RLock()
_build_lock = threading.Lock()
_cache: dict[str, Any] = {
    "built_at": 0.0,
    "fingerprint": "",
    "report": None,
}


class AhrefsAuthError(AhrefsApiError):
    """The configured key can authenticate but may not read data endpoints."""

    error_code = "ahrefs_unauthorized"


def build_report(force: bool = False) -> dict[str, Any]:
    """Return the cached live report, rebuilding it when stale or forced."""
    settings = get_settings()
    if not settings.source_enabled("ahrefs"):
        raise AhrefsNotReady("Ahrefs is disabled by kill switch")
    if not settings.ahrefs_api_key:
        raise AhrefsNotReady("Ahrefs API key is not configured")
    if not settings.source_approved("ahrefs"):
        raise AhrefsNotReady(
            "Ahrefs requires recorded mirror approval (AHREFS_MIRROR_APPROVED) before data is shown"
        )

    fingerprint = _fingerprint(settings)
    now = time.time()
    with _cache_lock:
        if (
            not force
            and _cache["report"] is not None
            and _cache["fingerprint"] == fingerprint
            and now - _cache["built_at"] < settings.ahrefs_report_ttl_seconds
        ):
            return _cache["report"]

    with _build_lock:
        with _cache_lock:
            if (
                not force
                and _cache["report"] is not None
                and _cache["fingerprint"] == fingerprint
                and time.time() - _cache["built_at"] < settings.ahrefs_report_ttl_seconds
            ):
                return _cache["report"]
        report = _build(settings)
        with _cache_lock:
            _cache.update(
                built_at=time.time(),
                fingerprint=fingerprint,
                report=report,
            )
        return report


def clear_cache() -> None:
    with _cache_lock:
        _cache.update(built_at=0.0, fingerprint="", report=None)


def _fingerprint(settings) -> str:
    payload = {
        "domains": settings.ahrefs_domain_list,
        "country": settings.ahrefs_country,
        "max_keywords": settings.ahrefs_max_keywords,
        "top_positions": settings.ahrefs_serp_top_positions,
        "include_drive": settings.ahrefs_include_drive_keywords,
        "explicit": settings.ahrefs_report_keyword_list,
        # Do not keep the secret itself in the cache metadata.
        "key": hashlib.sha256(settings.ahrefs_api_key.encode("utf-8")).hexdigest()[:16],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _build(settings) -> dict[str, Any]:
    client = AhrefsClient()
    errors: list[dict[str, str]] = []
    domain_rows: list[dict[str, Any]] = []

    try:
        domain_rows, domain_errors = _domain_keywords(client, settings)
        errors.extend(domain_errors)
    except AhrefsAuthError:
        raise
    except AhrefsBudgetExhausted:
        raise
    except AhrefsError as exc:
        errors.append({"source": "Ahrefs domains", "error": _error_message(exc)})

    drive_rows: list[dict[str, Any]] = []
    if settings.ahrefs_include_drive_keywords:
        try:
            drive_rows = _drive_keywords()
        except Exception as exc:  # Drive is optional for this report.
            errors.append({"source": "SERP Drive folder", "error": _error_message(exc)})

    keywords = _select_keywords(
        domain_rows,
        drive_rows,
        settings.ahrefs_report_keyword_list,
        min(max(settings.ahrefs_max_keywords, 1), MAX_KEYWORDS_CEILING),
    )
    if not keywords:
        raise AhrefsNotReady(
            "No keywords were available. Add AHREFS_DOMAINS or enable the SERP Drive source."
        )

    metric_rows, metric_error = _keyword_metrics(
        client, [item["keyword"] for item in keywords], settings
    )
    if metric_error:
        errors.append({"source": "Keywords Explorer", "error": metric_error})

    serp_rows, serp_errors, _units, latest_date = _serp_overviews(
        client, [item["keyword"] for item in keywords], settings
    )
    errors.extend(serp_errors)

    runs = [
        _build_run(item, metric_rows.get(item["key"]), serp_rows.get(item["key"]), settings)
        for item in keywords
    ]
    runs.sort(key=_run_sort)

    difficulties = [
        run["metrics"]["difficulty"]
        for run in runs
        if run["metrics"]["difficulty"] is not None
    ]
    volumes = [
        run["metrics"]["volume"] for run in runs if run["metrics"]["volume"] is not None
    ]
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "country": settings.ahrefs_country,
        "domains": settings.ahrefs_domain_list,
        "attribution": "Data by Ahrefs",
        "estimate_note": (
            "Ahrefs values are estimates. They are kept separate from measured GSC/GA4 KPIs."
        ),
        "summary": {
            "keywords": len(runs),
            "serp_results": sum(len(run["serp"]["results"]) for run in runs),
            "ai_overviews": sum(1 for run in runs if run["serp"]["ai_overview"]["present"]),
            "tracked_domains": len(settings.ahrefs_domain_list),
            "avg_difficulty": round(sum(difficulties) / len(difficulties), 1)
            if difficulties
            else None,
            "total_volume": sum(volumes) if volumes else None,
            "domain_keywords": sum(1 for run in runs if any(s.startswith("domain:") for s in run["sources"])),
            "drive_keywords": sum(1 for run in runs if "drive" in run["sources"]),
            "errors": sum(1 for run in runs if run["error"]),
            "units_spent": client.units_spent,
            "latest_serp_date": latest_date,
        },
        "errors": errors,
        "runs": runs,
    }


def _domain_keywords(
    client: AhrefsClient, settings
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    rows: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    day = (datetime.now(UTC).date() - timedelta(days=1)).isoformat()
    for domain in settings.ahrefs_domain_list:
        try:
            result = client.get(
                "/v3/site-explorer/organic-keywords",
                {
                    "target": domain,
                    "date": day,
                    "country": settings.ahrefs_country,
                    "mode": "subdomains",
                    "limit": 100,
                    "select": (
                        "keyword,best_position,best_position_url,volume,sum_traffic,"
                        "keyword_difficulty"
                    ),
                    "order_by": "sum_traffic:desc",
                },
            )
        except AhrefsApiError as exc:
            if exc.status in (401, 403):
                raise _auth_error(exc) from exc
            errors.append({"source": f"Site Explorer · {domain}", "error": _error_message(exc)})
            continue
        except AhrefsError as exc:
            errors.append({"source": f"Site Explorer · {domain}", "error": _error_message(exc)})
            continue

        for item in result["data"].get("keywords", []) or []:
            keyword = _clean_keyword(item.get("keyword"))
            if not keyword:
                continue
            rows.append(
                {
                    "keyword": keyword,
                    "source": f"domain:{domain}",
                    "domain": domain,
                    "volume": _int_or_none(item.get("volume")),
                    "difficulty": _int_or_none(item.get("keyword_difficulty")),
                    "best_position": _int_or_none(item.get("best_position")),
                    "best_position_url": _text_or_none(item.get("best_position_url")),
                    "traffic": _int_or_none(item.get("sum_traffic")),
                }
            )
    rows.sort(
        key=lambda row: (
            -(row["traffic"] or 0),
            -(row["volume"] or 0),
            row["keyword"].lower(),
        )
    )
    return rows, errors


def _drive_keywords() -> list[dict[str, Any]]:
    # Imported lazily so the Ahrefs page still works if Drive is not configured.
    from app.services.serp_report import build_report as build_serp_report

    report = build_serp_report()
    rows: list[dict[str, Any]] = []
    for run in report.get("runs", []):
        keyword = _clean_keyword(run.get("keyword"))
        if not keyword:
            continue
        rows.append({"keyword": keyword, "source": "drive"})
    return rows


def _select_keywords(
    domain_rows: list[dict[str, Any]],
    drive_rows: list[dict[str, Any]],
    explicit: list[str],
    limit: int,
) -> list[dict[str, Any]]:
    chosen: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    def add(row: dict[str, Any]) -> None:
        keyword = row["keyword"]
        key = keyword.casefold()
        if key not in chosen:
            chosen[key] = {
                "key": key,
                "keyword": keyword,
                "sources": [],
                "domain_positions": {},
                "volume": None,
                "difficulty": None,
                "traffic": None,
            }
            order.append(key)
        item = chosen[key]
        if row["source"] not in item["sources"]:
            item["sources"].append(row["source"])
        domain = row.get("domain")
        if domain:
            item["domain_positions"][domain] = {
                "position": row.get("best_position"),
                "url": row.get("best_position_url"),
                "traffic": row.get("traffic"),
            }
        for field in ("volume", "difficulty", "traffic"):
            if item[field] is None and row.get(field) is not None:
                item[field] = row[field]

    for keyword in explicit:
        cleaned = _clean_keyword(keyword)
        if cleaned:
            add({"keyword": cleaned, "source": "explicit"})

    drive_by_key: dict[str, dict[str, Any]] = {}
    for row in drive_rows:
        drive_by_key.setdefault(row["keyword"].casefold(), row)

    # Every row for a keyword from every configured domain is folded into one
    # entry so target positions are complete even when sites share a keyword.
    domain_by_key: dict[str, list[dict[str, Any]]] = {}
    domain_order: list[str] = []
    for row in domain_rows:
        key = row["keyword"].casefold()
        if key not in domain_by_key:
            domain_order.append(key)
            domain_by_key[key] = []
        domain_by_key[key].append(row)

    def add_key(key: str) -> None:
        rows = domain_by_key.get(key)
        if rows:
            for row in rows:
                add(row)
        drive_row = drive_by_key.get(key)
        if drive_row:
            add(drive_row)

    # Interleave the two sources so a large organic-keyword list cannot crowd
    # out the keywords already tracked in the Drive SERP report.
    drive_order = [key for key in drive_by_key if key not in chosen]
    i = j = 0
    while len(order) < limit and (i < len(domain_order) or j < len(drive_order)):
        if i < len(domain_order):
            add_key(domain_order[i])
            i += 1
        if len(order) < limit and j < len(drive_order):
            add_key(drive_order[j])
            j += 1

    # If one side was much shorter, drain the other side's remaining keywords.
    while len(order) < limit and i < len(domain_order):
        add_key(domain_order[i])
        i += 1
    while len(order) < limit and j < len(drive_order):
        add_key(drive_order[j])
        j += 1

    return [chosen[key] for key in order[:limit]]


def _keyword_metrics(
    client: AhrefsClient, keywords: list[str], settings
) -> tuple[dict[str, dict[str, Any]], str | None]:
    if not keywords:
        return {}, None
    try:
        result = client.get(
            "/v3/keywords-explorer/overview",
            {
                "country": settings.ahrefs_country,
                "keywords": ",".join(keywords),
                "select": (
                    "keyword,volume,difficulty,traffic_potential,global_volume,cpc"
                ),
            },
        )
    except AhrefsApiError as exc:
        if exc.status in (401, 403):
            raise _auth_error(exc) from exc
        return {}, _error_message(exc)
    except AhrefsError as exc:
        return {}, _error_message(exc)

    rows: dict[str, dict[str, Any]] = {}
    for item in result["data"].get("keywords", []) or []:
        keyword = _clean_keyword(item.get("keyword"))
        if not keyword:
            continue
        rows[keyword.casefold()] = {
            "volume": _int_or_none(item.get("volume")),
            "difficulty": _int_or_none(item.get("difficulty")),
            "traffic_potential": _int_or_none(item.get("traffic_potential")),
            "global_volume": _int_or_none(item.get("global_volume")),
            "cpc": _int_or_none(item.get("cpc")),
        }
    return rows, None


def _serp_overviews(
    client: AhrefsClient, keywords: list[str], settings
) -> tuple[dict[str, dict[str, Any]], list[dict[str, str]], int, str | None]:
    results: dict[str, dict[str, Any]] = {}
    errors: list[dict[str, str]] = []
    units = 0
    latest: str | None = None

    def fetch(keyword: str):
        try:
            result = client.get(
                "/v3/serp-overview/serp-overview",
                {
                    "keyword": keyword,
                    "country": settings.ahrefs_country,
                    "top_positions": settings.ahrefs_serp_top_positions,
                    "select": (
                        "position,url,title,type,page_type,domain_rating,url_rating,"
                        "backlinks,refdomains,traffic,keywords,top_keyword,"
                        "top_keyword_volume,update_date,value,country"
                    ),
                },
            )
            return keyword, result, None
        except AhrefsError as exc:
            return keyword, None, exc

    with ThreadPoolExecutor(max_workers=SERP_WORKERS) as pool:
        futures = {pool.submit(fetch, keyword): keyword for keyword in keywords}
        for future in as_completed(futures):
            keyword, result, exc = future.result()
            if exc is not None:
                if isinstance(exc, AhrefsApiError) and exc.status in (401, 403):
                    raise _auth_error(exc) from exc
                if isinstance(exc, AhrefsBudgetExhausted):
                    raise exc
                errors.append({"source": f"SERP Overview · {keyword}", "error": _error_message(exc)})
                continue
            results[keyword.casefold()] = result
            units += int(result.get("units_cost") or 0)
            for row in result["data"].get("positions", []) or []:
                updated = row.get("update_date")
                if isinstance(updated, str) and (latest is None or updated > latest):
                    latest = updated
    return results, errors, units, latest


def _build_run(
    item: dict[str, Any],
    metrics: dict[str, Any] | None,
    serp: dict[str, Any] | None,
    settings,
) -> dict[str, Any]:
    metrics = metrics or {}
    positions: list[dict[str, Any]] = []
    error: str | None = None
    if serp is None:
        error = "SERP Overview was not returned for this keyword."
    else:
        positions = [_normalise_position(row, settings.ahrefs_domain_list) for row in serp["data"].get("positions", []) or []]

    feature_counts: Counter[str] = Counter()
    for row in positions:
        for feature in row["type"]:
            feature_counts[feature] += 1
    ai_rows = [row for row in positions if any("ai_overview" in feature for feature in row["type"])]
    page_type = _page_type_summary(positions)
    target_positions = _target_positions(item, positions, settings.ahrefs_domain_list)
    best_positions = [row["position"] for row in target_positions if row["position"] is not None]

    merged = {
        "volume": metrics.get("volume", item.get("volume")),
        "difficulty": metrics.get("difficulty", item.get("difficulty")),
        "traffic_potential": metrics.get("traffic_potential"),
        "global_volume": metrics.get("global_volume"),
        "cpc": metrics.get("cpc"),
        "traffic": item.get("traffic"),
        "best_position": min(best_positions) if best_positions else None,
    }
    updated = max(
        (row["update_date"] for row in positions if row.get("update_date")),
        default=None,
    )
    return {
        "run_id": hashlib.sha1(item["keyword"].encode("utf-8")).hexdigest()[:16],
        "keyword": item["keyword"],
        "sources": item["sources"],
        "metrics": merged,
        "serp": {
            "results": positions,
            "features": [
                {"feature": feature, "count": count}
                for feature, count in feature_counts.most_common()
            ],
            "ai_overview": {
                "present": bool(ai_rows),
                "urls": list(
                    dict.fromkeys(row["url"] for row in ai_rows if row["url"])
                ),
            },
            "page_type": page_type,
            "target_positions": target_positions,
            "updated_at": updated,
        },
        "error": error,
    }


def _normalise_position(row: dict[str, Any], domains: list[str]) -> dict[str, Any]:
    url = _text_or_none(row.get("url"))
    domain = _domain_of(url)
    types = row.get("type")
    if isinstance(types, str):
        features = [part.strip() for part in types.split(",") if part.strip()]
    elif isinstance(types, list):
        features = [str(part).strip() for part in types if str(part).strip()]
    else:
        features = []
    return {
        "position": _int_or_none(row.get("position")),
        "url": url,
        "title": _text_or_none(row.get("title")),
        "domain": domain,
        "type": features,
        "page_type": _text_or_none(row.get("page_type")),
        "domain_rating": _float_or_none(row.get("domain_rating")),
        "url_rating": _float_or_none(row.get("url_rating")),
        "backlinks": _int_or_none(row.get("backlinks")),
        "refdomains": _int_or_none(row.get("refdomains")),
        "traffic": _int_or_none(row.get("traffic")),
        "top_keyword": _text_or_none(row.get("top_keyword")),
        "top_keyword_volume": _int_or_none(row.get("top_keyword_volume")),
        "value": _int_or_none(row.get("value")),
        "update_date": _text_or_none(row.get("update_date")),
        "is_target": bool(domain and _is_target(domain, domains)),
    }


def _target_positions(
    item: dict[str, Any], positions: list[dict[str, Any]], domains: list[str]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for domain in domains:
        serp_rows = [
            row
            for row in positions
            if row["domain"] and (row["domain"] == domain or row["domain"].endswith("." + domain))
        ]
        if serp_rows:
            best = min(serp_rows, key=lambda row: row["position"] or 10**9)
            rows.append(
                {
                    "domain": domain,
                    "position": best["position"],
                    "url": best["url"],
                    "in_top_positions": True,
                }
            )
            continue
        organic = item.get("domain_positions", {}).get(domain) or {}
        rows.append(
            {
                "domain": domain,
                "position": organic.get("position"),
                "url": organic.get("url"),
                "in_top_positions": False,
            }
        )
    return rows


def _page_type_summary(positions: list[dict[str, Any]]) -> dict[str, Any]:
    labels: list[str] = []
    for row in positions:
        raw = row.get("page_type")
        if not raw:
            continue
        first = raw.split(",")[0].strip()
        parts = [part for part in first.split("/") if part.strip()]
        # ``page_type`` is a hierarchical path such as ``/commercial/product``;
        # the root is the broad type that matches the existing SERP vocabulary.
        label = parts[0] if parts else first
        label = re.sub(r"[^a-zA-Z0-9]+", "_", label).strip("_").lower()
        if label:
            labels.append(label)
    if not labels:
        return {"primary_type": "unknown", "confidence": "unknown", "evidence": []}
    counts = Counter(labels)
    top, count = counts.most_common(1)[0]
    share = count / len(labels)
    confidence = "high" if share >= 0.6 else "medium" if share >= 0.4 else "low"
    return {
        "primary_type": top,
        "confidence": confidence,
        "evidence": [
            f"{_humanise(label)} — {value} of {len(labels)} results"
            for label, value in counts.most_common(5)
        ],
    }


def _run_sort(run: dict[str, Any]) -> tuple:
    volume = run["metrics"]["volume"]
    difficulty = run["metrics"]["difficulty"]
    return (
        -(volume if volume is not None else -1),
        difficulty if difficulty is not None else 101,
        run["keyword"].lower(),
    )


def _auth_error(exc: AhrefsApiError) -> AhrefsAuthError:
    return AhrefsAuthError(
        "Ahrefs rejected the API key for data endpoints. Use a key with API v3 data access.",
        status=exc.status,
        body=exc.body,
    )


def _error_message(exc: Exception) -> str:
    if isinstance(exc, AhrefsBudgetExhausted):
        return "The Ahrefs monthly unit cap has been reached."
    status = getattr(exc, "status", None)
    if status in (401, 403):
        return "Ahrefs rejected the API key. Use a key with API v3 data access."
    return str(exc)


def _clean_keyword(value: Any) -> str | None:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    text = text.replace(",", " ")
    if len(text) < 2 or len(text) > MAX_KEYWORD_LENGTH:
        return None
    return text


def _domain_of(url: str | None) -> str | None:
    if not url:
        return None
    try:
        host = urlparse(url).hostname
    except ValueError:
        return None
    if not host:
        return None
    return host.removeprefix("www.").lower()


def _is_target(domain: str, domains: list[str]) -> bool:
    domain = domain.lower()
    return any(domain == item.lower() or domain.endswith("." + item.lower()) for item in domains)


def _humanise(value: str) -> str:
    text = value.replace("_", " ").strip()
    return text[:1].upper() + text[1:] if text else text


def _text_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _float_or_none(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None
