"""Official Google Search Console API v1 client (read-only).

No scraping, no API-key-only auth and no write scopes. Every request states its
``type``, ``dataState``, ``rowLimit`` and ``startRow`` explicitly; dates are
Pacific Time because that is how GSC buckets days. The client is a thin,
injectable wrapper so tests use fakes and never touch the network.
"""

import os
import time
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from app.config import get_settings
from app.services.source_limits import allow_request

SEARCH_TYPES = frozenset(
    {"web", "image", "video", "news", "discover", "googleNews", "webMultimodal"}
)
DATA_STATES = frozenset({"final", "all", "hourly_all"})
DIMENSIONS = frozenset(
    {"date", "hour", "country", "device", "page", "query", "searchAppearance", "brandedClassification"}
)
AGGREGATIONS = frozenset({"auto", "byPage", "byProperty", "byNewsShowcasePanel"})
SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"


class GscError(RuntimeError):
    retryable = False
    error_code = "gsc_error"


class GscNotConfigured(GscError):
    error_code = "not_configured"


class GscRateLimited(GscError):
    retryable = True
    error_code = "rate_limited"


class GscApiError(GscError):
    def __init__(self, message: str, status: int = 0, reason: str = ""):
        super().__init__(message)
        self.status = status
        self.reason = reason
        self.retryable = status == 429 or 500 <= status < 600
        self.error_code = reason or f"http_{status}"


class GscClient:
    def __init__(
        self,
        query_fn: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None,
        sites_fn: Callable[[], dict[str, Any]] | None = None,
        inspect_fn: Callable[[str, str], dict[str, Any]] | None = None,
        sitemaps_fn: Callable[[str], dict[str, Any]] | None = None,
        sitemap_fn: Callable[[str, str], dict[str, Any]] | None = None,
        credentials_path: str | None = None,
        settings=None,
        limiter=None,
        retry_wait: Callable[[float], None] | None = None,
    ):
        self.settings = settings or get_settings()
        self.credentials_path = (
            credentials_path
            if credentials_path is not None
            else self.settings.gsc_credentials_path
        )
        self._query_fn = query_fn
        self._sites_fn = sites_fn
        self._inspect_fn = inspect_fn
        self._sitemaps_fn = sitemaps_fn
        self._sitemap_fn = sitemap_fn
        self._service = None
        self._limiter = limiter
        self._retry_wait = retry_wait or time.sleep

    @property
    def enabled(self) -> bool:
        return bool(self.settings.source_enabled("gsc"))

    @property
    def configured(self) -> bool:
        return self.enabled and bool(self.credentials_path) and os.path.isfile(self.credentials_path)

    def _check(self) -> None:
        if not self.enabled:
            raise GscNotConfigured("GSC adapter is disabled (SEO_SOURCES_ENABLED / GSC_ENABLED)")
        if not self.credentials_path or not os.path.isfile(self.credentials_path):
            raise GscNotConfigured("GSC credential file is missing (GSC_CREDENTIALS_FILE)")

    def _get_service(self):
        if self._service is None:
            from googleapiclient.discovery import build

            from app.services.google_credentials import load_google_credentials

            credentials = load_google_credentials(self.credentials_path, [SCOPE])
            # static_discovery avoids a network call for the discovery document.
            self._service = build(
                "searchconsole", "v1", credentials=credentials, cache_discovery=False, static_discovery=True
            )
        return self._service

    def _grant(self, site_url: str) -> None:
        limiter = self._limiter
        allowed = (
            limiter.allow_request("gsc", scope="query", ref=site_url)
            if limiter is not None
            else allow_request(
                "gsc",
                limit=self.settings.gsc_rate_limit_per_minute,
                scope="query",
                ref=site_url,
            )
        )
        if not allowed:
            raise GscRateLimited("GSC per-minute request budget exhausted; retry later")

    def _execute(self, site_url: str, body: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(3):
            self._grant(site_url)
            try:
                if self._query_fn is not None:
                    return self._query_fn(site_url, dict(body))
                response = (
                    self._get_service()
                    .searchanalytics()
                    .query(siteUrl=site_url, body=body)
                    .execute()
                )
                return response or {}
            except GscApiError as exc:
                if exc.retryable and attempt < 2:
                    self._retry_wait(2**attempt)
                    continue
                raise
            except Exception as exc:  # googleapiclient HttpError and transport failures
                status, reason = _http_error_details(exc)
                wrapped = GscApiError(str(exc), status=status, reason=reason)
                if wrapped.retryable and attempt < 2:
                    self._retry_wait(2**attempt)
                    continue
                raise wrapped from exc
        raise GscRateLimited("GSC retry budget exhausted")

    def _call(self, site_url: str, call: Callable[[], Any]) -> Any:
        """Rate-limited, retried wrapper for the non-analytics official APIs."""
        for attempt in range(3):
            self._grant(site_url)
            try:
                return call() or {}
            except GscApiError as exc:
                if exc.retryable and attempt < 2:
                    self._retry_wait(2**attempt)
                    continue
                raise
            except Exception as exc:
                status, reason = _http_error_details(exc)
                wrapped = GscApiError(str(exc), status=status, reason=reason)
                if wrapped.retryable and attempt < 2:
                    self._retry_wait(2**attempt)
                    continue
                raise wrapped from exc
        raise GscRateLimited("GSC retry budget exhausted")

    def inspect_url(self, site_url: str, inspection_url: str) -> dict[str, Any]:
        """Official URL Inspection API: current index state for one exact URL."""
        self._check()
        if not inspection_url:
            raise GscApiError("inspectionUrl is required", status=400, reason="invalidParameter")
        if self._inspect_fn is not None:
            return self._call(site_url, lambda: self._inspect_fn(site_url, inspection_url))
        return self._call(
            site_url,
            lambda: self._get_service()
            .urlInspection()
            .index()
            .inspect(body={"inspectionUrl": inspection_url, "siteUrl": site_url})
            .execute(),
        )

    def list_sitemaps(self, site_url: str) -> dict[str, Any]:
        """Official Sitemaps API: declared feeds and their index counts."""
        self._check()
        if self._sitemaps_fn is not None:
            return self._call(site_url, lambda: self._sitemaps_fn(site_url))
        return self._call(
            site_url,
            lambda: self._get_service().sitemaps().list(siteUrl=site_url).execute(),
        )

    def get_sitemap(self, site_url: str, feedpath: str) -> dict[str, Any]:
        self._check()
        if self._sitemap_fn is not None:
            return self._call(site_url, lambda: self._sitemap_fn(site_url, feedpath))
        return self._call(
            site_url,
            lambda: self._get_service().sitemaps().get(siteUrl=site_url, feedpath=feedpath).execute(),
        )

    def query(
        self,
        site_url: str,
        day: date | str,
        *,
        dimensions: list[str] | None = None,
        search_type: str = "web",
        data_state: str = "final",
        aggregation_type: str = "auto",
        dimension_filter_groups: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Fetch one Pacific-Time day. Kept as the daily-sync entry point."""
        day_text = day.isoformat() if isinstance(day, (date, datetime)) else str(day)
        result = self.query_range(
            site_url,
            day_text,
            day_text,
            dimensions=dimensions,
            search_type=search_type,
            data_state=data_state,
            aggregation_type=aggregation_type,
            dimension_filter_groups=dimension_filter_groups,
        )
        result["day"] = day_text
        return result

    def query_range(
        self,
        site_url: str,
        start_date: date | str,
        end_date: date | str,
        *,
        dimensions: list[str] | None = None,
        search_type: str = "web",
        data_state: str = "final",
        aggregation_type: str = "auto",
        dimension_filter_groups: list[dict[str, Any]] | None = None,
        row_limit: int | None = None,
        max_pages: int | None = None,
    ) -> dict[str, Any]:
        """Fetch a bounded Pacific-Time date range, paginating until a short page.

        ``dimensions=[]`` is a totals request: it never mixes with the page or
        query detail rows used for directional analysis. ``row_limit`` and
        ``max_pages`` let reporting cap a top-N panel instead of pulling the
        vendor's full 25k-row default.
        """
        self._check()
        if search_type not in SEARCH_TYPES:
            raise GscApiError(f"Unsupported search type: {search_type}", status=400, reason="invalidParameter")
        if data_state not in DATA_STATES:
            raise GscApiError(f"Unsupported dataState: {data_state}", status=400, reason="invalidParameter")
        if aggregation_type not in AGGREGATIONS:
            raise GscApiError(f"Unsupported aggregationType: {aggregation_type}", status=400, reason="invalidParameter")
        dims = list(dimensions or [])
        unknown = set(dims) - DIMENSIONS
        if unknown:
            raise GscApiError(f"Unsupported dimensions: {sorted(unknown)}", status=400, reason="invalidParameter")

        start_text = start_date.isoformat() if isinstance(start_date, (date, datetime)) else str(start_date)
        end_text = end_date.isoformat() if isinstance(end_date, (date, datetime)) else str(end_date)
        limit = (
            max(1, min(int(row_limit), 25000))
            if row_limit is not None
            else max(1, min(int(self.settings.gsc_row_limit), 25000))
        )
        pages_allowed = (
            max(1, int(max_pages)) if max_pages is not None else max(1, int(self.settings.gsc_max_pages))
        )
        all_rows: list[dict[str, Any]] = []
        metadata: dict[str, Any] = {}
        pages = 0

        for page in range(pages_allowed):
            body: dict[str, Any] = {
                "startDate": start_text,
                "endDate": end_text,
                "type": search_type,
                "dataState": data_state,
                "aggregationType": aggregation_type,
                "rowLimit": limit,
                "startRow": page * limit,
            }
            if dims:
                body["dimensions"] = dims
            if dimension_filter_groups:
                body["dimensionFilterGroups"] = dimension_filter_groups
            response = self._execute(site_url, body)
            rows = list(response.get("rows") or [])
            all_rows.extend(rows)
            pages += 1
            if response.get("metadata"):
                metadata = dict(response["metadata"])
            if len(rows) < limit:
                break
        else:
            # A full final page means truncation is possible; say so explicitly
            # instead of silently presenting a partial range as complete.
            metadata["truncated"] = True

        return {
            "rows": all_rows,
            "dimensions": dims,
            "search_type": search_type,
            "data_state": data_state,
            "aggregation_type": aggregation_type,
            "start_date": start_text,
            "end_date": end_text,
            "first_incomplete_date": metadata.get("first_incomplete_date"),
            "response_aggregation_type": metadata.get("responseAggregationType"),
            "metadata": metadata,
            "pages": pages,
        }

    def list_properties(self) -> list[str]:
        """Discover exact siteUrl strings; never normalise them."""
        self._check()
        try:
            response = self._sites_fn() if self._sites_fn is not None else self._get_service().sites().list().execute()
        except Exception as exc:
            status, reason = _http_error_details(exc)
            raise GscApiError(str(exc), status=status, reason=reason) from exc
        return [entry["siteUrl"] for entry in (response or {}).get("siteEntries", []) if entry.get("siteUrl")]


def _http_error_details(exc: Exception) -> tuple[int, str]:
    status = int(getattr(exc, "status_code", 0) or 0)
    reason = ""
    content = getattr(exc, "content", None)
    if content:
        try:
            import json

            payload = json.loads(content)
            errors = payload.get("error", {}).get("errors") or []
            if errors:
                reason = str(errors[0].get("reason", ""))
        except (ValueError, TypeError, AttributeError):
            pass
    return status, reason
