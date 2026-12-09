"""Retry policy for the shared Anthropic client."""

from types import SimpleNamespace

import httpx
import pytest
from anthropic import APIStatusError
from app.services import llm_client


class _Stream:
    def __init__(self, create, kwargs):
        self._create, self._kwargs = create, kwargs

    def __enter__(self):
        self._response = self._create(**self._kwargs)
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return self._response


def _client_from(create):
    """Fake client whose messages.stream(...) wraps a create-style callable."""
    return SimpleNamespace(
        messages=SimpleNamespace(stream=lambda **kwargs: _Stream(create, kwargs))
    )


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

    monkeypatch.setattr(llm_client, "get_llm_client", lambda: _client_from(create))
    monkeypatch.setattr(llm_client.time, "sleep", lambda _s: None)

    assert llm_client.call_llm("system", "hi", max_tokens=16000) == "done"
    assert len(calls) == 2
    assert calls[0]["max_tokens"] == 16000 + llm_client.settings.llm_thinking_headroom_tokens


def _capture_client(monkeypatch, response):
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        return response

    monkeypatch.setattr(llm_client, "get_llm_client", lambda: _client_from(create))
    return calls


def test_default_model_is_current_sonnet():
    assert llm_client.settings.llm_model == "claude-sonnet-5-5"


def test_thinking_blocks_are_skipped(monkeypatch):
    response = SimpleNamespace(
        stop_reason="end_turn",
        content=[
            SimpleNamespace(type="thinking", thinking="", text=None),
            SimpleNamespace(type="text", text="hello "),
            SimpleNamespace(type="text", text="world"),
        ],
    )
    _capture_client(monkeypatch, response)
    assert llm_client.call_llm("s", "u", model="claude-sonnet-5-5") == "hello world"


def test_refusal_raises(monkeypatch):
    response = SimpleNamespace(stop_reason="refusal", content=[])
    _capture_client(monkeypatch, response)
    with pytest.raises(ValueError, match="refusal"):
        llm_client.call_llm("s", "u", model="claude-sonnet-5-5")


def test_thinking_models_get_headroom_and_effort(monkeypatch):
    monkeypatch.setattr(llm_client.settings, "llm_thinking_headroom_tokens", 16000)
    monkeypatch.setattr(llm_client.settings, "llm_effort", "medium")
    ok = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="x")])
    calls = _capture_client(monkeypatch, ok)
    llm_client.call_llm("s", "u", model="claude-sonnet-5-5", max_tokens=8000)
    assert calls[0]["max_tokens"] == 24000
    assert calls[0]["extra_body"] == {"output_config": {"effort": "medium"}}
    for forbidden in ("temperature", "top_p", "top_k", "thinking"):
        assert forbidden not in calls[0]


def test_older_models_get_plain_request(monkeypatch):
    ok = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="x")])
    calls = _capture_client(monkeypatch, ok)
    llm_client.call_llm("s", "u", model="claude-sonnet-4-6", max_tokens=8000)
    assert calls[0]["max_tokens"] == 8000
    assert "extra_body" not in calls[0]


def test_cache_break_marks_doctrine_prefix(monkeypatch):
    ok = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="x")])
    calls = _capture_client(monkeypatch, ok)
    llm_client.call_llm(
        "sys", "DOCTRINE" + llm_client.CACHE_BREAK + "request", model="claude-sonnet-4-6"
    )
    sent = calls[0]
    assert sent["system"][0]["cache_control"] == {"type": "ephemeral"}
    blocks = sent["messages"][0]["content"]
    assert blocks[0] == {"type": "text", "text": "DOCTRINE", "cache_control": {"type": "ephemeral"}}
    assert blocks[1] == {"type": "text", "text": "request"}


def test_plain_messages_are_untouched(monkeypatch):
    ok = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="x")])
    calls = _capture_client(monkeypatch, ok)
    llm_client.call_llm("sys", "hello", model="claude-sonnet-4-6")
    assert calls[0]["system"] == "sys"
    assert calls[0]["messages"][0]["content"] == "hello"
