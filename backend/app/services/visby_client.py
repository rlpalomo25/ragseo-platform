"""Official Visby MCP client: five documented tools, OAuth, no REST guessing.

There is no public Visby REST API. This client never calls private endpoints and
never drives a browser through 2FA/CAPTCHA. Browser download of official CSVs
is deliberately NOT implemented: it requires written Visby permission first.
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
    {"list_workspaces", "list_projects", "get_project", "list_prompts", "get_visibility_summary"}
)
MAX_CONCURRENCY = 2


class VisbyError(RuntimeError):
    retryable = False
    error_code = "visby_error"


class VisbyNotReady(VisbyError):
    error_code = "not_ready"


class VisbyAuthError(VisbyError):
    error_code = "auth_required"


class VisbyApiError(VisbyError):
    def __init__(self, message: str, status: int = 0, code: str = ""):
        super().__init__(message)
        self.status = status
        self.retryable = 500 <= status < 600
        self.error_code = code or f"http_{status}"


def _extract_data(result: dict[str, Any]) -> Any:
    """Visby's live MCP tools return JSON text blocks, not structuredContent."""
    structured = result.get("structuredContent")
    if structured is not None:
        return structured
    content = result.get("content") or []
    if isinstance(content, list):
        texts = [
            block.get("text")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text" and block.get("text")
        ]
        if len(texts) == 1:
            try:
                parsed = json.loads(texts[0])
            except (TypeError, ValueError):
                pass
            else:
                # Every live Visby tool wraps its payload in {"data": ...}.
                if isinstance(parsed, dict) and set(parsed) == {"data"}:
                    return parsed["data"]
                return parsed
    return content


class VisbyMcpClient:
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
            settings.source_enabled("visby")
            and settings.source_approved("visby")
            and settings.visby_mcp_url
        )

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        if name not in ALLOWED_TOOLS:
            raise VisbyNotReady(f"Visby tool is not documented/allowlisted: {name}")
        if not self.ready:
            raise VisbyNotReady("Visby needs kill switch, MCP URL and recorded storage approval")
        with source_slot("visby", "mcp", MAX_CONCURRENCY) as granted:
            if not granted:
                raise VisbyApiError("Visby MCP concurrency limit reached", status=429)
            return self._call(name, arguments or {})

    def _call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        refreshed = False
        token = None
        for attempt in range(3):
            if not allow_request(
                "visby", limit=self.settings.visby_rate_limit_per_minute, scope="mcp", ref=name
            ):
                raise VisbyApiError("Visby MCP per-minute budget exhausted", status=429)
            if token is None:
                token = self._token(False) if self._token_provider else ""
            if not token:
                raise VisbyAuthError("Visby OAuth token is required; no browser/2FA bypass is allowed")
            request = {
                "jsonrpc": "2.0",
                "id": uuid.uuid4().hex,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            }
            status, payload = self._post(request, token)
            if status == 401:
                if refreshed or self._token_provider is None:
                    raise VisbyAuthError("Visby OAuth token expired; human re-authorisation required")
                refreshed = True
                token = self._token(True)
                continue
            if status == 429:
                raise VisbyApiError("Visby MCP quota exhausted", status=429)
            if status >= 500 and attempt < 2:
                self._retry_wait(2**attempt)
                continue
            if status >= 400:
                raise VisbyApiError(f"Visby MCP HTTP {status}", status=status)
            result = payload.get("result", payload)
            if result.get("isError"):
                raise VisbyApiError(f"Visby tool {name} reported isError", code="tool_error")
            return {"tool": name, "data": _extract_data(result), "is_error": False}
        raise VisbyApiError("Visby MCP retry budget exhausted", status=503)

    def _token(self, force_refresh: bool) -> str:
        assert self._token_provider is not None
        return self._token_provider(force_refresh)

    def _post(self, request: dict[str, Any], token: str) -> tuple[int, dict[str, Any]]:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": "ragseo-platform/1.0",
        }
        if self._request_fn is not None:
            response = self._request_fn("POST", self.settings.visby_mcp_url, request, headers)
        else:
            if self._client is None:
                self._client = httpx.Client(timeout=60)
            response = self._client.post(self.settings.visby_mcp_url, json=request, headers=headers)
        status = int(getattr(response, "status_code", 200))
        raw = getattr(response, "text", "") or ""
        if status >= 400:
            return status, {}
        if not raw.lstrip().startswith("{"):
            frames = [line[5:].strip() for line in raw.splitlines() if line.startswith("data:")]
            raw = frames[0] if frames else "{}"
        try:
            return status, json.loads(raw)
        except json.JSONDecodeError as exc:
            raise VisbyApiError("Visby MCP returned invalid JSON", code="bad_response") from exc
