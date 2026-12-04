"""Page Map schemas (Doc 153 Step 0 / Step 0B).

The Page Map is the client's canonical build queue. Every entry has a real
canonical URL, a status (live / next / queued / refresh / archived), and
optionally a curated anchor keyword, page type, parent pillar, and what folds
into it. Matching a directive keyword against the Page Map is what resolves
Doc 153 Step 0 (page selection) and Step 0B (existing content check).
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


PageMapStatus = Literal["live", "next", "queued", "refresh", "archived"]
PageMapMatchStatus = Literal[
    "matched",
    "new_page",
    "cannibalization_risk",
    "review_required",
]


class PageMapEntryBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str = Field(min_length=1, max_length=255)
    brand: str | None = Field(default=None, max_length=64)
    url: str = Field(min_length=1, max_length=1024)
    title: str | None = Field(default=None, max_length=1024)
    anchor_keyword: str | None = Field(default=None, max_length=1024)
    page_type: Literal["pillar", "cluster", "local"] | None = None
    parent_pillar: str | None = Field(default=None, max_length=1024)
    status: PageMapStatus = "live"
    folds_in: list[str] = Field(default_factory=list)
    source: str = Field(default="manual", max_length=64)
    provenance: str | None = Field(default=None, max_length=255)

    @field_validator("domain", "url")
    @classmethod
    def strip_required(cls, value: str) -> str:
        return value.strip()


class PageMapEntryCreate(PageMapEntryBase):
    """Create or update one curated Page Map row."""


class PageMapEntryOut(PageMapEntryBase):
    id: str
    normalized_url: str
    url_path: str
    normalized_keyword: str | None = None
    clicks: int | None = None
    impressions: int | None = None
    position: float | None = None
    last_seen_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PageMapEntryPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=1024)
    anchor_keyword: str | None = Field(default=None, max_length=1024)
    page_type: Literal["pillar", "cluster", "local"] | None = None
    parent_pillar: str | None = Field(default=None, max_length=1024)
    status: PageMapStatus | None = None
    folds_in: list[str] | None = None
    brand: str | None = Field(default=None, max_length=64)


class PageMapCandidate(BaseModel):
    entry_id: str
    url: str
    url_path: str
    status: str
    score: float = Field(ge=0, le=1)
    anchor_keyword: str | None = None
    clicks: int | None = None
    impressions: int | None = None


class PageMapMatch(BaseModel):
    """Resolution of one keyword against the Page Map."""

    model_config = ConfigDict(extra="forbid")

    keyword: str
    domain: str | None = None
    status: PageMapMatchStatus
    canonical_url: str | None = None
    canonical_url_valid: bool = True
    canonical_url_issues: list[str] = Field(default_factory=list)
    matched_entry_id: str | None = None
    matched_url: str | None = None
    matched_title: str | None = None
    matched_entry_status: str | None = None
    page_type: str | None = None
    parent_pillar: str | None = None
    existing_content_check: str
    already_owned: list[dict] = Field(default_factory=list)
    must_not_contradict: list[str] = Field(default_factory=list)
    link_instead_of_explain: list[dict] = Field(default_factory=list)
    candidates: list[PageMapCandidate] = Field(default_factory=list)
    page_map_available: bool = False
    page_map_entry_count: int = 0
    confidence: float = Field(ge=0, le=1)
    requires_human_review: bool
    provenance: str
    evidence: dict = Field(default_factory=dict)


class PageMapSyncResult(BaseModel):
    domain: str
    pages_found: int
    created: int
    updated: int
    skipped: int
    source: str
    provenance: str


class PageMapListResponse(BaseModel):
    domain: str
    total: int
    limit: int
    offset: int
    entries: list[PageMapEntryOut]


class PageMapMatchResponse(BaseModel):
    run_id: str
    domain_summary: dict[str, int] = Field(default_factory=dict)
    matches: list[PageMapMatch] = Field(default_factory=list)
    status_counts: dict[str, int] = Field(default_factory=dict)
