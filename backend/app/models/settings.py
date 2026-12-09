"""Admin-controlled workspace settings.

Values are validated before they reach this table. Credentials are never stored
here: source pages may only show references and health status.
"""

from datetime import UTC, datetime

from sqlalchemy import JSON, Column, DateTime, String

from app.database import Base


def _now():
    return datetime.now(UTC)


class AppSetting(Base):
    __tablename__ = "app_settings"

    key = Column(String(100), primary_key=True)
    value = Column(JSON, nullable=False)
    updated_by = Column(String(50), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)
