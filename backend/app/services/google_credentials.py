"""Credentials for the two Google adapters.

Two unattended flows are supported, both using official Google libraries:

* a service-account JSON key (the default and preferred flow);
* an OAuth client ID/secret plus a refresh token obtained once with
  ``scripts/google_oauth_token.py``.

The second flow still does all token minting server-to-server. The browser
consent happens exactly once, outside request handling, and only the resulting
refresh token is stored. No API keys, no scraped cookies, no interactive code
in the running app.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from typing import Any

from google.auth.credentials import Credentials
from google.oauth2.credentials import Credentials as UserCredentials


class GoogleCredentialError(RuntimeError):
    """Raised when a credential file cannot produce read-only credentials."""


def _read_json(path: str, label: str) -> dict[str, Any]:
    if not path or not os.path.isfile(path):
        raise GoogleCredentialError(f"{label} file is missing: {path!r}")
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError) as exc:
        raise GoogleCredentialError(f"Could not read {label} file {path!r}: {exc}") from exc
    if not isinstance(payload, dict):
        raise GoogleCredentialError(f"{label} file {path!r} must contain a JSON object")
    return payload


def load_google_credentials(
    path: str,
    scopes: Iterable[str],
    *,
    token_path: str | None = None,
) -> Credentials:
    """Return read-only Google credentials from a service account or OAuth client.

    Token-file resolution order: explicit ``token_path``, ``GOOGLE_OAUTH_TOKEN_FILE``,
    then ``<client-file>.token.json`` next to the client secrets file.
    """
    scope_list = list(scopes)
    payload = _read_json(path, "Google credential")
    # Google's downloaded client_secrets.json nests the fields under "web" or
    # "installed"; accept that shape as well as the flat one used by our mount.
    for key in ("web", "installed"):
        nested = payload.get(key)
        if isinstance(nested, dict) and "client_id" in nested:
            payload = nested
            break
    if payload.get("type") == "service_account":
        from google.oauth2 import service_account

        return service_account.Credentials.from_service_account_info(
            payload, scopes=scope_list
        )

    client_id = payload.get("client_id")
    client_secret = payload.get("client_secret")
    if not client_id or not client_secret:
        raise GoogleCredentialError(
            f"{path!r} is neither a service-account key nor an OAuth client "
            "(expected 'type': 'service_account' or 'client_id'/'client_secret')"
        )

    resolved_token = (
        token_path
        or os.environ.get("GOOGLE_OAUTH_TOKEN_FILE")
        or f"{path}.token.json"
    )
    try:
        token = _read_json(resolved_token, "OAuth refresh token")
    except GoogleCredentialError as exc:
        raise GoogleCredentialError(
            f"{exc}. Run python scripts/google_oauth_token.py once to grant consent."
        ) from exc
    refresh_token = token.get("refresh_token")
    if not refresh_token:
        raise GoogleCredentialError(
            f"No refresh_token in {resolved_token!r}. Run "
            "python scripts/google_oauth_token.py once to grant consent."
        )
    granted = token.get("scope")
    if isinstance(granted, str):
        granted = granted.split()
    return UserCredentials(
        token=token.get("token") or None,
        refresh_token=refresh_token,
        token_uri=payload.get("token_uri") or "https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=granted or scope_list,
    )
