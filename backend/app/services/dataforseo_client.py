"""DataForSEO v3 client: HTTP Basic auth, spend ceiling, bounded retries.

Credentials come only from settings (DATAFORSEO_LOGIN / DATAFORSEO_PASSWORD);
they are never logged or returned. DataForSEO answers HTTP 200 for most
failures and puts the real outcome in ``status_code`` (20000 = ok) at the
response and task level, so both are checked. Every response carries a
``cost`` in USD, which is summed so one refresh can never spend more than
``DATAFORSEO_MAX_COST_PER_REFRESH``.
"""

from __future__ import annotations

import time
from typing import Any, Callable

import httpx

from app.config import get_settings
from app.services.source_limits import allow_request

OK = 20000
AUTH_CODES = {40100, 40101, 40102, 40103, 40104}
FUNDS_CODES = {40200, 40210}


class DataForSeoError(RuntimeError):
    error_code = "dataforseo_error"


class DataForSeoNotReady(DataForSeoError):
    error_code = "not_ready"


class DataForSeoBudgetExhausted(DataForSeoError):
    error_code = "budget_exhausted"


class DataForSeoApiError(DataForSeoError):
    def __init__(self, message: str, *, status: int = 0, code: int = 0):
        super().__init__(message)
        self.status = status
        self.code = code
        self.error_code = f"dataforseo_{code or status}"

    @property
    def auth_failed(self) -> bool:
        return self.status == 401 or self.code in AUTH_CODES

    @property
    def out_of_funds(self) -> bool:
        return self.status == 402 or self.code in FUNDS_CODES


def readiness(settings=None) -> tuple[bool, str | None]:
    settings = settings or get_settings()
    if not settings.seo_sources_enabled:
        return False, "SEO sources are disabled (SEO_SOURCES_ENABLED=false)."
    if not settings.dataforseo_enabled:
        return False, "DataForSEO is disabled (DATAFORSEO_ENABLED=false)."
    if not (settings.dataforseo_login and settings.dataforseo_password):
        return False, "DataForSEO credentials are not configured (DATAFORSEO_LOGIN / DATAFORSEO_PASSWORD)."
    return True, None


class DataForSeoClient:
    def __init__(
        self,
        *,
        settings=None,
        request_fn: Callable[[str, list[dict[str, Any]]], Any] | None = None,
        retry_wait: Callable[[float], None] | None = None,
        max_cost: float | None = None,
    ):
        self.settings = settings or get_settings()
        self._request_fn = request_fn
        self._retry_wait = retry_wait or time.sleep
        self._client: httpx.Client | None = None
        self.max_cost = self.settings.dataforseo_max_cost_per_refresh if max_cost is None else max_cost
        self.cost_spent = 0.0
        self.calls = 0

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                base_url=self.settings.dataforseo_api_url,
                auth=(self.settings.dataforseo_login, self.settings.dataforseo_password),
                timeout=120,
            )
        return self._client

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def post(self, path: str, tasks: list[dict[str, Any]]) -> dict[str, Any]:
        """POST one live request and return the first task's first result."""
        ok, reason = readiness(self.settings)
        if not ok:
            raise DataForSeoNotReady(reason)
        if self.cost_spent >= self.max_cost:
            raise DataForSeoBudgetExhausted(
                f"DataForSEO spend for this refresh reached ${self.cost_spent:.4f} "
                f"(cap ${self.max_cost:.2f})."
            )
        for attempt in range(3):
            if not allow_request(
                "dataforseo",
                limit=self.settings.dataforseo_rate_limit_per_minute,
                scope="api",
                ref=path,
            ):
                raise DataForSeoBudgetExhausted("DataForSEO per-minute request budget exhausted")
            status, payload = self._send(path, tasks)
            if status >= 500 or status == 429:
                if attempt < 2:
                    self._retry_wait(2**attempt)
                    continue
                raise DataForSeoApiError(f"DataForSEO HTTP {status}", status=status)
            break
        self.calls += 1
        self.cost_spent += float(payload.get("cost") or 0)
        if status >= 400:
            raise DataForSeoApiError(
                _message(payload) or f"DataForSEO HTTP {status}",
                status=status,
                code=int(payload.get("status_code") or 0),
            )
        top = int(payload.get("status_code") or 0)
        if top != OK:
            raise DataForSeoApiError(_message(payload), status=status, code=top)
        task = (payload.get("tasks") or [{}])[0] or {}
        code = int(task.get("status_code") or 0)
        if code != OK:
            raise DataForSeoApiError(
                task.get("status_message") or f"DataForSEO task status {code}",
                status=status,
                code=code,
            )
        result = (task.get("result") or [None])[0] or {}
        return {"result": result, "cost": float(task.get("cost") or 0), "path": path}

    def _send(self, path: str, tasks: list[dict[str, Any]]) -> tuple[int, dict[str, Any]]:
        if self._request_fn is not None:
            response = self._request_fn(path, tasks)
        else:
            response = self._http().post(path, json=tasks)
        status = int(getattr(response, "status_code", 200))
        try:
            payload = response.json()
        except Exception:  # noqa: BLE001 - non-JSON body (proxy error page)
            payload = {}
        return status, payload if isinstance(payload, dict) else {}


def _message(payload: dict[str, Any]) -> str:
    return str(payload.get("status_message") or "DataForSEO request failed")
