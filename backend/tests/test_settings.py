"""Admin settings: defaults, validation, audit trail and read-only source status."""

from app.models.audit import AuditLog
from app.models.external import SourceConnection
from app.models.ga4 import Ga4Connection
from app.models.gsc import GscProperty
from app.models.settings import AppSetting

from tests.conftest import login


def _admin(client):
    assert login(client, "testadmin", "adminpass").status_code == 200


def test_settings_are_admin_only(client, admin_user, test_user):
    assert login(client, "testwriter", "secret123").status_code == 200
    assert client.get("/api/settings").status_code == 403
    assert client.patch("/api/settings", json={"section": "general", "values": {}}).status_code == 403

    _admin(client)
    assert client.get("/api/settings").status_code == 200


def test_defaults_validated_patch_and_audit(client, admin_user, db_session):
    _admin(client)
    document = client.get("/api/settings").json()
    assert document["product"]["name"] == "Hephaestus: SEO Engine"
    assert document["values"]["general"]["time_zone"] == "UTC"
    assert document["values"]["reporting"]["data_state"] == "final"

    response = client.patch(
        "/api/settings",
        json={
            "section": "general",
            "values": {
                "workspace_label": "Control Room",
                "time_zone": "America/Chicago",
                "date_format": "DMY",
                "week_start": "Monday",
                "landing_page": "/calendar",
            },
        },
    )
    assert response.status_code == 200
    assert response.json()["values"]["time_zone"] == "America/Chicago"

    again = client.get("/api/settings").json()
    assert again["values"]["general"]["landing_page"] == "/calendar"
    assert db_session.query(AppSetting).count() == 5
    audit = db_session.query(AuditLog).filter(AuditLog.action == "settings.update").one()
    assert "time_zone" in audit.detail

    bad = client.patch(
        "/api/settings",
        json={"section": "general", "values": {"date_format": "NOT-A-FORMAT"}},
    )
    assert bad.status_code == 422
    assert db_session.query(AppSetting).count() == 5


def test_reporting_choices_validate_against_enabled_properties(client, admin_user, db_session):
    db_session.add(
        GscProperty(
            site_url="https://mastershield.com/",
            domain="mastershield.com",
            enabled=True,
            is_canonical=True,
        )
    )
    db_session.add(
        Ga4Connection(
            property_id="383347520",
            domain="mastershield.com",
            enabled=True,
            is_canonical=True,
            time_zone="America/Chicago",
        )
    )
    db_session.commit()

    _admin(client)
    good = client.patch(
        "/api/settings",
        json={
            "section": "reporting",
            "values": {
                "gsc_property": "https://mastershield.com/",
                "ga4_property": "383347520",
                "range_key": "3mo",
                "ga4_tab": "traffic-acquisition",
                "data_state": "final",
            },
        },
    )
    assert good.status_code == 200

    bad = client.patch(
        "/api/settings",
        json={"section": "reporting", "values": {"ga4_property": "000000000"}},
    )
    assert bad.status_code == 422


def test_sources_are_read_only_and_never_return_credentials(client, admin_user, db_session, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "ahrefs_mirror_approved", False)
    db_session.add(
        SourceConnection(
            source="ahrefs",
            external_ref="mirror-account",
            domain="mastershield.com",
            credential_ref="secrets/ahrefs.json",
            enabled=False,
        )
    )
    db_session.commit()

    _admin(client)
    payload = client.get("/api/settings/sources").json()
    assert {row["key"] for row in payload["sources"]} == {
        "gsc",
        "ga4",
        "serp",
        "visby",
        "ahrefs",
        "serper",
        "alsoasked",
        "ubersuggest",
    }
    ahrefs = next(row for row in payload["sources"] if row["key"] == "ahrefs")
    assert ahrefs["approval_flag"] == "ahrefs_mirror_approved"
    assert ahrefs["approved"] is False
    assert "credential_ref" not in str(payload)
    assert "secrets/ahrefs.json" not in str(payload)

    blocked = client.patch(
        "/api/settings",
        json={"section": "sources", "values": {"ahrefs": True}},
    )
    assert blocked.status_code == 422


def test_system_status_is_read_only(client, admin_user):
    _admin(client)
    payload = client.get("/api/settings/system").json()
    assert payload["api"] == "ok"
    assert payload["database"] == "ok"
    assert payload["version"] == "0.1.0"
    assert "redis_url" not in payload
