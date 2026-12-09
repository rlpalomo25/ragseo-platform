"""Ahrefs API v3 client: allowlisted endpoints, keyset paging and unit caps.

No scraping or UI automation. Requests are bearer-authenticated, use only
documented v3 endpoints/fields, and fail closed when the configured monthly
unit cap is spent. Monetary values from Ahrefs are USD cents and all observations
are labelled estimates.
"""

import threading
import time
from collections.abc import Callable
from typing import Any

import httpx

from app.config import get_settings
from app.services.source_limits import allow_request

BASE_URL = "https://api.ahrefs.com"
ALLOWED_ENDPOINTS = frozenset(
    {
        "/v3/subscription-info/limits-and-usage",
        "/v3/site-explorer/all-backlinks",
        "/v3/site-explorer/refdomains",
        "/v3/site-explorer/domain-rating",
        "/v3/site-explorer/organic-keywords",
        "/v3/site-explorer/top-pages",
        "/v3/site-explorer/history",
        "/v3/rank-tracker/overview",
        "/v3/batch-analysis/batch-analysis",
        "/v3/keywords-explorer/overview",
        "/v3/serp-overview/serp-overview",
    }
)
ALLOWED_SELECT = frozenset(
    {
        "url_from",
        "url_to",
        "anchor",
        "title",
        "domain_rating_source",
        "url_rating_source",
        "first_seen",
        "last_seen",
        "link_type",
        "is_spam",
        "traffic_domain",
        "domain_rating",
        "url_rating",
        "refdomains",
        "sum_traffic",
        "volume",
        "keyword_difficulty",
        "org_traffic",
        "org_cost",
        "value",
        "position",
        # SERP Overview, organic keywords and keyword metrics columns.
        "keyword",
        "keywords",
        "difficulty",
        "traffic_potential",
        "global_volume",
        "cpc",
        "clicks",
        "best_position",
        "best_position_url",
        "best_position_kind",
        "traffic",
        "type",
        "page_type",
        "update_date",
        "ahrefs_rank",
        "backlinks",
        "top_keyword",
        "top_keyword_volume",
        "serp_features",
        "serp_last_update",
        "country",
    }
)
UNIT_FLOOR = 50


class AhrefsError(RuntimeError):
    retryable = False
    error_code = "ahrefs_error"


class AhrefsNotReady(AhrefsError):
    error_code = "not_ready"


class AhrefsBudgetExhausted(AhrefsError):
    error_code = "budget_exhausted"


class AhrefsApiError(AhrefsError):
    def __init__(self, message: str, status: int = 0, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body
        # 403 can mean units/rows/domains-per-week, not just auth.
        self.retryable = status == 429 or 500 <= status < 600
        self.error_code = f"http_{status}"


class AhrefsClient:
    def __init__(
        self,
        *,
        request_fn: Callable[..., Any] | None = None,
        settings=None,
        retry_wait: Callable[[float], None] | None = None,
    ):
        self.settings = settings or get_settings()
        self._request_fn = request_fn
        self._client = None
        self._retry_wait = retry_wait or time.sleep
        self.units_spent = 0
        self._units_lock = threading.Lock()
        self._client_lock = threading.Lock()

    @property
    def ready(self) -> bool:
        settings = self.settings
        return bool(
            settings.source_enabled("ahrefs")
            and settings.source_approved("ahrefs")
            and settings.ahrefs_api_key
        )

    def _check(self, endpoint: str) -> None:
        if endpoint not in ALLOWED_ENDPOINTS:
            raise AhrefsNotReady(f"Ahrefs endpoint is not allowlisted: {endpoint}")
        if not self.ready:
            if not self.settings.source_enabled("ahrefs"):
                raise AhrefsNotReady("Ahrefs is disabled by kill switch")
            if not self.settings.ahrefs_api_key:
                raise AhrefsNotReady("Ahrefs API key is not configured")
            raise AhrefsNotReady("Ahrefs requires recorded mirror approval")

    def _http(self) -> httpx.Client:
        if self._client is None:
            with self._client_lock:
                if self._client is None:
                    self._client = httpx.Client(
                        base_url=BASE_URL,
                        headers={"Authorization": f"Bearer {self.settings.ahrefs_api_key}"},
                        timeout=30,
                    )
        return self._client

    def get(self, endpoint: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """One allowlisted GET with budget accounting and bounded retries."""
        self._check(endpoint)
        if not allow_request(
            "ahrefs",
            limit=self.settings.ahrefs_rate_limit_per_minute,
            scope="get",
            ref=endpoint,
        ):
            raise AhrefsApiError("Ahrefs per-minute rate limit reached", status=429)
        for attempt in range(3):
            if self._request_fn is not None:
                response = self._request_fn("GET", endpoint, params or {})
            else:
                response = self._http().get(endpoint, params=params or {})
            status = int(getattr(response, "status_code", 200))
            headers = getattr(response, "headers", {}) or {}
            if status >= 400:
                body = str(getattr(response, "text", ""))
                error = AhrefsApiError(f"Ahrefs HTTP {status}: {body[:300]}", status=status, body=body)
                if error.retryable and attempt < 2:
                    self._retry_wait(2**attempt)
                    continue
                raise error
            payload = response.json() if hasattr(response, "json") else dict(response)
            cost = _units_cost(headers, payload)
            self._charge(cost)
            return {
                "data": payload,
                "units_cost": cost,
                "rows": int(headers.get("x-api-rows", 0) or 0),
                "cache": str(headers.get("x-api-cache", "MISS")),
                "endpoint": endpoint,
            }
        raise AhrefsApiError("Ahrefs retry budget exhausted", status=429)

    def _charge(self, cost: int) -> None:
        with self._units_lock:
            self.units_spent += cost
            spent = self.units_spent
        if spent > int(self.settings.ahrefs_monthly_unit_cap):
            raise AhrefsBudgetExhausted(
                f"Ahrefs unit cap reached ({spent}/{self.settings.ahrefs_monthly_unit_cap})"
            )

    def paged(
        self,
        endpoint: str,
        *,
        params: dict[str, Any],
        order_field: str,
        max_pages: int = 20,
    ) -> dict[str, Any]:
        """Keyset pagination: no cursor/offset, stable order + strict '<' filter."""
        self._check(endpoint)
        select = list(params.get("select") or [])
        unknown = [field for field in select if field not in ALLOWED_SELECT]
        if unknown:
            raise AhrefsNotReady(f"Ahrefs select fields are not allowlisted: {unknown}")
        rows: list[Any] = []
        units = 0
        last_value = None
        for page in range(max(1, max_pages)):  # noqa: B007 - used after the loop
            page_params = dict(params)
            if last_value is not None:
                page_params["where"] = {"field": order_field, "is": ["lt", last_value]}
            result = self.get(endpoint, page_params)
            units += result["units_cost"]
            batch = list(result["data"].get("data", result["data"].get("backlinks", [])))
            rows.extend(batch)
            if not batch or len(batch) < int(params.get("limit", 100)):
                break
            next_value = _field_value(batch[-1], order_field)
            if next_value is None or next_value == last_value:
                break
            last_value = next_value
        return {"rows": rows, "units_cost": units, "pages": page + 1}


def _units_cost(headers: dict[str, Any], payload: dict[str, Any]) -> int:
    """Cache hits cost zero. Otherwise max(50, per-row cost * rows)."""
    if str(headers.get("x-api-cache", "")).upper() == "HIT":
        return 0
    rows = int(headers.get("x-api-rows", 0) or 0)
    per_row = float(headers.get("x-api-units-cost-row", 0) or 0)
    actual = headers.get("x-api-units-cost-total-actual") or headers.get("x-api-units-cost-total")
    if actual not in (None, ""):
        return max(0, int(float(actual)))
    return max(UNIT_FLOOR, int(per_row * rows)) if rows or per_row else UNIT_FLOOR


def _field_value(row: Any, field: str):
    if isinstance(row, dict):
        return row.get(field)
    return None
