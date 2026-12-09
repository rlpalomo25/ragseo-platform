"""DataForSEO pulls, stored as dated snapshots.

DataForSEO's terms allow indefinite internal storage, so every refresh is kept:
the newest snapshot feeds the report and analysis, older ones give history
across pulls. All values are vendor estimates, never measured GSC/GA4 KPIs.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Column, DateTime, Float, Integer, String, Uuid

from app.database import Base


def _now():
    return datetime.now(UTC)


class DataForSeoSnapshot(Base):
    __tablename__ = "dataforseo_snapshots"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    collected_at = Column(DateTime(timezone=True), default=_now, nullable=False, index=True)
    location_code = Column(Integer, nullable=False)
    language_code = Column(String(10), nullable=False)
    domains = Column(JSON, nullable=False, default=list)
    keyword_count = Column(Integer, nullable=False, default=0)
    cost_usd = Column(Float, nullable=False, default=0.0)
    status = Column(String(20), nullable=False, default="ok")  # ok | partial
    created_by = Column(String(255))
    report = Column(JSON, nullable=False)
