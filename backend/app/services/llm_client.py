"""Anthropic LLM client wrapper with a bounded retry/timeout policy (Fix 5).

Celery runs each agent task under a 600s soft / 900s hard limit. A single
messages.create request therefore gets:
  * a client timeout (llm_timeout_seconds, default 540s) — always below the
    soft limit so one hung request cannot claim a whole default worker slot;
  * a bounded exponential-backoff retry loop (llm_max_retries, default 2)
    for transient faults (429 rate limits, 5xx, connection/timeout errors) —
    capped so the combined worst-case wall time stays under the hard limit.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import TYPE_CHECKING

from app.config import get_settings

if TYPE_CHECKING:
    import anthropic

logger = logging.getLogger(__name__)
settings = get_settings()

_client: anthropic.Anthropic | None = None
_async_client: anthropic.AsyncAnthropic | None = None

# Status codes worth a retry: 429 (rate limit), 5xx (transient server
# faults) and 529 (Anthropic "overloaded", the most common transient error).
# 4xx client errors (bad request, auth, ...) are NOT retried — they will never
# succeed on a second attempt.
_RETRYABLE_STATUS = {429, 500, 502, 503, 504, 529}


# Claude 5.x models (Sonnet/Opus/Haiku 5.5, Fable 5.x) run adaptive thinking
# by default: the response may start with ``thinking`` blocks, and thinking
# tokens count against max_tokens.
_THINKING_MODEL_RE = re.compile(r"^claude-(sonnet|opus|haiku|fable|mythos)-5")


def _thinks_by_default(model: str) -> bool:
    return bool(_THINKING_MODEL_RE.match(model or ""))


def _request_kwargs(model: str, max_tokens: int, effort: str | None) -> dict:
    """max_tokens (plus thinking headroom) and effort for ``model``.

    No temperature/top_p/prefill is ever sent: 5.x models reject them.
    """
    if not _thinks_by_default(model):
        return {"max_tokens": max_tokens}
    kwargs: dict = {"max_tokens": max_tokens + max(0, settings.llm_thinking_headroom_tokens)}
    effort = (effort if effort is not None else settings.llm_effort) or ""
    if effort:
        # Sent as a raw body field so it works on any SDK version.
        kwargs["extra_body"] = {"output_config": {"effort": effort}}
    return kwargs


# Put this marker in a user message right after the large, stable doctrine
# block. Everything before it (plus the system prompt) is sent with
# cache_control, so repeat calls (revisions, repair retries, the Auditor after
# the Writer on the same docs) read it from the prompt cache at ~10% of the
# input price. The marker itself is stripped before sending.
CACHE_BREAK = "\n<!-- ragseo:cache-break -->\n"


def _with_cache_control(system_prompt: str, messages: list[dict]) -> tuple[object, list[dict]]:
    if not any(isinstance(m.get("content"), str) and CACHE_BREAK in m["content"] for m in messages):
        return system_prompt, messages
    out: list[dict] = []
    for message in messages:
        content = message.get("content")
        if isinstance(content, str) and CACHE_BREAK in content:
            head, _, tail = content.partition(CACHE_BREAK)
            blocks = [{"type": "text", "text": head, "cache_control": {"type": "ephemeral"}}]
            tail = tail.replace(CACHE_BREAK, "\n")
            if tail.strip():
                blocks.append({"type": "text", "text": tail})
            out.append({**message, "content": blocks})
        else:
            out.append(message)
    system_blocks = [{"type": "text", "text": system_prompt, "cache_control": {"type": "ephemeral"}}]
    return system_blocks, out


def _response_text(response) -> str:
    """Join the text blocks; skip thinking (and any other) blocks."""
    parts = [
        getattr(block, "text", None) or ""
        for block in (response.content or [])
        if getattr(block, "type", "text") == "text"
    ]
    return "".join(parts)


def _is_retryable(exc: Exception) -> bool:
    from anthropic import APIConnectionError, APIStatusError, APITimeoutError

    if isinstance(exc, (APIConnectionError, APITimeoutError)):
        return True
    if isinstance(exc, APIStatusError):
        return exc.status_code in _RETRYABLE_STATUS
    return False


def get_llm_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        from anthropic import Anthropic

        _client = Anthropic(
            api_key=settings.anthropic_api_key,
            timeout=settings.llm_timeout_seconds,
        )
    return _client


def get_async_llm_client() -> anthropic.AsyncAnthropic:
    global _async_client
    if _async_client is None:
        from anthropic import AsyncAnthropic

        _async_client = AsyncAnthropic(
            api_key=settings.anthropic_api_key,
            timeout=settings.llm_timeout_seconds,
        )
    return _async_client


def call_llm_messages(
    system_prompt: str,
    messages: list[dict],
    model: str | None = None,
    max_tokens: int | None = None,
    timeout: float | None = None,
    effort: str | None = None,
) -> str:
    """Call the model with a full message list (chat history aware)."""
    client = get_llm_client()
    model = model or settings.llm_model
    request_kwargs = _request_kwargs(model, max_tokens or settings.llm_max_tokens, effort)
    system_prompt, messages = _with_cache_control(system_prompt, messages)

    last_error: Exception | None = None
    response = None
    for attempt in range(settings.llm_max_retries + 1):
        try:
            # Streamed even though we only want the final message: a long
            # non-streaming reply can sit silent past the read timeout, while a
            # stream keeps bytes flowing (the timeout then bounds each gap).
            with client.messages.stream(
                model=model,
                system=system_prompt,
                messages=messages,
                **request_kwargs,
                **({"timeout": timeout} if timeout is not None else {}),
            ) as stream:
                response = stream.get_final_message()
            break
        except Exception as exc:
            if not _is_retryable(exc):
                raise
            last_error = exc
            if attempt >= settings.llm_max_retries:
                break
            backoff = settings.llm_retry_backoff_base * (2**attempt)
            logger.warning(
                "LLM call failed (attempt %d/%d): %s — retrying in %.1fs",
                attempt + 1,
                settings.llm_max_retries + 1,
                exc,
                backoff,
            )
            time.sleep(backoff)

    if response is None:
        raise RuntimeError(
            f"LLM call failed after {settings.llm_max_retries + 1} attempts: {last_error}"
        ) from last_error

    if response.stop_reason == "max_tokens":
        raise ValueError(
            f"LLM output truncated at max_tokens={response.usage.output_tokens} "
            "(raise the token budget for this agent)"
        )
    if response.stop_reason == "refusal":
        raise ValueError("LLM declined to answer this request (stop_reason=refusal)")
    text = _response_text(response)
    if not text.strip():
        raise ValueError("LLM returned no text content")
    return text


def call_llm(
    system_prompt: str,
    user_message: str,
    model: str | None = None,
    max_tokens: int | None = None,
) -> str:
    return call_llm_messages(
        system_prompt,
        [{"role": "user", "content": user_message}],
        model=model,
        max_tokens=max_tokens,
    )


async def stream_llm(
    system_prompt: str,
    messages: list[dict],
    model: str | None = None,
    max_tokens: int | None = None,
    timeout: float | None = None,
    usage_out: dict | None = None,
    max_retries: int | None = None,
    deadline_seconds: float | None = None,
    effort: str | None = None,
):
    """Yield text deltas from the model.

    Retries only before the first delta: replaying a partially rendered answer
    would duplicate text in the user's transcript. ``deadline_seconds`` bounds
    the *whole* call (including retries), so an interactive request cannot
    stack several attempts past the user's patience.
    """
    client = get_async_llm_client()
    attempts = (settings.llm_max_retries if max_retries is None else max_retries) + 1
    started = time.monotonic()
    model = model or settings.llm_model
    request_kwargs = _request_kwargs(model, max_tokens or settings.chat_max_tokens, effort)

    for attempt in range(attempts):
        yielded = False
        try:
            async with client.messages.stream(
                model=model,
                system=system_prompt,
                messages=messages,
                **request_kwargs,
                **({"timeout": timeout} if timeout is not None else {}),
            ) as stream:
                # Iterate raw events rather than the `text_stream`
                # helper; filter the text deltas explicitly (this also drops
                # thinking deltas from 5.x models).
                async for event in stream:
                    if event.type != "content_block_delta":
                        continue
                    if getattr(event.delta, "type", None) != "text_delta":
                        continue
                    yielded = True
                    yield event.delta.text
                final = await stream.get_final_message()
                if usage_out is not None:
                    usage_out["model"] = getattr(final, "model", None)
                    usage = getattr(final, "usage", None)
                    if usage is not None:
                        usage_out["input_tokens"] = getattr(usage, "input_tokens", None)
                        usage_out["output_tokens"] = getattr(usage, "output_tokens", None)
            return
        except Exception as exc:
            if yielded or not _is_retryable(exc) or attempt >= attempts - 1:
                raise
            backoff = settings.llm_retry_backoff_base * (2**attempt)
            if deadline_seconds is not None and time.monotonic() - started + backoff >= deadline_seconds:
                raise
            logger.warning(
                "LLM stream failed before first token (attempt %d/%d): %s — retrying in %.1fs",
                attempt + 1,
                attempts,
                exc,
                backoff,
            )
            await asyncio.sleep(backoff)
