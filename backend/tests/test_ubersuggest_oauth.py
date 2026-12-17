"""Ubersuggest MCP token provider: file load, refresh, explicit failures."""

import json
import time

import pytest
from app.services import ubersuggest_oauth
from app.services.ubersuggest_oauth import UbersuggestOAuthError, ubersuggest_token_provider


@pytest.fixture(autouse=True)
def isolated_token(monkeypatch, tmp_path):
    path = tmp_path / "ubersuggest-oauth.json"
    monkeypatch.setenv("UBERSUGGEST_OAUTH_TOKEN_FILE", str(path))
    monkeypatch.setattr(ubersuggest_oauth, "_cache", None)
    return path


def test_returns_valid_access_token(isolated_token):
    isolated_token.write_text(
        json.dumps(
            {
                "access_token": "access",
                "refresh_token": "refresh",
                "client_id": "client",
                "token_endpoint": "https://ubersuggest-mcp.neilpatelapi.com/token",
                "expires_at": time.time() + 3600,
            }
        ),
        encoding="utf-8",
    )
    assert ubersuggest_token_provider() == "access"


def test_refreshes_expired_token(isolated_token, monkeypatch):
    isolated_token.write_text(
        json.dumps(
            {
                "access_token": "stale",
                "refresh_token": "refresh",
                "client_id": "client",
                "token_endpoint": "https://ubersuggest-mcp.neilpatelapi.com/token",
                "expires_at": time.time() - 10,
            }
        ),
        encoding="utf-8",
    )
    seen = {}

    class Response:
        status_code = 200

        def json(self):
            return {"access_token": "fresh", "refresh_token": "rotated", "expires_in": 3600}

    def fake_post(url, *, data, timeout):
        seen["url"] = url
        seen["data"] = data
        return Response()

    monkeypatch.setattr(ubersuggest_oauth.httpx, "post", fake_post)
    assert ubersuggest_token_provider() == "fresh"
    assert seen["data"]["grant_type"] == "refresh_token"
    assert seen["data"]["resource"].startswith("https://")
    assert "scope" not in seen["data"]  # token endpoint rejects scope+resource (live-verified)
    assert seen["data"]["refresh_token"] == "refresh"
    assert ubersuggest_token_provider() == "fresh"
    assert seen["data"]["refresh_token"] == "refresh"  # cache, no second call
    persisted = json.loads(isolated_token.read_text())
    assert persisted["refresh_token"] == "rotated"  # write-back survives restarts


def test_missing_token_is_actionable(isolated_token):
    with pytest.raises(UbersuggestOAuthError, match=r"ubersuggest_oauth\.py"):
        ubersuggest_token_provider()


def test_force_refresh_on_401(monkeypatch, isolated_token):
    isolated_token.write_text(
        json.dumps(
            {
                "access_token": "access",
                "refresh_token": "refresh",
                "client_id": "client",
                "token_endpoint": "https://ubersuggest-mcp.neilpatelapi.com/token",
            }
        ),
        encoding="utf-8",
    )
    calls = []

    class Response:
        status_code = 200

        def json(self):
            return {"access_token": "rotated-access"}

    def fake_post(url, *, data, timeout):
        calls.append(data)
        return Response()

    monkeypatch.setattr(ubersuggest_oauth.httpx, "post", fake_post)
    assert ubersuggest_token_provider(force_refresh=True) == "rotated-access"
    assert len(calls) == 1
