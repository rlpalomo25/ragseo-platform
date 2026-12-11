"""Admin-controlled settings with code defaults and validated DB overrides.

The service never stores secrets. Source status is derived from the same
backend flags and connection registries the adapters use, so Settings cannot
drift into a second source of truth.
"""

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, text
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.external import SourceConnection
from app.models.ga4 import Ga4Connection
from app.models.gsc import GscProperty
from app.models.job import AgentJob
from app.models.settings import AppSetting
from app.models.user import Session as UserSession
from app.models.user import User
from app.services.audit import log_audit

SECTIONS = ("general", "reporting", "workflow", "accessibility")

DEFAULTS: dict[str, dict[str, Any]] = {
    "general": {
        "workspace_label": "Control Room",
        "time_zone": "UTC",
        "date_format": "ISO",
        "week_start": "Monday",
        "landing_page": "/",
    },
    "reporting": {
        "gsc_property": "https://mastershield.com/",
        "ga4_property": "383347520",
        "range_key": "30d",
        "ga4_tab": "overview",
        "data_state": "final",
    },
    "workflow": {
        "job_mode": "new",
        "doctrine_search": "semantic",
        "tone": "neutral",
        "target_word_count": 1200,
        "internal_link_target": 3,
    },
    "accessibility": {
        "theme": "dark",
        "density": "comfortable",
        "font_scale": 100,
        "motion": "system",
    },
}

OPTIONS: dict[str, dict[str, list[Any]]] = {
    "time_zone": [
        "UTC",
        "America/Chicago",
        "America/New_York",
        "America/Los_Angeles",
        "Europe/London",
        "Europe/Berlin",
    ],
    "date_format": ["ISO", "DMY", "MDY"],
    "week_start": ["Monday", "Sunday"],
    "landing_page": ["/", "/calendar", "/docs", "/jobs", "/reporting/google-analytics"],
    "range_key": ["30d", "3mo", "6mo"],
    "ga4_tab": ["overview", "traffic-acquisition", "landing-pages", "audience-device"],
    "data_state": ["final", "provisional"],
    "job_mode": ["new", "rewrite"],
    "doctrine_search": ["semantic", "keyword"],
    "tone": ["neutral", "practical", "technical"],
    "density": ["comfortable", "compact"],
    "font_scale": [100, 110, 125],
    "motion": ["system", "reduce"],
}

SOURCE_LABELS = {
    "gsc": "Google Search Console",
    "ga4": "Google Analytics 4",
    "serp": "SERP (Google Drive)",
    "visby": "Visby",
    "ahrefs": "Ahrefs",
    "serper": "Serper.dev",
    "alsoasked": "AlsoAsked",
    "ubersuggest": "Ubersuggest",
}

APPROVAL_FLAGS = {
    "gsc": None,
    "ga4": None,
    "serp": None,
    "visby": "visby_storage_approved",
    "ahrefs": "ahrefs_mirror_approved",
    "serper": "serper_storage_approved",
    "alsoasked": "alsoasked_storage_approved",
    "ubersuggest": "ubersuggest_terms_approved",
}


class SettingsValidationError(ValueError):
    """A settings write failed validation and must not be persisted."""


def _iso(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None


def _truncate(value: Any, limit: int = 240) -> str | None:
    if not value:
        return None
    text_value = str(value)
    return text_value if len(text_value) <= limit else f"{text_value[:limit]}…"


def _overrides(db: DBSession) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for row in db.query(AppSetting).all():
        section, _, key = row.key.partition(".")
        if section in DEFAULTS and key in DEFAULTS[section]:
            result.setdefault(section, {})[key] = row.value
    return result


def _values(db: DBSession) -> dict[str, dict[str, Any]]:
    overrides = _overrides(db)
    return {section: {**defaults, **overrides.get(section, {})} for section, defaults in DEFAULTS.items()}


def _valid_time_zone(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


def _clean(db: DBSession, section: str, key: str, value: Any) -> Any:
    allowed = OPTIONS.get(key, [])
    if section == "general":
        if key == "workspace_label":
            if not isinstance(value, str) or not 0 < len(value.strip()) <= 60:
                raise SettingsValidationError("workspace_label must be 1-60 characters")
            return value.strip()
        if key == "time_zone" and _valid_time_zone(value):
            return value
        if key in ("date_format", "week_start", "landing_page") and value in allowed:
            return value
    if section == "reporting":
        if key == "gsc_property":
            row = (
                db.query(GscProperty)
                .filter(GscProperty.site_url == value, GscProperty.enabled.is_(True))
                .one_or_none()
            )
            if row is not None:
                return value
        if key == "ga4_property":
            row = (
                db.query(Ga4Connection)
                .filter(Ga4Connection.property_id == str(value), Ga4Connection.enabled.is_(True))
                .one_or_none()
            )
            if row is not None:
                return str(value)
        if key in ("range_key", "ga4_tab", "data_state") and value in allowed:
            return value
    if section == "workflow":
        if key in ("job_mode", "doctrine_search", "tone") and value in allowed:
            return value
        if (
            key in ("target_word_count", "internal_link_target")
            and isinstance(value, int)
            and not isinstance(value, bool)
        ):
            low, high = (300, 6000) if key == "target_word_count" else (0, 12)
            if low <= value <= high:
                return value
    if section == "accessibility":
        if key in ("theme", "density", "motion") and value in allowed:
            return value
        if (
            key == "font_scale"
            and isinstance(value, int)
            and not isinstance(value, bool)
            and value in allowed
        ):
            return value
    raise SettingsValidationError(f"Invalid value for {section}.{key}: {value!r}")


def validate_section(db: DBSession, section: str, values: dict[str, Any]) -> dict[str, Any]:
    if section not in SECTIONS:
        raise SettingsValidationError(f"Unsupported settings section: {section}")
    unknown = sorted(set(values) - set(DEFAULTS[section]))
    if unknown:
        raise SettingsValidationError(f"Unknown setting(s): {', '.join(unknown)}")
    return {key: _clean(db, section, key, value) for key, value in values.items()}


def _connection_status(row: Any, *, source: str) -> dict[str, Any]:
    item: dict[str, Any] = {
        "ref": row.site_url if source == "gsc" else getattr(row, "external_ref", None) or row.property_id,
        "domain": row.domain,
        "enabled": bool(row.enabled),
        "last_success_at": _iso(row.last_success_at),
        "last_error": _truncate(row.last_error),
    }
    if hasattr(row, "is_canonical"):
        item["is_canonical"] = bool(row.is_canonical)
    if hasattr(row, "quota_snapshot") and row.quota_snapshot:
        item["quota"] = row.quota_snapshot
    return item


def source_status(db: DBSession) -> list[dict[str, Any]]:
    settings = get_settings()
    rows: list[dict[str, Any]] = []
    for source, label in SOURCE_LABELS.items():
        if source == "gsc":
            connections = db.query(GscProperty).order_by(GscProperty.site_url).all()
        elif source == "ga4":
            connections = db.query(Ga4Connection).order_by(Ga4Connection.property_id).all()
        else:
            connections = (
                db.query(SourceConnection)
                .filter(SourceConnection.source == source)
                .order_by(SourceConnection.external_ref)
                .all()
            )
        flag = APPROVAL_FLAGS[source]
        rows.append(
            {
                "key": source,
                "label": label,
                "enabled": settings.source_enabled(source),
                "approved": settings.source_approved(source),
                "approval_flag": flag,
                "requires_written_approval": flag is not None,
                "connections": [_connection_status(row, source=source) for row in connections],
            }
        )
    return rows


def system_status(db: DBSession) -> dict[str, Any]:
    settings = get_settings()
    now = datetime.now(UTC)
    database = "ok" if db.execute(text("SELECT 1")).scalar_one() == 1 else "unknown"
    return {
        "api": "ok",
        "database": database,
        "redis_configured": bool(settings.redis_url),
        "queued_jobs": db.query(func.count(AgentJob.id)).filter(AgentJob.status == "running").scalar() or 0,
        "active_sessions": (
            db.query(func.count(UserSession.id)).filter(UserSession.expires_at > now).scalar() or 0
        ),
        "llm_model": settings.llm_model,
        "embedding_provider": settings.embedding_provider,
        "version": "0.1.0",
        "note": "Read-only status. Kill switches and credentials stay in backend configuration.",
    }


def settings_document(db: DBSession) -> dict[str, Any]:
    settings = get_settings()
    return {
        "product": {
            "name": "Hephaestus: SEO Engine",
            "logo": "/hephaestus-seo-engine-logo.jpg",
            "version": "0.1.0",
        },
        "values": _values(db),
        "options": OPTIONS,
        "sources": source_status(db),
        "system": system_status(db),
        "runtime": {
            "llm_model": settings.llm_model,
            "embedding_provider": settings.embedding_provider,
        },
        "note": (
            "Admin-only settings. Source kill switches and approval flags are backend config "
            "and are shown read-only. Display preferences are stored in this browser."
        ),
    }


def save_section(db: DBSession, *, section: str, values: dict[str, Any], admin: User) -> dict[str, Any]:
    cleaned = validate_section(db, section, values)
    current = _values(db)[section]
    changes: list[str] = []
    for key, value in cleaned.items():
        stored = db.query(AppSetting).filter(AppSetting.key == f"{section}.{key}").one_or_none()
        if stored is None:
            stored = AppSetting(key=f"{section}.{key}", value=value)
            db.add(stored)
        else:
            stored.value = value
        stored.updated_by = admin.username
        stored.updated_at = datetime.now(UTC)
        if current.get(key) != value:
            changes.append(f"{key} {current.get(key)!r} -> {value!r}")

    log_audit(
        db,
        user=admin,
        action="settings.update",
        route="/api/settings",
        detail=(
            f"settings.{section}: " + "; ".join(changes) if changes else f"settings.{section}: no change"
        ),
        status_code=200,
    )
    db.commit()
    return {**current, **cleaned}
