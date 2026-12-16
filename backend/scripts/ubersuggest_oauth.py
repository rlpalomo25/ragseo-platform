"""One-time MCP OAuth consent for the official Ubersuggest MCP server.

Uses the endpoints advertised by the server's OAuth metadata (RFC 8414 /
MCP 2025-06-18): dynamic client registration (RFC 7591), PKCE S256, the
authorization-code grant, and the refresh token grant. The browser step is a
human approving "Access Ubersuggest MCP tools" on Ubersuggest's own screen; this script
never automates a browser, a session cookie, a CAPTCHA or 2FA.

Usage from the repo root:

  # 1. register a client, print the consent URL and save the pending PKCE state
  docker run -i --rm --entrypoint python \\
    -v "$PWD/backend/scripts:/scripts:ro" -v "$PWD/secrets:/app/secrets" \\
    ragseo-platform-backend:latest /scripts/ubersuggest_oauth.py --auth-url-only

  # 2. approve in a browser, copy the ?code= value from the redirect URL
  docker run -i --rm --entrypoint python \\
    -v "$PWD/backend/scripts:/scripts:ro" -v "$PWD/secrets:/app/secrets" \\
    ragseo-platform-backend:latest /scripts/ubersuggest_oauth.py --code 'PASTE_CODE'
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_METADATA = "https://ubersuggest-mcp.neilpatelapi.com/.well-known/oauth-authorization-server"
RESOURCE = "https://ubersuggest-mcp.neilpatelapi.com/mcp"
SCOPE = "profile domain keywords serp backlinks utility"
REDIRECT_URI = "http://localhost:8081/"
TOKEN_FILE = Path("/app/secrets/ubersuggest-oauth.json")


def _get_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "ragseo-platform/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def _post(url: str, data: dict, *, headers: dict | None = None) -> dict:
    body = urllib.parse.urlencode(data).encode()
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "User-Agent": "ragseo-platform/1.0",
            **(headers or {}),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:500]
        raise SystemExit(f"HTTP {exc.code} from {url}: {detail}") from exc


def _save(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    print(f"Saved {path} (mode 0600).", file=sys.stderr)


def _pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=")
    return verifier, challenge.decode()


def _discover(metadata_url: str) -> dict:
    meta = _get_json(metadata_url)
    for key in ("authorization_endpoint", "token_endpoint", "registration_endpoint"):
        if not meta.get(key):
            raise SystemExit(f"OAuth metadata at {metadata_url} has no {key}")
    return meta


def _register(meta: dict, name: str) -> dict:
    payload = {
        "client_name": name,
        "redirect_uris": [REDIRECT_URI],
        "token_endpoint_auth_method": "none",
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "scope": SCOPE,
    }
    request = urllib.request.Request(
        meta["registration_endpoint"],
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "ragseo-platform/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:600]
        raise SystemExit(f"Client registration returned HTTP {exc.code}: {detail}") from exc


def _auth_url(meta: dict, client_id: str, challenge: str, state: str) -> str:
    query = urllib.parse.urlencode(
        {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": REDIRECT_URI,
            "scope": SCOPE,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "resource": RESOURCE,
        }
    )
    return f"{meta['authorization_endpoint']}?{query}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", default=DEFAULT_METADATA)
    parser.add_argument("--client-name", default="ragseo-platform")
    parser.add_argument("--token-file", type=Path, default=TOKEN_FILE)
    parser.add_argument("--auth-url-only", action="store_true")
    parser.add_argument("--code", help="Authorization code pasted from the redirect URL")
    args = parser.parse_args()

    pending_path = Path(f"{args.token_file}.pending.json")

    if args.code:
        try:
            with pending_path.open(encoding="utf-8") as handle:
                pending = json.load(handle)
        except (OSError, ValueError) as exc:
            raise SystemExit(f"Pending OAuth state is missing at {pending_path}; run --auth-url-only first") from exc
        meta = _discover(args.metadata)
        data = {
            "grant_type": "authorization_code",
            "code": urllib.parse.unquote(args.code.strip()),
            "redirect_uri": pending["redirect_uri"],
            "client_id": pending["client_id"],
            "code_verifier": pending["code_verifier"],
            "resource": RESOURCE,
        }
        try:
            token = _post(meta["token_endpoint"], data)
        except SystemExit:
            # Some servers reject the RFC 8707 resource parameter on the token
            # exchange even though they require it on /authorize.
            data.pop("resource")
            token = _post(meta["token_endpoint"], data)
        token.update(
            {
                "client_id": pending["client_id"],
                "token_endpoint": meta["token_endpoint"],
                "scope": SCOPE,
                "resource": RESOURCE,
            }
        )
        _save(args.token_file, token)
        pending_path.unlink(missing_ok=True)
        print("Ubersuggest MCP is authorised. Keep UBERSUGGEST_ENABLED=false until terms approval is recorded.")
        return

    meta = _discover(args.metadata)
    registered = _register(meta, args.client_name)
    client_id = registered.get("client_id")
    if not client_id:
        raise SystemExit(f"Registration response had no client_id: {registered}")
    verifier, challenge = _pkce()
    state = secrets.token_urlsafe(24)
    _save(
        pending_path,
        {
            "client_id": client_id,
            "code_verifier": verifier,
            "state": state,
            "redirect_uri": REDIRECT_URI,
            "token_endpoint": meta["token_endpoint"],
        },
    )
    url = _auth_url(meta, client_id, challenge, state)
    print(url)


if __name__ == "__main__":
    main()
