"""One-time OAuth consent helper for the GSC/GA4 adapters.

Run this OUTSIDE the app, on a machine whose browser can reach Google. It uses
an OAuth client ID/secret (the "Sign in with Google" style credential) to get a
refresh token; that refresh token is then used by the backend for unattended
server-to-server access. Nothing here scrapes a browser, solves a CAPTCHA or
stores a session cookie.

Two modes:

  # local callback (redirect URI must be registered on the OAuth client)
  python scripts/google_oauth_token.py --port 8080

  # manual code (works even when the callback page cannot be served locally)
  python scripts/google_oauth_token.py --auth-url-only
  # ...approve in a browser, copy the ?code= value from the redirect URL...
  python scripts/google_oauth_token.py --code '<paste-code>'

The output token file is created with mode 0600 and is gitignored.
"""

from __future__ import annotations

import argparse
import http.server
import json
import os
import secrets
import sys
import urllib.parse
import urllib.request
from pathlib import Path

AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URI = "https://oauth2.googleapis.com/token"
DEFAULT_SCOPES = (
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/analytics.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
)


def _default_secrets_dir() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / ".git").exists():
            return parent / "secrets"
    return Path(__file__).resolve().parent.parent / "secrets"


REPO_SECRETS = _default_secrets_dir()


def _load_client(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    if "web" in payload and isinstance(payload["web"], dict):
        payload = payload["web"]
    if "installed" in payload and isinstance(payload["installed"], dict):
        payload = payload["installed"]
    if not payload.get("client_id") or not payload.get("client_secret"):
        raise SystemExit(f"{path} needs client_id and client_secret")
    return payload


def _auth_url(client: dict, scopes: list[str], redirect_uri: str, state: str) -> str:
    query = urllib.parse.urlencode(
        {
            "client_id": client["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(scopes),
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
    )
    return f"{AUTH_URI}?{query}"


def _exchange(client: dict, code: str, redirect_uri: str) -> dict:
    body = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": client["client_id"],
            "client_secret": client["client_secret"],
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    ).encode()
    request = urllib.request.Request(
        client.get("token_uri") or TOKEN_URI,
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def _save(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    print(f"Saved refresh token to {path} (mode 0600).", file=sys.stderr)


def _wait_for_code(port: int, state: str) -> str:
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - stdlib callback signature
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            self.server.code = query.get("code", [None])[0]
            self.server.bad_state = query.get("state", [None])[0] != state
            body = b"Google consent complete. You can close this tab."
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", port), Handler)
    server.code = None
    server.bad_state = False
    try:
        server.handle_request()
    finally:
        server.server_close()
    if server.bad_state:
        raise SystemExit("OAuth state mismatch; refusing to exchange the code.")
    if not server.code:
        raise SystemExit("No authorization code received.")
    return server.code


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--client",
        type=Path,
        default=REPO_SECRETS / "google-oauth-client.json",
        help="OAuth client secrets JSON (default: secrets/google-oauth-client.json)",
    )
    parser.add_argument("--token", type=Path, help="Output token JSON (default: <client>.token.json)")
    parser.add_argument("--scopes", default=",".join(DEFAULT_SCOPES))
    parser.add_argument("--redirect-uri", default="http://localhost:8080/")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--code", help="Authorization code pasted from a manual consent flow")
    parser.add_argument("--auth-url-only", action="store_true", help="Print the consent URL and exit")
    args = parser.parse_args()

    client = _load_client(args.client)
    scopes = [s.strip() for s in args.scopes.split(",") if s.strip()]
    state = secrets.token_urlsafe(24)
    url = _auth_url(client, scopes, args.redirect_uri, state)

    if args.auth_url_only:
        print(url)
        return
    if args.code:
        # Accept either the raw code or the URL-encoded value copied from the
        # browser address bar; urlencode() below will encode it exactly once.
        token = _exchange(client, urllib.parse.unquote(args.code.strip()), args.redirect_uri)
    else:
        print(f"Open this URL in a browser and approve read-only access:\n{url}\n", file=sys.stderr)
        code = _wait_for_code(args.port, state)
        token = _exchange(client, code, args.redirect_uri)
    if not token.get("refresh_token"):
        raise SystemExit("Google returned no refresh_token; check that prompt=consent was used.")
    _save(args.token or Path(f"{args.client}.token.json"), token)


if __name__ == "__main__":
    main()
