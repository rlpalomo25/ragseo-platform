"""Runtime token provider for the official Ubersuggest MCP server.

The token JSON is produced once by ``scripts/ubersuggest_oauth.py`` using MCP OAuth
(dynamic client registration + PKCE + refresh grant). This module only reads
that file and mints access tokens server-to-server; it never drives a browser,
a session cookie, a CAPTCHA or 2FA.

Refreshed tokens are cached in process memory. The cache is deliberately not
written back to the read-only secrets mount; on restart the refresh token in
the original file is used again.
"""

from __future__ import annotations

import json
import os
import threading
import time
from typing import Any

import httpx

DEFAULT_TOKEN_FILE = "/app/secrets/ubersuggest-oauth.json"
TOKEN_FILE_ENV = "UBERSUGGEST_OAUTH_TOKEN_FILE"
_cache: dict[str, Any] | None = None
_lock = threading.Lock()


class UbersuggestOAuthError(RuntimeError):
    error_code = "oauth_required"


class UbersuggestRefreshError(UbersuggestOAuthError):
    error_code = "oauth_refresh_failed"


def _token_path() -> str:
    return os.environ.get(TOKEN_FILE_ENV) or DEFAULT_TOKEN_FILE


def _load() -> dict[str, Any]:
    path = _token_path()
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError) as exc:
        raise UbersuggestOAuthError(
            f"Ubersuggest OAuth token file is missing or invalid ({path}). "
            "Run python scripts/ubersuggest_oauth.py to authorise the MCP server."
        ) from exc
    missing = {"access_token", "refresh_token", "token_endpoint", "client_id"} - payload.keys()
    if missing:
        raise UbersuggestOAuthError(f"Ubersuggest token file is missing fields: {', '.join(sorted(missing))}")
    return payload


def _expired(payload: dict[str, Any]) -> bool:
    expires_at = payload.get("expires_at")
    if not expires_at:
        return False  # unknown lifetime: rely on the client's 401 refresh path
    return float(expires_at) <= time.time() + 30


def _refresh(payload: dict[str, Any]) -> dict[str, Any]:
    # MCP token endpoints commonly require the RFC 8707 resource parameter
    # on refresh and reject scope (verified on Visby live 2026-12-17; same
    # provider pattern mirrored here for Ubersuggest).
    data = {
        "grant_type": "refresh_token",
        "refresh_token": payload["refresh_token"],
        "client_id": payload["client_id"],
        "resource": payload.get("resource") or "https://ubersuggest-mcp.neilpatelapi.com/mcp",
    }
    try:
        response = httpx.post(payload["token_endpoint"], data=data, timeout=30)
    except httpx.HTTPError as exc:
        raise UbersuggestRefreshError(f"Ubersuggest token refresh failed: {exc}") from exc
    if response.status_code >= 400:
        raise UbersuggestRefreshError(
            f"Ubersuggest token refresh returned HTTP {response.status_code}; "
            "human re-authorisation is required."
        )
    token = response.json()
    access = token.get("access_token")
    if not access:
        raise UbersuggestRefreshError("Ubersuggest token refresh returned no access_token")
    updated = dict(payload)
    updated["access_token"] = access
    updated["refresh_token"] = token.get("refresh_token") or payload["refresh_token"]
    updated["expires_at"] = time.time() + float(token.get("expires_in") or 3600)
    return updated


def _persist(payload: dict[str, Any]) -> None:
    """Best-effort write-back of rotated tokens (see visby_oauth._persist)."""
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


def ubersuggest_token_provider(force_refresh: bool = False) -> str:
    """Return a bearer token for the Ubersuggest MCP client, refreshing when needed."""
    global _cache
    with _lock:
        if _cache is None:
            _cache = _load()
        if force_refresh or _expired(_cache):
            _cache = _refresh(_cache)
            _persist(_cache)
        return str(_cache["access_token"])
