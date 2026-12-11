"""Small, backend-only client for the Serper Google SERP API."""

from __future__ import annotations

from typing import Any

import httpx

from app.config import get_settings


class SerperError(RuntimeError):
    """A user-safe Serper failure with an optional HTTP status."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status
        self.error_code = f"http_{status}" if status else "serper_error"


class SerperClient:
    def __init__(self, settings=None, transport=None):
        self.settings = settings or get_settings()
        self._client = httpx.Client(
            base_url=self.settings.serper_api_url.rstrip("/"),
            headers={
                "X-API-KEY": self.settings.serper_api_key,
                "Content-Type": "application/json",
            },
            timeout=self.settings.serper_timeout_seconds,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def search(
        self,
        query: str,
        *,
        language: str = "en",
        region: str = "us",
        num: int = 10,
    ) -> dict[str, Any]:
        if not self.settings.serper_api_key:
            raise SerperError("Serper API key is not configured.")
        response = self._client.post(
            "/search",
            json={
                "q": query,
                "hl": language,
                "gl": region,
                "num": max(1, min(num, 100)),
            },
        )
        if response.status_code >= 400:
            detail = response.text[:300]
            raise SerperError(
                f"Serper request failed ({response.status_code}): {detail}", response.status_code
            )
        payload = response.json()
        if not isinstance(payload, dict):
            raise SerperError("Serper returned an invalid response.")
        return payload
