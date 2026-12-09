"""Google credential loading: service account or OAuth client + refresh token."""

import json

import pytest
from app.services.google_credentials import GoogleCredentialError, load_google_credentials
from google.oauth2.credentials import Credentials as UserCredentials

SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly"]


def _write(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.fixture
def oauth_client(tmp_path):
    return _write(
        tmp_path / "client.json",
        {
            "client_id": "client-id.apps.googleusercontent.com",
            "client_secret": "client-secret",
            "token_uri": "https://oauth2.googleapis.com/token",
        },
    )


def test_oauth_client_with_refresh_token(oauth_client, tmp_path):
    token = _write(
        tmp_path / "client.json.token.json",
        {
            "token": "stale-access-token",
            "refresh_token": "refresh-token",
            "scope": SCOPES[0],
        },
    )
    creds = load_google_credentials(str(oauth_client), SCOPES, token_path=str(token))
    assert isinstance(creds, UserCredentials)
    assert creds.refresh_token == "refresh-token"
    assert creds.client_id == "client-id.apps.googleusercontent.com"
    assert creds.client_secret == "client-secret"
    assert creds.token_uri == "https://oauth2.googleapis.com/token"
    assert set(creds.scopes or []) == set(SCOPES)


def test_oauth_token_env_override(oauth_client, tmp_path, monkeypatch):
    token = _write(tmp_path / "elsewhere.json", {"refresh_token": "from-env"})
    monkeypatch.setenv("GOOGLE_OAUTH_TOKEN_FILE", str(token))
    creds = load_google_credentials(str(oauth_client), SCOPES)
    assert creds.refresh_token == "from-env"


def test_oauth_missing_token_is_explicit(oauth_client, monkeypatch):
    monkeypatch.delenv("GOOGLE_OAUTH_TOKEN_FILE", raising=False)
    with pytest.raises(GoogleCredentialError, match=r"google_oauth_token\.py"):
        load_google_credentials(str(oauth_client), SCOPES)


def test_oauth_token_without_refresh_is_rejected(oauth_client, tmp_path):
    token = _write(tmp_path / "client.json.token.json", {"token": "access-only"})
    with pytest.raises(GoogleCredentialError, match="refresh_token"):
        load_google_credentials(str(oauth_client), SCOPES, token_path=str(token))


def test_unrecognised_credential_file(tmp_path):
    path = _write(tmp_path / "bad.json", {"api_key": "not-enough"})
    with pytest.raises(GoogleCredentialError, match="neither a service-account key"):
        load_google_credentials(str(path), SCOPES)


def test_web_client_secrets_shape_is_supported(tmp_path):
    client = _write(
        tmp_path / "client.json",
        {"web": {"client_id": "web-id", "client_secret": "web-secret"}},
    )
    token = _write(tmp_path / "token.json", {"refresh_token": "web-refresh"})
    creds = load_google_credentials(str(client), SCOPES, token_path=str(token))
    assert creds.client_id == "web-id"
    assert creds.refresh_token == "web-refresh"
