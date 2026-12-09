"""Official GA4 Data API v1 client (read-only, quota-aware).

Uses ``betaanalyticsdata`` with the ``analytics.readonly`` scope. Daily reports
and realtime reports are separate methods so an operational realtime call can
never be written into historical KPI tables. At most
``GA4_MAX_CONCURRENCY`` (default 5) calls run per property at once, enforced by
a Redis-backed counting semaphore shared by all workers.
"""

import os
import time
from collections.abc import Callable
from datetime import date
from typing import Any

from app.config import get_settings
from app.services.source_limits import allow_request, source_slot

SCOPE = "https://www.googleapis.com/auth/analytics.readonly"
TOTALS_METRICS = ("sessions", "totalUsers", "screenPageViews", "eventCount")
OPTIONAL_METRICS = ("keyEvents",)
EVENT_METRICS = ("eventCount", "totalUsers")


class Ga4Error(RuntimeError):
    retryable = False
    error_code = "ga4_error"


class Ga4NotConfigured(Ga4Error):
    error_code = "not_configured"


class Ga4Busy(Ga4Error):
    retryable = True
    error_code = "concurrency_limit"


class Ga4RateLimited(Ga4Error):
    retryable = True
    error_code = "rate_limited"


class Ga4ApiError(Ga4Error):
    def __init__(self, message: str, status: int = 0, reason: str = ""):
        super().__init__(message)
        self.status = status
        self.reason = reason
        self.retryable = status == 429 or 500 <= status < 600
        self.error_code = reason or f"http_{status}"


def _to_dict(value: Any) -> dict[str, Any]:
    """Accept injected dict fakes and real protobuf Report/Metadata objects."""
    if value is None:
        return {}
    if isinstance(value, dict):
        return dict(value)
    try:
        from google.protobuf.json_format import MessageToDict

        # google-analytics-data returns proto-plus messages. The protobuf
        # JsonFormat helper only accepts the underlying pb message, so unwrap
        # it first (a plain dict/injected fake needs no conversion).
        try:
            from proto.message import Message as ProtoMessage

            if isinstance(value, ProtoMessage):
                value = type(value).pb(value)
        except ImportError:
            pass
        return MessageToDict(value, preserving_proto_field_name=True)
    except (ImportError, TypeError, ValueError, AttributeError):
        return {}


class Ga4Client:
    def __init__(
        self,
        property_id: str,
        *,
        report_fn: Callable[..., Any] | None = None,
        metadata_fn: Callable[..., Any] | None = None,
        realtime_fn: Callable[..., Any] | None = None,
        credentials_path: str | None = None,
        settings=None,
        retry_wait: Callable[[float], None] | None = None,
    ):
        self.property_id = str(property_id)
        self.settings = settings or get_settings()
        self.credentials_path = (
            credentials_path
            if credentials_path is not None
            else self.settings.ga4_credentials_path
        )
        self._report_fn = report_fn
        self._metadata_fn = metadata_fn
        self._realtime_fn = realtime_fn
        self._service = None
        self._retry_wait = retry_wait or time.sleep

    @property
    def enabled(self) -> bool:
        return bool(self.settings.source_enabled("ga4"))

    @property
    def configured(self) -> bool:
        return self.enabled and bool(self.credentials_path) and os.path.isfile(self.credentials_path)

    def _check(self) -> None:
        if not self.enabled:
            raise Ga4NotConfigured("GA4 adapter is disabled (SEO_SOURCES_ENABLED / GA4_ENABLED)")
        if not self.credentials_path or not os.path.isfile(self.credentials_path):
            raise Ga4NotConfigured("GA4 credential file is missing (GA4_CREDENTIALS_FILE)")
        if not self.property_id.isdigit():
            raise Ga4NotConfigured("GA4 property IDs must be numeric, not measurement IDs (G-XXXX)")

    def _get_service(self):
        if self._service is None:
            from google.analytics.data_v1beta import BetaAnalyticsDataClient

            from app.services.google_credentials import load_google_credentials

            credentials = load_google_credentials(self.credentials_path, [SCOPE])
            self._service = BetaAnalyticsDataClient(credentials=credentials)
        return self._service

    def _call(self, kind: str, fn: Callable[..., Any], **kwargs) -> dict[str, Any]:
        if not allow_request("ga4", limit=60, scope=kind, ref=self.property_id):
            raise Ga4RateLimited("GA4 per-minute request budget exhausted; retry later")
        with source_slot("ga4", self.property_id, limit=self.settings.ga4_max_concurrency) as granted:
            if not granted:
                raise Ga4Busy(f"GA4 concurrency limit ({self.settings.ga4_max_concurrency}) reached")
            for attempt in range(3):
                try:
                    return _to_dict(fn(**kwargs))
                except Ga4ApiError as exc:
                    if exc.retryable and attempt < 2:
                        self._retry_wait(2**attempt)
                        continue
                    raise
                except Exception as exc:
                    status, reason = _http_error_details(exc)
                    wrapped = Ga4ApiError(str(exc), status=status, reason=reason)
                    if wrapped.retryable and attempt < 2:
                        self._retry_wait(2**attempt)
                        continue
                    raise wrapped from exc
        raise Ga4Busy("GA4 retry budget exhausted")

    def get_metadata(self) -> dict[str, Any]:
        self._check()
        if self._metadata_fn is not None:
            return _to_dict(self._metadata_fn(property_id=self.property_id))
        request = {"name": f"properties/{self.property_id}/metadata"}
        return self._call("metadata", self._get_service().get_metadata, **request)

    def supported_metrics(self) -> set[str]:
        metadata = self.get_metadata()
        names = set()
        for entry in metadata.get("metrics", []):
            name = entry.get("apiName") or entry.get("api_name")
            if name:
                names.add(name)
        return names

    def supported_dimensions(self) -> set[str]:
        metadata = self.get_metadata()
        names = set()
        for entry in metadata.get("dimensions", []):
            name = entry.get("apiName") or entry.get("api_name")
            if name:
                names.add(name)
        return names

    def run_report(
        self,
        *,
        start_date: date | str,
        end_date: date | str,
        dimensions: list[str] | None = None,
        metrics: list[str] | None = None,
        row_limit: int | None = None,
        order_bys: list[dict[str, Any]] | None = None,
        dimension_filter: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """One bounded daily report. ``dimensions=[]`` yields totals only."""
        self._check()
        dims = list(dimensions or [])
        if len(dims) > 9:
            raise Ga4ApiError("GA4 reports allow at most 9 dimensions", status=400, reason="invalidParameter")
        selected = list(metrics or [])
        if not selected:
            raise Ga4ApiError("At least one metric is required", status=400, reason="invalidParameter")
        limit = max(1, min(int(row_limit or self.settings.ga4_row_limit), 250000))
        request: dict[str, Any] = {
            "property": f"properties/{self.property_id}",
            "date_ranges": [{"start_date": _day(start_date), "end_date": _day(end_date)}],
            "dimensions": [{"name": name} for name in dims],
            "metrics": [{"name": name} for name in selected],
            "limit": limit,
            "return_property_quota": True,
        }
        if order_bys:
            request["order_bys"] = order_bys
        if dimension_filter:
            request["dimension_filter"] = dimension_filter

        if self._report_fn is not None:
            response = _to_dict(self._report_fn(request))
        else:
            from google.analytics.data_v1beta.types import RunReportRequest

            response = self._call(
                "report", self._get_service().run_report, request=RunReportRequest(**request)
            )
        return _normalise(response, dimensions=dims, metrics=selected, row_limit=limit)

    def run_realtime_report(
        self,
        *,
        dimensions: list[str] | None = None,
        metrics: list[str] | None = None,
    ) -> dict[str, Any]:
        """Operational snapshot only; callers must not persist it as a KPI."""
        self._check()
        dims = list(dimensions or [])
        selected = list(metrics or ["activeUsers"])
        if len(dims) > 9:
            raise Ga4ApiError("GA4 reports allow at most 9 dimensions", status=400, reason="invalidParameter")
        request: dict[str, Any] = {
            "property": f"properties/{self.property_id}",
            "dimensions": [{"name": name} for name in dims],
            "metrics": [{"name": name} for name in selected],
            "return_property_quota": True,
        }
        if self._realtime_fn is not None:
            response = _to_dict(self._realtime_fn(request))
        else:
            from google.analytics.data_v1beta.types import RunRealtimeReportRequest

            response = self._call(
                "realtime", self._get_service().run_realtime_report, request=RunRealtimeReportRequest(**request)
            )
        return _normalise(response, dimensions=dims, metrics=selected, row_limit=250000)


def _day(value: date | str) -> str:
    return value.isoformat() if isinstance(value, date) else str(value)


def _normalise(response: dict[str, Any], *, dimensions: list[str], metrics: list[str], row_limit: int) -> dict[str, Any]:
    rows = []
    for row in response.get("rows", []):
        dim_values = [str(v.get("value", "")) for v in row.get("dimension_values", [])]
        # An absent metric stays absent. Callers that need a legacy integer column
        # must make that zero-fill explicit; reporting never invents a value.
        metric_values = [v.get("value") for v in row.get("metric_values", [])]
        rows.append({"dimensions": dim_values, "metrics": metric_values})
    metadata = dict(response.get("metadata") or {})
    sampling = metadata.get("sampling_metadatas") or metadata.get("samplingMetadatas") or []
    has_other = any("(other)" in values for values in (row["dimensions"] for row in rows))
    if metadata.get("data_loss_from_other_row") or metadata.get("dataLossFromOtherRow"):
        has_other = True
    threshold_text = str(metadata).lower()
    return {
        "rows": rows,
        "dimensions": dimensions,
        "metrics": metrics,
        "row_count": response.get("row_count", len(rows)),
        "quota": _to_dict(response.get("property_quota")),
        "metadata": metadata,
        "sampled": bool(sampling) or (len(rows) >= row_limit),
        "thresholded": "threshold" in threshold_text,
        "has_other_row": has_other,
        "currency": metadata.get("currency") or response.get("currency"),
        "time_zone": metadata.get("time_zone") or metadata.get("timeZone") or response.get("timeZone"),
    }


def _http_error_details(exc: Exception) -> tuple[int, str]:
    status_value = getattr(exc, "status_code", 0) or getattr(exc, "code", 0) or 0
    if callable(status_value):
        try:
            status_value = status_value()
        except TypeError:
            status_value = 0
    try:
        status = int(status_value)
    except (TypeError, ValueError):
        status = 0
    reason = ""
    content = getattr(exc, "content", None) or getattr(exc, "details", None)
    if content:
        text = content if isinstance(content, str) else str(content)
        lower = text.lower()
        for candidate in ("permission_denied", "permission denied", "quota_exceeded", "rate_limit_exceeded"):
            if candidate in lower:
                reason = candidate.replace(" ", "_")
                break
    return status, reason
