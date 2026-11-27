"""Google Search Console registry and per-request detail provenance.

The registry holds exact ``siteUrl`` strings. Domain properties
(``sc-domain:example.com``) and URL-prefix properties
(``https://www.example.com/``) are deliberately kept distinct: summing both
double-counts the same traffic. Credentials are referenced by path only.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    Uuid,
    false,
)

from app.database import Base


def _now():
    return datetime.now(UTC)


class GscProperty(Base):
    __tablename__ = "gsc_properties"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    site_url = Column(String(500), nullable=False, unique=True, index=True)
    domain = Column(String(255), nullable=False, index=True)
    credential_ref = Column(String(255))
    enabled = Column(Boolean, nullable=False, default=False, server_default=false())
    is_canonical = Column(Boolean, nullable=False, default=False, server_default=false())
    last_finalized_day = Column(Date)
    last_provisional_day = Column(Date)
    last_success_at = Column(DateTime(timezone=True))
    last_error = Column(String(2000))
    # "metadata" is reserved on declarative classes.
    sync_metadata = Column("metadata", JSON)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    __table_args__ = (UniqueConstraint("site_url", name="uq_gsc_property_site_url"),)


class GscDetailMixin:
    """Columns added to the legacy Search Console detail tables in 0014."""

    property_id = Column(
        Uuid(as_uuid=True), ForeignKey("gsc_properties.id", ondelete="SET NULL"), index=True
    )
    property_ref = Column(String(500), index=True)
    search_type = Column(String(30), nullable=False, default="web", server_default="web")
    aggregation_type = Column(String(30), nullable=False, default="auto", server_default="auto")
    data_state = Column(String(20), nullable=False, default="final", server_default="final")
    is_provisional = Column(Boolean, nullable=False, default=False, server_default=false())
    # Ordered exactly as requested: keys[] must be read in this order.
    dimension_keys = Column(JSON)
    first_incomplete_date = Column(Date)
