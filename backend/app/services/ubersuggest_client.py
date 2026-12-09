"""Official Ubersuggest MCP client - OAuth, allowlisted tools, bounded concurrency.

There is no Ubersuggest REST API. This client talks only to the documented
Streamable-HTTP MCP endpoint configured in the backend. It never uses internal
`app.neilpatel.com/api/*` endpoints, browser automation or credential sharing.

Quota rules from the vendor docs: MCP calls consume web-app quotas; a repeat
call for the same subject on the same day costs no extra daily report; 401 means
refresh the OAuth token and retry once; 429/quota errors are never retried
blindly; tool-level `isError` is recorded, not treated as success.
"""

import json
import time
import uuid
from collections.abc import Callable
from typing import Any

import httpx

from app.config import get_settings
from app.services.source_limits import allow_request, source_slot

ALLOWED_TOOLS = frozenset(
    {
        "auth_status",
        "user_limits",
        "domain_overview",
        "domain_keywords",
        "domain_top_pages",
        "backlinks",
        "linking_domains",
        "anchor_texts",
        "keyword_overview",
        "keyword_metrics",
        "keyword_suggestions",
        "google_suggestions",
    }
)
MAX_CONCURRENCY = 2  # conservative until the vendor publishes an MCP rate limit


class UbersuggestError(RuntimeError):
    retryable = False
    error_code = "ubersuggest_error"


class UbersuggestNotReady(UbersuggestError):
    error_code = "not_ready"


class UbersuggestQuotaError(UbersuggestError):
    error_code = "quota_exceeded"


class UbersuggestApiError(UbersuggestError):
    def __init__(self, message: str, status: int = 0, code: str = ""):
        super().__init__(message)
        self.status = status
        self.retryable = status == 429 or 500 <= status < 600
        self.error_code = code or f"http_{status}"


class UbersuggestMcpClient:
    def __init__(
        self,
        *,
        token_provider: Callable[[bool], str] | None = None,
        request_fn: Callable[..., Any] | None = None,
        settings=None,
        retry_wait: Callable[[float], None] | None = None,
    ):
        self.settings = settings or get_settings()
        self._token_provider = token_provider
        self._request_fn = request_fn
        self._client: httpx.Client | None = None
        self._retry_wait = retry_wait or time.sleep

    @property
    def ready(self) -> bool:
        settings = self.settings
        return bool(
            settings.source_enabled("ubersuggest")
            and settings.source_approved("ubersuggest")
            and settings.ubersuggest_mcp_url
        )

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(timeout=60)
        return self._client

    def call_tool(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
        *,
        subject: str | None = None,
    ) -> dict[str, Any]:
        """One JSON-RPC tools/call. Returns the tool payload and quota metadata."""
        if name not in ALLOWED_TOOLS:
            raise UbersuggestNotReady(f"Ubersuggest tool is not allowlisted: {name}")
        if not self.ready:
            raise UbersuggestNotReady(
                "Ubersuggest needs kill switch, MCP URL and recorded NP Digital approval"
            )
        with source_slot("ubersuggest", "mcp", MAX_CONCURRENCY) as granted:
            if not granted:
                raise UbersuggestQuotaError("Ubersuggest MCP concurrency limit reached")
            return self._call(name, arguments or {}, subject)

    def _call(self, name: str, arguments: dict[str, Any], subject: str | None) -> dict[str, Any]:
        refreshed = False
        token = None
        for attempt in range(3):
            if not allow_request(
                "ubersuggest",
                limit=self.settings.ubersuggest_rate_limit_per_minute,
                scope="mcp",
                ref=name,
            ):
                raise UbersuggestQuotaError("Ubersuggest MCP per-minute budget exhausted")
            if token is None:
                token = self._token(False) if self._token_provider else ""
            request = {
                "jsonrpc": "2.0",
                "id": uuid.uuid4().hex,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            }
            status, payload = self._post(request, token)
            if status == 401 and not refreshed and self._token_provider is not None:
                refreshed = True
                token = self._token(True)  # force refresh, then retry once
                continue
            if status == 429:
                raise UbersuggestQuotaError(f"Ubersuggest MCP HTTP {status}")
            if status >= 400 and not (500 <= status < 600):
                raise UbersuggestApiError(f"Ubersuggest MCP HTTP {status}", status=status)
            if status >= 500 and attempt < 2:
                self._retry_wait(2**attempt)
                continue
            if status >= 400:
                raise UbersuggestApiError(f"Ubersuggest MCP HTTP {status}", status=status)
            result = payload.get("result", payload)
            if result.get("isError"):
                raise UbersuggestApiError(
                    f"Ubersuggest tool {name} reported isError", code="tool_error"
                )
            return {
                "tool": name,
                "subject": subject,
                "data": result.get("structuredContent", result.get("content", result)),
                "is_error": False,
            }
        raise UbersuggestApiError("Ubersuggest MCP retry budget exhausted", status=503)

    def _token(self, force_refresh: bool) -> str:
        assert self._token_provider is not None
        return self._token_provider(force_refresh)

    def _post(self, request: dict[str, Any], token: str) -> tuple[int, dict[str, Any]]:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self._request_fn is not None:
            response = self._request_fn("POST", self.settings.ubersuggest_mcp_url, request, headers)
        else:
            response = self._http().post(
                self.settings.ubersuggest_mcp_url, json=request, headers=headers
            )
        status = int(getattr(response, "status_code", 200))
        raw = getattr(response, "text", "") or ""
        if status >= 400:
            return status, {}
        if not raw.lstrip().startswith("{"):
            # Streamable HTTP may return an SSE event; take the first data frame.
            frames = [line[5:].strip() for line in raw.splitlines() if line.startswith("data:")]
            raw = frames[0] if frames else "{}"
        try:
            return status, json.loads(raw)
        except json.JSONDecodeError as exc:
            raise UbersuggestApiError("Ubersuggest MCP returned invalid JSON", code="bad_response") from exc
