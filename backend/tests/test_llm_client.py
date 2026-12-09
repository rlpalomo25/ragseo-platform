"""Retry policy for the shared Anthropic client."""

from types import SimpleNamespace

import httpx
import pytest
from anthropic import APIStatusError

from app.services import llm_client


def _status_error(code: int) -> APIStatusError:
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    response = httpx.Response(code, request=request)
    return APIStatusError("error", response=response, body=None)


@pytest.mark.parametrize("code", [429, 500, 502, 503, 504, 529])
def test_transient_status_codes_are_retried(code):
    assert llm_client._is_retryable(_status_error(code))


@pytest.mark.parametrize("code", [400, 401, 403, 404])
def test_client_errors_are_not_retried(code):
    assert not llm_client._is_retryable(_status_error(code))


def test_overloaded_call_recovers_on_retry(monkeypatch):
    calls = []
    ok = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(text="done")])

    def create(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise _status_error(529)
        return ok

    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    monkeypatch.setattr(llm_client, "get_llm_client", lambda: client)
    monkeypatch.setattr(llm_client.time, "sleep", lambda _s: None)

    assert llm_client.call_llm("system", "hi", max_tokens=16000) == "done"
    assert len(calls) == 2
    assert calls[0]["max_tokens"] == 16000
