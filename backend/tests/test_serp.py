"""SERP reporting surface: source status, runs, refresh and webhook dispatch."""

import httpx

from app.config import get_settings
from tests.conftest import login

WEBHOOK_URL = "https://n8n.yourbrandagents.com/webhook/SERP-data-collection-n8n"


class _FakeResponse:
    status_code = 200
    text = "{}"

    def raise_for_status(self) -> None:
        return None


def _install_fake_post(monkeypatch) -> list[dict]:
    calls: list[dict] = []

    def fake_post(url, *, json=None, timeout=None):
        calls.append({"url": url, "json": json})
        return _FakeResponse()

    monkeypatch.setattr(httpx, "post", fake_post)
    return calls


def test_serp_collect_posts_keywords_to_the_webhook(client, admin_user, monkeypatch):
    calls = _install_fake_post(monkeypatch)
    monkeypatch.setattr(get_settings(), "serp_webhook_url", WEBHOOK_URL)

    assert login(client, "testadmin", "adminpass").status_code == 200
    response = client.post("/api/serp/collect", json={"keywords": ["gutter guards", "micro mesh gutter guard"]})

    assert response.status_code == 200
    assert response.json() == {
        "delivered": True,
        "keywords": ["gutter guards", "micro mesh gutter guard"],
    }
    assert calls == [
        {
            "url": WEBHOOK_URL,
            "json": {"keywords": ["gutter guards", "micro mesh gutter guard"]},
        }
    ]


def test_serp_collect_trims_and_dedupes_keywords(client, admin_user, monkeypatch):
    calls = _install_fake_post(monkeypatch)
    monkeypatch.setattr(get_settings(), "serp_webhook_url", WEBHOOK_URL)

    assert login(client, "testadmin", "adminpass").status_code == 200
    response = client.post("/api/serp/collect", json={"keywords": ["  gutter guards  ", "", "gutter guards", "micro mesh"]})

    assert response.status_code == 200
    assert response.json()["keywords"] == ["gutter guards", "micro mesh"]
    assert calls[0]["json"] == {"keywords": ["gutter guards", "micro mesh"]}


def test_serp_collect_requires_admin(client, test_user, admin_user, monkeypatch):
    _install_fake_post(monkeypatch)
    monkeypatch.setattr(get_settings(), "serp_webhook_url", WEBHOOK_URL)

    assert login(client, "testwriter", "secret123").status_code == 200
    assert client.post("/api/serp/collect", json={"keywords": ["gutter guards"]}).status_code == 403

    assert login(client, "testadmin", "adminpass").status_code == 200
    assert client.post("/api/serp/collect", json={"keywords": ["gutter guards"]}).status_code == 200


def test_serp_collect_rejects_empty_keyword_list(client, admin_user, monkeypatch):
    _install_fake_post(monkeypatch)
    monkeypatch.setattr(get_settings(), "serp_webhook_url", WEBHOOK_URL)

    assert login(client, "testadmin", "adminpass").status_code == 200
    response = client.post("/api/serp/collect", json={"keywords": ["   "]})

    assert response.status_code == 422
