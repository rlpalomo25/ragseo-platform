"""Runtime token provider for the official Visby MCP server.

The token JSON is produced once by ``scripts/visby_oauth.py`` using MCP OAuth
(dynamic client registration + PKCE + refresh grant). This module only reads
that file and mints access tokens server-to-server; it never drives a browser,
a session cookie, a CAPTCHA or 2FA.

Refreshed tokens are cached in process memory and written back to the token
file when the secrets mount is writable: the issuer rotates refresh tokens
single-use, so memory-only caching strands the file's refresh token after a
restart (observed live 2026-12-17). On a read-only mount the write-back is
skipped silently and the in-memory cache still serves the current process.
"""

from __future__ import annotations

import json
import os
import threading
import time
from typing import Any

import httpx

DEFAULT_TOKEN_FILE = "/app/secrets/visby-oauth.json"
TOKEN_FILE_ENV = "VISBY_OAUTH_TOKEN_FILE"
_cache: dict[str, Any] | None = None
_lock = threading.Lock()


class VisbyOAuthError(RuntimeError):
    error_code = "oauth_required"


class VisbyRefreshError(VisbyOAuthError):
    error_code = "oauth_refresh_failed"


def _token_path() -> str:
    return os.environ.get(TOKEN_FILE_ENV) or DEFAULT_TOKEN_FILE


def _load() -> dict[str, Any]:
    path = _token_path()
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError) as exc:
        raise VisbyOAuthError(
            f"Visby OAuth token file is missing or invalid ({path}). "
            "Run python scripts/visby_oauth.py to authorise the MCP server."
        ) from exc
    missing = {"access_token", "refresh_token", "token_endpoint", "client_id"} - payload.keys()
    if missing:
        raise VisbyOAuthError(f"Visby token file is missing fields: {', '.join(sorted(missing))}")
    return payload


def _expired(payload: dict[str, Any]) -> bool:
    expires_at = payload.get("expires_at")
    if not expires_at:
        return False  # unknown lifetime: rely on the client's 401 refresh path
    return float(expires_at) <= time.time() + 30


def _refresh(payload: dict[str, Any]) -> dict[str, Any]:
    # Visby's token endpoint requires the RFC 8707 resource parameter on
    # refresh and rejects requests that also carry a scope (verified live
    # 2026-12-17: resource-only succeeds, scope variants return 400).
    data = {
        "grant_type": "refresh_token",
        "refresh_token": payload["refresh_token"],
        "client_id": payload["client_id"],
        "resource": payload.get("resource") or "https://mcp.visby.ai/mcp",
    }
    try:
        response = httpx.post(payload["token_endpoint"], data=data, timeout=30)
    except httpx.HTTPError as exc:
        raise VisbyRefreshError(f"Visby token refresh failed: {exc}") from exc
    if response.status_code >= 400:
        raise VisbyRefreshError(
            f"Visby token refresh returned HTTP {response.status_code}; "
            "human re-authorisation is required."
        )
    token = response.json()
    access = token.get("access_token")
    if not access:
        raise VisbyRefreshError("Visby token refresh returned no access_token")
    updated = dict(payload)
    updated["access_token"] = access
    updated["refresh_token"] = token.get("refresh_token") or payload["refresh_token"]
    updated["expires_at"] = time.time() + float(token.get("expires_in") or 3600)
    return updated


def _persist(payload: dict[str, Any]) -> None:
    """Best-effort write-back of rotated tokens.

    Visby rotates refresh tokens single-use (verified live 2026-12-17), so a
    refreshed token that only lives in process memory strands the on-disk
    file's refresh token after a restart. Persist when the secrets mount is
    writable; silently keep the in-memory cache when it is read-only.
    """
    path = _token_path()
    tmp = f"{path}.tmp"
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
        os.replace(tmp, path)
    except OSError:
        pass


def visby_token_provider(force_refresh: bool = False) -> str:
    """Return a bearer token for the Visby MCP client, refreshing when needed."""
    global _cache
    with _lock:
        if _cache is None:
            _cache = _load()
        if force_refresh or _expired(_cache):
            _cache = _refresh(_cache)
            _persist(_cache)
        return str(_cache["access_token"])
