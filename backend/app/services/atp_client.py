"""AnswerThePublic API beta client: server-to-server, scoped PAT, bounded polling.

The API is beta: unknown response fields are preserved in raw payloads rather
than silently coerced. Volume/CPC may be null — null is never converted to zero.
"""

import time
from collections.abc import Callable
from typing import Any

import httpx

from app.config import get_settings
from app.services.source_limits import allow_request

BASE_URL = "https://api.answerthepublic.com"
API_PREFIX = "/api/public/v1"
MAX_PER_PAGE = 500
MAX_PAGE = 1000


class AtpError(RuntimeError):
    retryable = False
    error_code = "atp_error"


class AtpNotReady(AtpError):
    error_code = "not_ready"


class AtpQuotaError(AtpError):
    error_code = "quota_exceeded"


class AtpApiError(AtpError):
    def __init__(self, message: str, status: int = 0, body: str = "", retry_after: float | None = None):
        super().__init__(message)
        self.status = status
        self.body = body
        self.retry_after = retry_after
        self.retryable = status == 429 or 500 <= status < 600
        self.error_code = _error_code(body) or f"http_{status}"


class AtpClient:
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

    @property
    def ready(self) -> bool:
        settings = self.settings
        return bool(
            settings.source_enabled("atp")
            and settings.source_approved("atp")
            and settings.atp_api_key.startswith("atp_pk_live_")
        )

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                base_url=BASE_URL,
                headers={"Authorization": f"Bearer {self.settings.atp_api_key}"},
                timeout=30,
            )
        return self._client

    def _request(
        self, method: str, path: str, *, payload: dict | None = None, params: dict | None = None
    ) -> dict[str, Any]:
        if not self.ready:
            raise AtpNotReady("ATP requires kill switch, PAT and recorded storage approval")
        if not allow_request(
            "atp", limit=self.settings.atp_rate_limit_per_minute, scope=method.lower(), ref=path
        ):
            raise AtpQuotaError("ATP per-minute request budget exhausted")
        for attempt in range(3):
            if self._request_fn is not None:
                response = self._request_fn(method, f"{API_PREFIX}{path}", payload or {}, params or {})
            else:
                fn = getattr(self._http(), method.lower())
                kwargs = {"json": payload} if payload is not None else {}
                if params is not None:
                    kwargs["params"] = params
                response = fn(f"{API_PREFIX}{path}", **kwargs)
            status = int(getattr(response, "status_code", 200))
            headers = getattr(response, "headers", {}) or {}
            if status >= 400:
                body = str(getattr(response, "text", ""))
                retry_after = _retry_after(headers)
                error = AtpApiError(f"ATP HTTP {status}: {body[:300]}", status, body, retry_after)
                if status in (401, 403):
                    raise error  # never retry auth/scope failures
                if error.retryable and attempt < 2:
                    self._retry_wait(retry_after or 2**attempt)
                    continue
                raise error
            return response.json() if hasattr(response, "json") else dict(response)
        raise AtpApiError("ATP retry budget exhausted", status=429)

    def me(self) -> dict[str, Any]:
        return self._request("GET", "/me")

    def create_search(self, keyword: str, *, language: str = "en", region: str = "us",
                      provider: str | None = "gweb") -> dict[str, Any]:
        if not keyword or len(keyword) > 255:
            raise AtpApiError("keyword must be 1-255 characters", status=422, body="invalid_keyword")
        body: dict[str, Any] = {
            "search": {"keyword": keyword, "language": language, "region": region}
        }
        if provider:
            body["search"]["provider"] = provider
        return self._request("POST", "/searches", payload=body)

    def get_search(self, search_id: str) -> dict[str, Any]:
        return self._request("GET", f"/searches/{search_id}")

    def poll_search(self, search_id: str, *, attempts: int = 20,
                    wait: Callable[[float], None] | None = None) -> dict[str, Any]:
        """A search is complete only when status=completed AND `snapshot` exists."""
        pause = wait or self._retry_wait
        for attempt in range(max(1, attempts)):
            result = self.get_search(search_id)
            if result.get("status") == "failed":
                raise AtpApiError(f"ATP search failed: {result}", status=422, body="search_failed")
            if result.get("status") == "completed" and "snapshot" in result:
                return result
            if attempt < attempts - 1:
                pause(1)
        raise AtpApiError("ATP search did not complete within the polling window", status=408, body="poll_timeout")

    def report(self, search_id: str, *, page: int = 1, per_page: int = 100,
               filters: dict[str, Any] | None = None) -> dict[str, Any]:
        if not 1 <= page <= MAX_PAGE:
            raise AtpApiError(f"page must be 1-{MAX_PAGE}", status=422, body="invalid_page")
        params: dict[str, Any] = {"page": page, "per_page": min(max(per_page, 1), MAX_PER_PAGE)}
        params.update(filters or {})
        return self._request("GET", f"/reports/{search_id}", params=params)


def _error_code(body: str) -> str:
    for code in (
        "ineligible_plan",
        "lifetime_api_access",
        "trial_api_access",
        "unpaid_invoice",
        "api_disabled",
        "read_quota_exceeded",
    ):
        if code in body:
            return code
    return ""


def _retry_after(headers: dict[str, Any]) -> float | None:
    value = headers.get("Retry-After") if hasattr(headers, "get") else None
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None
