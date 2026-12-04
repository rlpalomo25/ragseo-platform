"""Page Map matching and canonical URL validation (Doc 153 Step 0 / Step 0B).

The Page Map is the client's collapsed build queue. Real page evidence comes
from the GSC page dimension (``search_console_dims`` with ``dim_type='page'``),
which is synced into ``page_map_entries`` and can then be curated (anchor
keyword, page type, parent pillar, build status, what folds in).

Nothing in this module invents a match. When the Page Map has no evidence for
a keyword the result is ``review_required``, never ``new_page``.
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import func
from sqlalchemy.orm import Session as DBSession

from app.models import PageMapEntry
from app.models.external import SearchConsoleDim
from app.schemas.page_map import (
    PageMapCandidate,
    PageMapEntryCreate,
    PageMapEntryPatch,
    PageMapMatch,
    PageMapSyncResult,
)

logger = logging.getLogger(__name__)

_LIVE_STATUSES = {"live", "refresh"}
_PLANNED_STATUSES = {"next", "queued"}
_KNOWN_STATUSES = _LIVE_STATUSES | _PLANNED_STATUSES | {"archived"}

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "best", "by", "can", "do",
    "does", "for", "from", "guide", "how", "i", "in", "is", "it", "its", "me",
    "my", "of", "on", "or", "the", "their", "to", "vs", "what", "when",
    "where", "which", "who", "why", "with", "you", "your",
}


# ---------------------------------------------------------------------------
# Normalisation helpers
# ---------------------------------------------------------------------------

def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")


def url_path(url: str) -> str:
    """Return a lower-case path (no scheme/host/query/fragment/trailing slash)."""
    value = (url or "").strip()
    if not value:
        return "/"
    value = re.sub(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", "", value)
    if value.startswith("//"):
        value = value[2:]
    # Drop the host if one is present.
    if "/" in value:
        first, rest = value.split("/", 1)
        if "." in first and not first.startswith("/"):
            value = "/" + rest
        else:
            value = "/" + value
    else:
        value = "/" if "." in value else "/" + value
    value = value.split("?", 1)[0].split("#", 1)[0].lower()
    value = re.sub(r"/+", "/", value)
    if len(value) > 1:
        value = value.rstrip("/")
    return value


def normalise_url(url: str) -> str:
    return url_path(url)


def normalise_keyword(keyword: str | None) -> str:
    return re.sub(r"\s+", " ", (keyword or "").strip().lower())


def validate_canonical_url(canonical_url: str | None) -> tuple[bool, list[str]]:
    """Validate an internal canonical path (Doc 306 / Doc 153).

    A canonical URL must be an internal path. External URLs, query strings,
    fragments, whitespace, and bare "/" are rejected.
    """
    issues: list[str] = []
    value = (canonical_url or "").strip()
    if not value:
        return False, ["canonical_url is empty"]
    if "://" in value or value.startswith("//"):
        issues.append("canonical_url must be an internal path, not an external URL")
    if not value.startswith("/"):
        issues.append("canonical_url must start with '/'")
    if "?" in value:
        issues.append("canonical_url must not contain a query string")
    if "#" in value:
        issues.append("canonical_url must not contain a fragment")
    if re.search(r"\s", value):
        issues.append("canonical_url must not contain whitespace")
    if value in ("/", ""):
        issues.append("canonical_url must not be the site root")
    if value and value != value.lower():
        issues.append("canonical_url should be lower-case")
    return (not issues), issues


def _stem(token: str) -> str:
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def _tokens(value: str) -> set[str]:
    raw = re.split(r"[^a-z0-9]+", (value or "").lower())
    return {_stem(token) for token in raw if token and token not in _STOPWORDS}


def _keyword_from_path(path: str, domain: str = "") -> str:
    segments = [part for part in path.split("/") if part]
    if not segments:
        return domain
    anchor = segments[-1]
    anchor = re.sub(r"\.(html?|php|aspx?)$", "", anchor)
    return re.sub(r"[-_]+", " ", anchor).strip()


def _infer_url(value: str, domain: str) -> str:
    if value.startswith("/"):
        return f"https://{domain}{value}" if domain else value
    return value


# ---------------------------------------------------------------------------
# Sync from the real GSC page dimension
# ---------------------------------------------------------------------------

def _aggregate_gsc_pages(db: DBSession, domain: str) -> dict[str, dict[str, Any]]:
    """Aggregate GSC page rows by *normalised* URL.

    The GSC export can contain the same page under several raw URLs (http vs
    https, trailing slash, host casing). Grouping by normalised URL here keeps
    the Page Map unique before rows are inserted.
    """
    rows = (
        db.query(SearchConsoleDim)
        .filter(
            SearchConsoleDim.domain == domain,
            SearchConsoleDim.dim_type == "page",
        )
        .all()
    )
    aggregate: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = (row.key or "").strip()
        if not key:
            continue
        normalized = normalise_url(key)
        if not normalized:
            continue
        bucket = aggregate.setdefault(
            normalized,
            {
                "raw_url": key,
                "clicks": 0,
                "impressions": 0,
                "weighted_position": 0.0,
                "position_weight": 0,
                "last_seen_at": None,
            },
        )
        bucket["clicks"] += row.clicks or 0
        bucket["impressions"] += row.impressions or 0
        if row.position is not None:
            weight = max(row.impressions or 0, 1)
            bucket["weighted_position"] += row.position * weight
            bucket["position_weight"] += weight
        seen = row.data_as_of
        if seen is not None and (bucket["last_seen_at"] is None or seen > bucket["last_seen_at"]):
            bucket["last_seen_at"] = seen
    return aggregate


def sync_page_map(
    db: DBSession,
    domain: str,
    *,
    brand: str | None = None,
) -> PageMapSyncResult:
    """Upsert every GSC page for ``domain`` into the Page Map.

    Curated fields (anchor keyword, page type, parent pillar, status, what
    folds in) are preserved on existing rows. Counts are aggregated across all
    stored GSC exports for the domain.
    """
    domain = domain.strip().lower()
    aggregate = _aggregate_gsc_pages(db, domain)
    created = updated = skipped = 0
    now = datetime.now(UTC)

    # Load existing rows once. ``SessionLocal`` disables autoflush, so a row
    # added earlier in this loop would not be visible to a per-row query; keep
    # a local index to stay idempotent within a single sync.
    existing_by_url: dict[str, PageMapEntry] = {
        entry.normalized_url: entry
        for entry in db.query(PageMapEntry).filter_by(domain=domain).all()
    }

    for normalized, metrics in aggregate.items():
        raw_url = metrics.get("raw_url") or normalized
        path = url_path(raw_url)
        if not normalized:
            skipped += 1
            continue

        existing = existing_by_url.get(normalized)
        position_weight = metrics["position_weight"]
        position = (
            round(metrics["weighted_position"] / position_weight, 2)
            if position_weight
            else None
        )
        last_seen = metrics["last_seen_at"] or now

        if existing is not None:
            existing.clicks = metrics["clicks"]
            existing.impressions = metrics["impressions"]
            existing.position = position
            existing.last_seen_at = last_seen
            if not existing.anchor_keyword:
                existing.anchor_keyword = _keyword_from_path(path, domain)
                existing.normalized_keyword = normalise_keyword(existing.anchor_keyword)
            if brand and not existing.brand:
                existing.brand = brand
            updated += 1
            continue

        anchor = _keyword_from_path(path, domain)
        entry = PageMapEntry(
            id=uuid4(),
            domain=domain,
            brand=brand,
            url=_infer_url(raw_url, domain),
            normalized_url=normalized,
            url_path=path,
            title=None,
            anchor_keyword=anchor,
            normalized_keyword=normalise_keyword(anchor),
            page_type=None,
            parent_pillar=None,
            status="live",
            folds_in=[],
            source="gsc_page",
            provenance="GSC page dimension (search_console_dims, dim_type=page)",
            evidence={"gsc_url": raw_url, "aggregated": True},
            clicks=metrics["clicks"],
            impressions=metrics["impressions"],
            position=position,
            last_seen_at=last_seen,
        )
        db.add(entry)
        existing_by_url[normalized] = entry
        created += 1

    db.flush()
    return PageMapSyncResult(
        domain=domain,
        pages_found=len(aggregate),
        created=created,
        updated=updated,
        skipped=skipped,
        source="gsc_page",
        provenance="GSC page dimension",
    )


def ensure_page_map(db: DBSession, domain: str) -> int:
    """Sync the Page Map for ``domain`` when it has no rows yet.

    Returns the number of Page Map entries available to the matcher.
    """
    domain = (domain or "").strip().lower()
    if not domain:
        return 0
    count = db.query(func.count(PageMapEntry.id)).filter(PageMapEntry.domain == domain).scalar() or 0
    if count:
        return int(count)
    try:
        sync_page_map(db, domain)
    except Exception:  # noqa: BLE001 - a missing source must not fail planning
        logger.debug("Page Map sync failed for %s", domain, exc_info=True)
    return int(
        db.query(func.count(PageMapEntry.id)).filter(PageMapEntry.domain == domain).scalar() or 0
    )


# ---------------------------------------------------------------------------
# Curated Page Map writes
# ---------------------------------------------------------------------------

def upsert_entry(db: DBSession, data: PageMapEntryCreate) -> PageMapEntry:
    domain = data.domain.strip().lower()
    path = url_path(data.url)
    normalized = normalise_url(data.url)
    entry = (
        db.query(PageMapEntry)
        .filter_by(domain=domain, normalized_url=normalized)
        .first()
    )
    anchor = data.anchor_keyword or _keyword_from_path(path, domain)
    if entry is None:
        entry = PageMapEntry(id=uuid4(), domain=domain, normalized_url=normalized)
        db.add(entry)
    entry.brand = data.brand
    entry.url = _infer_url(data.url, domain)
    entry.url_path = path
    entry.title = data.title
    entry.anchor_keyword = anchor
    entry.normalized_keyword = normalise_keyword(anchor)
    entry.page_type = data.page_type
    entry.parent_pillar = data.parent_pillar
    entry.status = data.status if data.status in _KNOWN_STATUSES else "live"
    entry.folds_in = list(data.folds_in or [])
    entry.source = data.source
    entry.provenance = data.provenance or "Curated Page Map entry"
    entry.last_seen_at = entry.last_seen_at or datetime.now(UTC)
    db.flush()
    return entry


def update_entry(db: DBSession, entry: PageMapEntry, patch: PageMapEntryPatch) -> PageMapEntry:
    if patch.brand is not None:
        entry.brand = patch.brand
    if patch.title is not None:
        entry.title = patch.title
    if patch.anchor_keyword is not None:
        entry.anchor_keyword = patch.anchor_keyword
        entry.normalized_keyword = normalise_keyword(patch.anchor_keyword)
    if patch.page_type is not None:
        entry.page_type = patch.page_type
    if patch.parent_pillar is not None:
        entry.parent_pillar = patch.parent_pillar
    if patch.status is not None and patch.status in _KNOWN_STATUSES:
        entry.status = patch.status
    if patch.folds_in is not None:
        entry.folds_in = list(patch.folds_in)
    db.flush()
    return entry


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------

def _score_entry(entry: PageMapEntry, keyword: str, keyword_tokens: set[str]) -> float:
    """Score how precisely one Page Map entry targets ``keyword``.

    The last path segment is the page's own topic; parent hub segments must not
    make every page under a hub match the hub's keyword. A page that is broader
    than the keyword (e.g. a generic "gutter guards" page for "koi pond gutter
    guards") scores below the strong-match threshold so it surfaces as a
    candidate, not as the owning page.
    """
    if not keyword_tokens:
        return 0.0
    if entry.normalized_keyword and entry.normalized_keyword == keyword:
        return 1.0
    if entry.folds_in:
        # ``folds_in`` is the curated list of topics this page explicitly
        # absorbs. A human curator has decided the page owns them, so they are
        # a stronger signal than a path/token coincidence.
        folded = {
            normalise_keyword(item)
            for item in entry.folds_in
            if isinstance(item, str) and item.strip()
        }
        if keyword in folded:
            return 1.0
    if entry.normalized_url == f"/{slugify(keyword)}":
        return 1.0

    last_segment = entry.url_path.rstrip("/").split("/")[-1]
    last_tokens = _tokens(last_segment.replace("-", " "))
    entry_tokens = _tokens(entry.url_path.replace("/", " "))
    if entry.normalized_keyword:
        entry_tokens |= _tokens(entry.normalized_keyword)
    if not last_tokens and not entry_tokens:
        return 0.0

    keyword_only = keyword_tokens - last_tokens
    page_only = last_tokens - keyword_tokens
    last_coverage = (
        len(keyword_tokens & last_tokens) / len(keyword_tokens) if keyword_tokens else 0.0
    )
    full_coverage = (
        len(keyword_tokens & entry_tokens) / len(keyword_tokens) if keyword_tokens else 0.0
    )

    if not keyword_only and not page_only:
        return 1.0
    if not keyword_only or not page_only:
        # One side is a strict subset of the other: same topic but one is
        # broader. Never treat a broader page as the owning page.
        return round(min(0.6, 0.35 + 0.25 * last_coverage), 3)

    # Partial overlap: weigh full-path coverage but let the page's own segment
    # dominate so parent hub segments cannot create a match on their own.
    return round(min(0.5 * full_coverage + 0.35 * last_coverage, 0.85), 3)


def _candidate(entry: PageMapEntry, score: float) -> PageMapCandidate:
    return PageMapCandidate(
        entry_id=str(entry.id),
        url=entry.url_path,
        url_path=entry.url_path,
        status=entry.status,
        score=score,
        anchor_keyword=entry.anchor_keyword,
        clicks=entry.clicks,
        impressions=entry.impressions,
    )


def _match_from_entry(
    keyword: str,
    domain: str,
    entry: PageMapEntry,
    *,
    page_map_available: bool,
    entry_count: int,
    planned: bool,
    confidence: float,
) -> PageMapMatch:
    canonical = entry.url_path
    valid, issues = validate_canonical_url(canonical)
    if planned:
        existing_check = (
            f"No live page found in the Page Map; the build queue has this page "
            f"as '{entry.status}' at {canonical}. Treat as planned net-new and do "
            f"not duplicate it."
        )
        already_owned: list[dict] = []
        must_not_contradict: list[str] = []
        link_instead: list[dict] = []
    else:
        existing_check = (
            f"Existing page found: {canonical} (status {entry.status}"
            f"{f', {entry.clicks} clicks' if entry.clicks is not None else ''}"
            f"{f', {entry.impressions} impressions' if entry.impressions is not None else ''}"
            "). Refresh or extend this URL; do not create a duplicate."
        )
        already_owned = [
            {
                "topic": keyword,
                "url": canonical,
                "note": "Existing page owns this topic in the Page Map; refresh instead of re-explaining.",
            }
        ]
        must_not_contradict = [
            f"Read the live page at {canonical} before planning sections that restate or contradict its claims.",
        ]
        link_instead = [
            {
                "url": canonical,
                "reason": "Existing page covers this topic; link instead of duplicating the explanation.",
            }
        ]

    return PageMapMatch(
        keyword=keyword,
        domain=domain,
        status="new_page" if planned else "matched",
        canonical_url=canonical,
        canonical_url_valid=valid,
        canonical_url_issues=issues,
        matched_entry_id=str(entry.id),
        matched_url=entry.url_path,
        matched_title=entry.title,
        matched_entry_status=entry.status,
        page_type=entry.page_type,
        parent_pillar=entry.parent_pillar,
        existing_content_check=existing_check,
        already_owned=already_owned,
        must_not_contradict=must_not_contradict,
        link_instead_of_explain=link_instead,
        page_map_available=page_map_available,
        page_map_entry_count=entry_count,
        confidence=confidence,
        requires_human_review=not valid,
        provenance=entry.provenance or "Page Map entry",
        evidence={
            "matched_entry_id": str(entry.id),
            "source": entry.source,
            "status": entry.status,
        },
    )


def _new_page_match(
    keyword: str,
    domain: str,
    *,
    entry_count: int,
    candidates: list[PageMapCandidate],
    note: str | None = None,
) -> PageMapMatch:
    """State a net-new page with a proposed (unapproved) canonical URL."""
    proposed = f"/{slugify(keyword)}"
    valid, issues = validate_canonical_url(proposed)
    check = (
        f"No existing page found for '{keyword}' in the Page Map "
        f"({entry_count} pages checked)."
    )
    if candidates:
        check += f" Closest candidates: {', '.join(c.url for c in candidates[:3])}."
    if note:
        check += f" {note}"
    check += (
        " Treat as net-new; the canonical URL is a proposal and requires human approval."
    )
    return PageMapMatch(
        keyword=keyword,
        domain=domain,
        status="new_page",
        canonical_url=proposed,
        canonical_url_valid=valid,
        canonical_url_issues=issues,
        candidates=candidates,
        existing_content_check=check,
        page_map_available=True,
        page_map_entry_count=entry_count,
        confidence=0.7,
        requires_human_review=True,
        provenance="Page Map matcher (GSC page dimension)",
        evidence={
            "entry_count": entry_count,
            "proposed_canonical_url": proposed,
            "candidate_count": len(candidates),
        },
    )


def _review_match(
    keyword: str,
    domain: str | None,
    *,
    reason: str,
    candidates: list[PageMapCandidate],
    page_map_available: bool,
    entry_count: int,
    canonical_url: str | None = None,
    status: str = "review_required",
) -> PageMapMatch:
    issues = [reason]
    if canonical_url:
        valid, url_issues = validate_canonical_url(canonical_url)
        issues.extend(url_issues)
    else:
        valid = False
    return PageMapMatch(
        keyword=keyword,
        domain=domain,
        status=status,
        canonical_url=canonical_url,
        canonical_url_valid=valid,
        canonical_url_issues=issues,
        candidates=candidates,
        existing_content_check=(
            "Existing content check could not be completed: " + reason
        ),
        page_map_available=page_map_available,
        page_map_entry_count=entry_count,
        confidence=0.2,
        requires_human_review=True,
        provenance="Page Map matcher",
        evidence={"reason": reason, "candidates": [c.model_dump() for c in candidates]},
    )


def match_keyword(
    db: DBSession,
    domain: str | None,
    keyword: str,
    *,
    ensure: bool = True,
) -> PageMapMatch:
    """Resolve one keyword against the Page Map.

    A match is only ``new_page`` when the Page Map actually has evidence for
    the domain and no live/planned page matches. Otherwise the result is
    ``review_required`` so the pipeline never invents an existing-content
    finding.
    """
    keyword = normalise_keyword(keyword)
    domain = (domain or "").strip().lower() or None
    if not domain:
        return _review_match(
            keyword,
            None,
            reason="The keyword has no single domain in this analysis run.",
            candidates=[],
            page_map_available=False,
            entry_count=0,
        )

    entry_count = ensure_page_map(db, domain) if ensure else int(
        db.query(func.count(PageMapEntry.id)).filter(PageMapEntry.domain == domain).scalar() or 0
    )
    if entry_count == 0:
        return _review_match(
            keyword,
            domain,
            reason=f"The Page Map has no entries for {domain} and no GSC page evidence.",
            candidates=[],
            page_map_available=False,
            entry_count=0,
        )

    entries = (
        db.query(PageMapEntry)
        .filter(
            PageMapEntry.domain == domain,
            PageMapEntry.status != "archived",
        )
        .all()
    )
    keyword_tokens = _tokens(keyword)
    scored: list[tuple[float, PageMapEntry]] = []
    for entry in entries:
        score = _score_entry(entry, keyword, keyword_tokens)
        if score > 0:
            scored.append((score, entry))
    scored.sort(key=lambda item: (item[0], item[1].impressions or 0), reverse=True)

    candidates = [_candidate(entry, score) for score, entry in scored[:5]]
    strong = [(score, entry) for score, entry in scored if score >= 0.75]
    live_strong = [(score, entry) for score, entry in strong if entry.status in _LIVE_STATUSES]
    planned_strong = [(score, entry) for score, entry in strong if entry.status in _PLANNED_STATUSES]

    if len(live_strong) > 1:
        return _review_match(
            keyword,
            domain,
            reason=(
                f"multiple live pages match this keyword "
                f"({', '.join(entry.url_path for _, entry in live_strong[:3])}) — "
                "resolve cannibalization before planning."
            ),
            candidates=candidates,
            page_map_available=True,
            entry_count=entry_count,
            canonical_url=live_strong[0][1].url_path,
            status="cannibalization_risk",
        )
    if len(live_strong) == 1:
        score, entry = live_strong[0]
        return _match_from_entry(
            keyword,
            domain,
            entry,
            page_map_available=True,
            entry_count=entry_count,
            planned=False,
            confidence=round(min(0.95, max(0.75, score)), 2),
        )
    if planned_strong:
        score, entry = planned_strong[0]
        return _match_from_entry(
            keyword,
            domain,
            entry,
            page_map_available=True,
            entry_count=entry_count,
            planned=True,
            confidence=round(min(0.85, max(0.6, score)), 2),
        )
    if candidates:
        return _new_page_match(
            keyword,
            domain,
            entry_count=entry_count,
            candidates=candidates,
            note=(
                "No page in the Page Map owns this specific topic; the closest "
                "pages are broader or only partially related."
            ),
        )

    # The Page Map is available and nothing matches: this is a stated net-new.
    proposed = f"/{slugify(keyword)}"
    collision = next(
        (entry for entry in entries if entry.normalized_url == proposed),
        None,
    )
    if collision is not None:
        return _match_from_entry(
            keyword,
            domain,
            collision,
            page_map_available=True,
            entry_count=entry_count,
            planned=collision.status in _PLANNED_STATUSES,
            confidence=0.8,
        )
    return _new_page_match(keyword, domain, entry_count=entry_count, candidates=[])


def match_keywords(
    db: DBSession,
    keywords: list[str],
    domains_by_keyword: dict[str, list[str]],
    *,
    ensure: bool = True,
    resolve_ambiguous_domain: bool = True,
) -> dict[str, PageMapMatch]:
    matches: dict[str, PageMapMatch] = {}
    for keyword in keywords:
        normalized = normalise_keyword(keyword)
        domains = sorted({d.strip().lower() for d in domains_by_keyword.get(normalized, []) if d})
        if len(domains) == 1:
            matches[normalized] = match_keyword(db, domains[0], normalized, ensure=ensure)
        elif len(domains) > 1:
            # A keyword can be measured against several domains. When the Page
            # Map shows that exactly one of those domains already owns the
            # topic, that is real evidence for the domain and resolves the
            # ambiguity. Multiple owners or no owner stays human review.
            # Planning callers disable this: a plan must not silently adopt a
            # canonical URL from a different brand's domain.
            domain_matches = (
                {
                    domain: match_keyword(db, domain, normalized, ensure=ensure)
                    for domain in domains
                }
                if resolve_ambiguous_domain
                else {}
            )
            owned = sorted(
                domain
                for domain, domain_match in domain_matches.items()
                if domain_match.status == "matched"
            )
            if len(owned) == 1:
                matches[normalized] = domain_matches[owned[0]]
            else:
                if len(owned) > 1:
                    reason = (
                        "multiple domains already own a page for this keyword "
                        f"({', '.join(owned)}); choose the page's domain before matching."
                    )
                else:
                    reason = (
                        "the keyword appears under multiple domains "
                        f"({', '.join(domains)}); choose the page's domain before matching."
                    )
                matches[normalized] = _review_match(
                    normalized,
                    None,
                    reason=reason,
                    candidates=[],
                    page_map_available=False,
                    entry_count=0,
                )
        else:
            matches[normalized] = _review_match(
                normalized,
                None,
                reason="the keyword has no domain evidence in this analysis run.",
                candidates=[],
                page_map_available=False,
                entry_count=0,
            )
    return matches
