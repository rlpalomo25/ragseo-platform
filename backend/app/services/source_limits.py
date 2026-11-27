"""Shared rate limits and locks for external-source workers.

Redis is the source of truth when available (all Celery workers share it). If a
development container has no broker, the limiter falls back to process-local
counters so adapters and tests remain usable without a Redis dependency.
"""

import contextlib
import time
import uuid

import redis
from redis.exceptions import RedisError

from app.config import get_settings

_RELEASE_LOCK = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""


class SourceLimiter:
    def __init__(self, redis_url: str | None = None):
        self._redis_url = redis_url if redis_url is not None else get_settings().redis_url
        self._client: redis.Redis | None = None
        self._counts: dict[str, tuple[float, int]] = {}
        self._locks: dict[str, tuple[str, float]] = {}

    @property
    def client(self) -> redis.Redis | None:
        if self._client is None:
            try:
                client = redis.from_url(self._redis_url, socket_connect_timeout=0.2, socket_timeout=0.2)
                client.ping()
            except RedisError:
                return None
            self._client = client
        return self._client

    def allow(self, bucket: str, limit: int, window_seconds: int = 60) -> bool:
        """Fixed-window counter; one grant per request. ``limit <= 0`` denies."""
        if limit <= 0:
            return False
        client = self.client
        if client is not None:
            try:
                key = f"seo:limit:{bucket}:{int(time.time() // window_seconds)}"
                pipe = client.pipeline()
                pipe.incr(key)
                pipe.expire(key, window_seconds + 5, nx=True)
                count = int(pipe.execute()[0])
                return count <= limit
            except RedisError:
                pass  # Degrade to the local counter rather than blocking a sync.

        now = time.monotonic()
        window = int(now // window_seconds)
        local_key = f"{bucket}:{window}"
        started, count = self._counts.get(local_key, (now, 0))
        if now - started >= window_seconds:
            started, count = now, 0
        count += 1
        self._counts[local_key] = (started, count)
        # Bound memory in long-lived processes.
        if len(self._counts) > 1000:
            self._counts = {
                k: v for k, v in self._counts.items() if now - v[0] < window_seconds * 2
            }
        return count <= limit

    def acquire_lock(self, name: str, ttl_seconds: int = 60) -> str | None:
        """Returns an opaque token that must be passed to ``release_lock``."""
        token = uuid.uuid4().hex
        client = self.client
        if client is not None:
            try:
                if client.set(f"seo:lock:{name}", token, nx=True, ex=ttl_seconds):
                    return token
                return None
            except RedisError:
                pass

        now = time.monotonic()
        current = self._locks.get(name)
        if current and current[1] > now:
            return None
        self._locks[name] = (token, now + ttl_seconds)
        return token

    def release_lock(self, name: str, token: str) -> None:
        client = self.client
        if client is not None:
            try:
                client.eval(_RELEASE_LOCK, 1, f"seo:lock:{name}", token)
            except RedisError:
                pass
        current = self._locks.get(name)
        if current and current[0] == token:
            self._locks.pop(name, None)

    def reset(self) -> None:
        """Test helper: drop process-local state without touching shared Redis."""
        self._counts.clear()
        self._locks.clear()

    @contextlib.contextmanager
    def lock(self, name: str, ttl_seconds: int = 60):
        token = self.acquire_lock(name, ttl_seconds)
        try:
            yield token is not None
        finally:
            if token:
                self.release_lock(name, token)


limiter = SourceLimiter()


def allow_request(
    source: str,
    *,
    limit: int,
    window_seconds: int = 60,
    scope: str = "global",
    ref: str | None = None,
) -> bool:
    bucket = f"{source}:{scope}:{ref or 'all'}"
    return limiter.allow(bucket, limit, window_seconds)


def source_lock(source: str, key: str, ttl_seconds: int = 60):
    return limiter.lock(f"{source}:{key}", ttl_seconds)
