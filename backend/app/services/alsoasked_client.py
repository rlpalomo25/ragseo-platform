"""AlsoAsked API v1.1 client: live PAA questions, bounded polling, no guesswork.

The API returns Google "People Also Ask" questions, their answers and child
results. Unknown response fields are preserved in ``raw_payload``; this client
never invents volume or CPC values because AlsoAsked does not provide them.

Live base URL:    https://alsoaskedapi.com/v1.1       (``aa-live-`` key)
Sandbox base URL: https://sandbox.alsoaskedapi.com/v1.1 (``aa-sandbox-`` key)
"""

import time
from collections.abc import Callable
from typing import Any

import httpx

from app.config import get_settings
from app.services.source_limits import allow_request

LIVE_BASE_URL = "https://alsoaskedapi.com/v1.1"
SANDBOX_BASE_URL = "https://sandbox.alsoaskedapi.com/v1.1"
COMPLETE_STATUSES = frozenset({"success", "no_results", "error"})
MAX_TERMS = 1000
MAX_TERM_LENGTH = 4127


class AlsoAskedError(RuntimeError):
    retryable = False
    error_code = "alsoasked_error"
    status = 0
    retry_after: float | None = None
    body = ""


class AlsoAskedNotReady(AlsoAskedError):
    error_code = "not_ready"


class AlsoAskedPlanError(AlsoAskedError):
    error_code = "insufficient_plan"


class AlsoAskedCreditsError(AlsoAskedError):
    error_code = "insufficient_credits"


class AlsoAskedAuthError(AlsoAskedError):
    error_code = "invalid_api_key"


class AlsoAskedQuotaError(AlsoAskedError):
    error_code = "rate_limited"


class AlsoAskedApiError(AlsoAskedError):
    def __init__(
        self,
        message: str,
        status: int = 0,
        body: str = "",
        retry_after: float | None = None,
        error_code: str | None = None,
    ):
        super().__init__(message)
        self.status = status
        self.body = body
        self.retry_after = retry_after
        self.retryable = status == 429 or 500 <= status < 600
        self.error_code = error_code or _error_code(body) or f"http_{status}"


class AlsoAskedClient:
    def __init__(
        self,
        *,
        request_fn: Callable[..., Any] | None = None,
        settings=None,
        retry_wait: Callable[[float], None] | None = None,
    ):
        self.settings = settings or get_settings()
        self._request_fn = request_fn
        self._client: httpx.Client | None = None
        self._retry_wait = retry_wait or time.sleep

    @property
    def sandbox(self) -> bool:
        return self.settings.alsoasked_api_key.startswith("aa-sandbox-")

    @property
    def base_url(self) -> str:
        return SANDBOX_BASE_URL if self.sandbox else LIVE_BASE_URL

    @property
    def ready(self) -> bool:
        key = self.settings.alsoasked_api_key
        return bool(
            self.settings.source_enabled("alsoasked")
            and self.settings.source_approved("alsoasked")
            and (key.startswith(("aa-live-", "aa-sandbox-")))
        )

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                base_url=self.base_url,
                headers={"X-Api-Key": self.settings.alsoasked_api_key},
                timeout=120,
            )
        return self._client

    def _request(
        self,
        method: str,
        path: str,
        *,
        payload: dict | None = None,
        params: dict | None = None,
    ) -> tuple[dict[str, Any], int | None]:
        if not self.ready:
            raise AlsoAskedNotReady(
                "AlsoAsked requires the kill switch, written approval and an aa-live-/aa-sandbox- key"
            )
        if not allow_request(
            "alsoasked",
            limit=self.settings.alsoasked_rate_limit_per_minute,
            scope=method.lower(),
            ref=path,
        ):
            raise AlsoAskedQuotaError("AlsoAsked per-minute request budget exhausted")

        for attempt in range(3):
            if self._request_fn is not None:
                response = self._request_fn(method, f"/v1.1{path}", payload or {}, params or {})
            else:
                fn = getattr(self._http(), method.lower())
                kwargs: dict[str, Any] = {}
                if payload is not None:
                    kwargs["json"] = payload
                if params is not None:
                    kwargs["params"] = params
                response = fn(path, **kwargs)

            status = int(getattr(response, "status_code", 200))
            headers = getattr(response, "headers", {}) or {}
            body = str(getattr(response, "text", ""))
            if status >= 400:
                error = _api_error(status, body, headers)
                if error.status in (401, 403, 402):
                    raise error  # never retry auth, plan or credit failures
                if error.retryable and attempt < 2:
                    self._retry_wait(error.retry_after or 2**attempt)
                    continue
                raise error

            data = response.json() if hasattr(response, "json") else dict(response)
            credits = _int_or_none(headers.get("X-AlsoAsked-Credits") if hasattr(headers, "get") else None)
            return data, credits
        raise AlsoAskedApiError("AlsoAsked retry budget exhausted", status=429, error_code="rate_limited")

    def account(self) -> dict[str, Any]:
        data, credits = self._request("GET", "/account")
        if credits is not None:
            data = {**data, "credits_header": credits}
        return data

    def search(
        self,
        terms: list[str],
        *,
        language: str = "en",
        region: str = "us",
        depth: int = 2,
        fresh: bool = False,
        is_async: bool = True,
        notify_webhooks: bool = False,
    ) -> dict[str, Any]:
        clean = _validate_terms(terms)
        body: dict[str, Any] = {
            "terms": clean,
            "language": language,
            "region": region,
            "depth": depth,
            "fresh": fresh,
            "async": is_async,
            "notify_webhooks": notify_webhooks,
        }
        data, credits = self._request("POST", "/search", payload=body)
        if credits is not None:
            data = {**data, "credits_remaining": credits}
        return data

    def get_search(
        self, search_id: str, *, results_format: str = "flat"
    ) -> dict[str, Any]:
        if not search_id:
            raise AlsoAskedApiError("search_id is required", status=422, error_code="invalid_search_id")
        data, credits = self._request(
            "GET", f"/search/{search_id}", params={"results_format": results_format}
        )
        if credits is not None:
            data = {**data, "credits_remaining": credits}
        return data

    def poll_search(
        self,
        search_id: str,
        *,
        attempts: int = 60,
        wait: Callable[[float], None] | None = None,
        results_format: str = "flat",
    ) -> dict[str, Any]:
        """Poll until the search is complete or the bounded window expires."""
        pause = wait or self._retry_wait
        latest: dict[str, Any] = {}
        for attempt in range(max(1, attempts)):
            latest = self.get_search(search_id, results_format=results_format)
            status = latest.get("status")
            if status in COMPLETE_STATUSES:
                return latest
            if attempt < attempts - 1:
                pause(2)
        raise AlsoAskedApiError(
            "AlsoAsked search did not complete within the polling window",
            status=408,
            body=str(latest.get("status") or ""),
            error_code="poll_timeout",
        )

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None


def _validate_terms(terms: list[str]) -> list[str]:
    if not isinstance(terms, list) or not 1 <= len(terms) <= MAX_TERMS:
        raise AlsoAskedApiError(
            f"terms must contain 1-{MAX_TERMS} items", status=422, error_code="invalid_terms"
        )
    cleaned: list[str] = []
    seen: set[str] = set()
    for term in terms:
        text = str(term).strip()
        if not text or text in ('"', '""'):
            raise AlsoAskedApiError(
                "each term must contain text", status=422, error_code="invalid_terms"
            )
        if len(text) > MAX_TERM_LENGTH:
            raise AlsoAskedApiError(
                f"each term must be at most {MAX_TERM_LENGTH} characters",
                status=422,
                error_code="invalid_terms",
            )
        if text in seen:
            continue
        seen.add(text)
        cleaned.append(text)
    if not cleaned:
        raise AlsoAskedApiError(
            "terms must contain at least one unique term", status=422, error_code="invalid_terms"
        )
    return cleaned


def _api_error(status: int, body: str, headers: Any) -> AlsoAskedError:
    code = _error_code(body)
    retry_after = _retry_after(headers)
    message = f"AlsoAsked HTTP {status}: {body[:300]}"
    if code == "insufficient_plan":
        return _specialized(AlsoAskedPlanError, message, status, body, retry_after)
    if code == "insufficient_credits":
        return _specialized(AlsoAskedCreditsError, message, status, body, retry_after)
    if status in (401, 403):
        return _specialized(AlsoAskedAuthError, message, status, body, retry_after)
    if status == 429:
        return AlsoAskedApiError(message, status, body, retry_after, "rate_limited")
    return AlsoAskedApiError(message, status, body, retry_after)


def _specialized(cls, message: str, status: int, body: str, retry_after: float | None):
    """Keep the status on typed errors so the caller never retries a 402."""
    error = cls(message)
    error.status = status
    error.body = body
    error.retry_after = retry_after
    error.retryable = False
    return error


def _error_code(body: str) -> str:
    for code in (
        "insufficient_plan",
        "insufficient_credits",
        "invalid_api_key",
        "missing_api_key",
        "api_access_disabled",
        "validation",
        "rate_limit",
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


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None
