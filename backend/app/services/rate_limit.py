"""Per-user chat throttles and token budgets.

Redis is the counter store. Every check fails open: a Redis outage must not
take chat down (the provider's own rate limits still apply). Tests disable the
whole layer with ``chat_rate_limit_enabled=False`` or inject a fake client via
``set_redis``.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import redis
from sqlalchemy import func
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models import ChatMessage, ChatThread

logger = logging.getLogger(__name__)
settings = get_settings()

_client: redis.Redis | None = None
_PREFIX = "ragseo:chat"


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=1.5)
    return _client


def set_redis(client: redis.Redis | None) -> None:
    """Test seam: inject a fake client (or reset with ``None``)."""
    global _client
    _client = client


def _incr_window(key: str, window_seconds: int) -> int:
    client = get_redis()
    value = int(client.incr(key))
    if value == 1:
        client.expire(key, window_seconds)
    return value


def check_message_rate(user_id) -> tuple[bool, int]:
    """Return ``(allowed, retry_after_seconds)`` for a new message."""
    if not settings.chat_rate_limit_enabled:
        return True, 0
    try:
        minute = _incr_window(f"{_PREFIX}:rl:min:{user_id}", 60)
        if minute > settings.chat_rate_limit_per_minute:
            return False, 60
        hour = _incr_window(f"{_PREFIX}:rl:hour:{user_id}", 3600)
        if hour > settings.chat_rate_limit_per_hour:
            return False, 3600
    except Exception as exc:
        logger.warning("Chat rate limit unavailable (failing open): %s", exc)
    return True, 0


def acquire_stream_slot(user_id) -> bool:
    """One in-flight answer per user, so a client cannot fan out LLM calls."""
    if not settings.chat_rate_limit_enabled:
        return True
    key = f"{_PREFIX}:stream:{user_id}"
    ttl = max(int(settings.chat_deadline_seconds) + 30, 60)
    try:
        return bool(get_redis().set(key, "1", nx=True, ex=ttl))
    except Exception as exc:
        logger.warning("Chat stream lock unavailable (failing open): %s", exc)
        return True


def release_stream_slot(user_id) -> None:
    try:
        get_redis().delete(f"{_PREFIX}:stream:{user_id}")
    except Exception as exc:
        logger.warning("Chat stream lock release failed: %s", exc)


def daily_token_usage(db: DBSession, user_id) -> int:
    since = datetime.now(UTC) - timedelta(hours=24)
    total = (
        db.query(func.coalesce(func.sum(ChatMessage.input_tokens + ChatMessage.output_tokens), 0))
        .join(ChatThread, ChatThread.id == ChatMessage.thread_id)
        .filter(
            ChatThread.user_id == user_id,
            ChatMessage.created_at >= since,
        )
        .scalar()
    )
    return int(total or 0)


def check_token_budget(db: DBSession, user_id) -> bool:
    if not settings.chat_rate_limit_enabled:
        return True
    try:
        used = daily_token_usage(db, user_id)
    except Exception as exc:
        logger.warning("Chat token budget check unavailable (failing open): %s", exc)
        return True
    return used < settings.chat_daily_token_budget
