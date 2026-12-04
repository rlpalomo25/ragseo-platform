"""Page Map matching and canonical URL validation tests (Doc 153)."""

from datetime import UTC, datetime
from uuid import uuid4

from app.models import PageMapEntry
from app.models import AnalysisKeywordSignal, AnalysisRun
from app.models.external import ExternalExport, SearchConsoleDim
from app.schemas.page_map import PageMapEntryCreate, PageMapEntryPatch
from app.services.analysis.page_map import (
    match_keyword,
    match_keywords,
    normalise_url,
    sync_page_map,
    update_entry,
    upsert_entry,
    url_path,
    validate_canonical_url,
)


def _export(db, domain: str = "mastershield.com") -> ExternalExport:
    export = ExternalExport(
        id=uuid4(),
        source_type="search_console_dim",
        domain=domain,
        file_name="gsc-pages.csv",
        file_hash=f"hash-{uuid4()}",
        row_count=1,
    )
    db.add(export)
    db.flush()
    return export


def _page_dim(db, export, domain: str, url: str, clicks: int = 10, impressions: int = 500, position: float = 8.0):
    db.add(
        SearchConsoleDim(
            id=uuid4(),
            export_id=export.id,
            domain=domain,
            dim_type="page",
            key=url,
            clicks=clicks,
            impressions=impressions,
            position=position,
            data_as_of=datetime(2026, 12, 1, tzinfo=UTC),
        )
    )
    db.flush()


def _entry(
    db,
    domain: str,
    url: str,
    *,
    status: str = "live",
    anchor: str | None = None,
    folds_in: list[str] | None = None,
):
    entry = PageMapEntry(
        id=uuid4(),
        domain=domain,
        url=url,
        normalized_url=normalise_url(url),
        url_path=url_path(url),
        anchor_keyword=anchor,
        normalized_keyword=(anchor or "").lower() or None,
        status=status,
        source="manual",
        folds_in=list(folds_in or []),
    )
    db.add(entry)
    db.flush()
    return entry


def test_url_path_normalises_absolute_and_relative():
    assert url_path("https://mastershield.com/gutter-guard-cost/") == "/gutter-guard-cost"
    assert url_path("/Gutter-Guard-Cost/?utm=1#top") == "/gutter-guard-cost"
    assert url_path("https://mastershield.com/") == "/"
    assert normalise_url("https://mastershield.com/gutter-guards-hub/") == "/gutter-guards-hub"


def test_validate_canonical_url():
    assert validate_canonical_url("/gutter-guard-cost") == (True, [])
    valid, issues = validate_canonical_url("https://mastershield.com/gutter-guard-cost")
    assert valid is False
    assert any("internal" in issue for issue in issues)
    valid, issues = validate_canonical_url("/gutter-guard-cost?utm=1")
    assert valid is False
    assert any("query" in issue for issue in issues)
    valid, issues = validate_canonical_url("/")
    assert valid is False
    assert any("root" in issue for issue in issues)


def test_sync_page_map_from_gsc_page_dimension(db_session):
    export = _export(db_session)
    _page_dim(
        db_session,
        export,
        "mastershield.com",
        "https://mastershield.com/gutter-guard-cost/",
        clicks=7,
        impressions=1200,
        position=6.5,
    )
    _page_dim(
        db_session,
        export,
        "mastershield.com",
        "https://mastershield.com/gutter-guards-hub/",
        clicks=3,
        impressions=400,
        position=9.0,
    )

    result = sync_page_map(db_session, "mastershield.com")
    assert result.pages_found == 2
    assert result.created == 2
    assert result.updated == 0

    cost = (
        db_session.query(PageMapEntry)
        .filter_by(domain="mastershield.com", normalized_url="/gutter-guard-cost")
        .one()
    )
    assert cost.url_path == "/gutter-guard-cost"
    assert cost.anchor_keyword == "gutter guard cost"
    assert cost.status == "live"
    assert cost.source == "gsc_page"
    assert cost.clicks == 7
    assert cost.impressions == 1200

    # A re-sync updates metrics without duplicating rows.
    result = sync_page_map(db_session, "mastershield.com")
    assert result.created == 0
    assert result.updated == 2
    assert db_session.query(PageMapEntry).count() == 2


def test_sync_page_map_merges_urls_that_normalise_together(db_session):
    export = _export(db_session)
    _page_dim(
        db_session,
        export,
        "mastershield.com",
        "https://mastershield.com/gutter-guard-cost/",
        clicks=7,
        impressions=1200,
        position=6.5,
    )
    _page_dim(
        db_session,
        export,
        "mastershield.com",
        "http://www.mastershield.com/gutter-guard-cost?utm_source=gsc",
        clicks=3,
        impressions=400,
        position=9.0,
    )

    result = sync_page_map(db_session, "mastershield.com")

    assert result.pages_found == 1
    assert result.created == 1
    entries = db_session.query(PageMapEntry).all()
    assert len(entries) == 1
    assert entries[0].normalized_url == "/gutter-guard-cost"
    assert entries[0].clicks == 10
    assert entries[0].impressions == 1600


def test_match_keyword_matches_live_existing_page(db_session):
    _entry(db_session, "mastershield.com", "https://mastershield.com/gutter-guard-cost/")

    match = match_keyword(db_session, "mastershield.com", "gutter guard cost")

    assert match.status == "matched"
    assert match.canonical_url == "/gutter-guard-cost"
    assert match.canonical_url_valid is True
    assert match.requires_human_review is False
    assert match.page_map_available is True
    assert "Existing page found" in match.existing_content_check
    assert match.already_owned[0]["url"] == "/gutter-guard-cost"


def test_folds_in_keyword_is_owned_by_page(db_session):
    _entry(
        db_session,
        "mastershield.com",
        "https://mastershield.com/gutter-guards-hub/gutter-covers-christmas-lights/",
        anchor="gutter covers christmas lights",
        folds_in=["how to hang christmas lights on gutter"],
    )

    match = match_keyword(db_session, "mastershield.com", "how to hang christmas lights on gutter")

    assert match.status == "matched"
    assert match.canonical_url == "/gutter-guards-hub/gutter-covers-christmas-lights"


def test_match_keywords_resolves_unique_owning_domain(db_session):
    _entry(db_session, "mastershield.com", "https://mastershield.com/gutter-guard-cost/")
    _entry(db_session, "kleangutter.com", "https://kleangutter.com/contact-us/")

    matches = match_keywords(
        db_session,
        ["gutter guard cost"],
        {"gutter guard cost": ["mastershield.com", "kleangutter.com"]},
    )

    match = matches["gutter guard cost"]
    assert match.status == "matched"
    assert match.domain == "mastershield.com"
    assert match.canonical_url == "/gutter-guard-cost"


def test_match_keywords_keeps_review_when_multiple_domains_own(db_session):
    _entry(db_session, "mastershield.com", "https://mastershield.com/gutter-guard-cost/")
    _entry(db_session, "kleangutter.com", "https://kleangutter.com/gutter-guard-cost/")

    matches = match_keywords(
        db_session,
        ["gutter guard cost"],
        {"gutter guard cost": ["mastershield.com", "kleangutter.com"]},
    )

    match = matches["gutter guard cost"]
    assert match.status == "review_required"
    assert "multiple domains already own" in match.existing_content_check


def test_match_keywords_planning_never_resolves_across_domains(db_session):
    _entry(db_session, "mastershield.com", "https://mastershield.com/gutter-guard-cost/")
    _entry(db_session, "kleangutter.com", "https://kleangutter.com/contact-us/")

    matches = match_keywords(
        db_session,
        ["gutter guard cost"],
        {"gutter guard cost": ["mastershield.com", "kleangutter.com"]},
        resolve_ambiguous_domain=False,
    )

    match = matches["gutter guard cost"]
    assert match.status == "review_required"
    assert match.domain is None
    assert "multiple domains" in match.existing_content_check


def test_match_keyword_planned_page_is_new_page(db_session):
    _entry(
        db_session,
        "mastershield.com",
        "https://mastershield.com/gutter-guard-complaints/",
        status="queued",
    )

    match = match_keyword(db_session, "mastershield.com", "gutter guard complaints")

    assert match.status == "new_page"
    assert match.canonical_url == "/gutter-guard-complaints"
    assert match.matched_entry_status == "queued"
    assert "build queue" in match.existing_content_check


def test_match_keyword_flags_cannibalization(db_session):
    _entry(db_session, "mastershield.com", "https://mastershield.com/gutter-guard-cost/")
    _entry(db_session, "mastershield.com", "https://mastershield.com/gutter-guard-cost-guide/")

    match = match_keyword(db_session, "mastershield.com", "gutter guard cost")

    assert match.status == "cannibalization_risk"
    assert match.requires_human_review is True
    assert "resolve cannibalization" in match.existing_content_check.lower()
    assert len(match.candidates) >= 2


def test_match_keyword_without_page_map_never_invents_a_match(db_session):
    match = match_keyword(db_session, "mastershield.com", "gutter guard cost", ensure=False)

    assert match.status == "review_required"
    assert match.page_map_available is False
    assert match.requires_human_review is True
    assert "no entries" in match.existing_content_check.lower()


def test_match_keyword_states_new_page_when_page_map_has_no_match(db_session):
    _entry(db_session, "mastershield.com", "https://mastershield.com/contact-us/")

    match = match_keyword(db_session, "mastershield.com", "gutter guard cost")

    assert match.status == "new_page"
    assert match.canonical_url == "/gutter-guard-cost"
    assert "No existing page found" in match.existing_content_check
    assert match.requires_human_review is True


def test_exact_page_wins_over_parent_hub(db_session):
    _entry(db_session, "mastershield.com", "https://mastershield.com/gutter-guard-cost-hub/")
    _entry(
        db_session,
        "mastershield.com",
        "https://mastershield.com/gutter-guard-cost-hub/gutter-guard-cost/",
    )

    match = match_keyword(db_session, "mastershield.com", "gutter guard cost")

    assert match.status == "matched"
    assert match.canonical_url == "/gutter-guard-cost-hub/gutter-guard-cost"


def test_specific_keyword_is_not_absorbed_by_parent_hub(db_session):
    _entry(
        db_session,
        "mastershield.com",
        "https://mastershield.com/gutter-guard-cost-hub/",
        anchor="gutter guard cost hub",
    )
    _entry(
        db_session,
        "mastershield.com",
        "https://mastershield.com/gutter-guard-cost-hub/leaffilter-cost/",
        anchor="leaffilter cost",
    )

    match = match_keyword(db_session, "mastershield.com", "gutter guard cost")

    assert match.status == "new_page"
    assert match.canonical_url == "/gutter-guard-cost"
    assert match.candidates
    assert all(candidate.score < 0.75 for candidate in match.candidates)


def test_generic_page_does_not_own_specific_long_tail(db_session):
    _entry(
        db_session,
        "mastershield.com",
        "https://mastershield.com/gutter-guards-hub/gutter-guards/",
        anchor="gutter guards",
    )

    match = match_keyword(db_session, "mastershield.com", "koi pond gutter guards")

    assert match.status == "new_page"
    assert match.canonical_url == "/koi-pond-gutter-guards"
    assert match.candidates[0].url == "/gutter-guards-hub/gutter-guards"


def test_run_page_map_endpoint_uses_real_gsc_pages(client, test_user, db_session):
    from tests.conftest import login

    export = _export(db_session)
    _page_dim(
        db_session,
        export,
        "mastershield.com",
        "https://mastershield.com/gutter-guard-cost-hub/gutter-guard-cost/",
    )
    run = AnalysisRun(id=uuid4(), status="completed", started_by="admin", keyword_count=1)
    db_session.add(run)
    db_session.flush()
    db_session.add(
        AnalysisKeywordSignal(
            id=uuid4(),
            run_id=run.id,
            keyword="gutter guard cost",
            domain="mastershield.com",
            brand="mastershield",
            revenue_signal="low",
            revenue_signal_reason="No lead or call evidence.",
            data_confidence="medium",
        )
    )
    db_session.commit()

    login(client, "testwriter", "secret123")
    response = client.get(f"/api/analysis/runs/{run.id}/page-map")

    assert response.status_code == 200
    body = response.json()
    assert body["status_counts"]["matched"] == 1
    match = body["matches"][0]
    assert match["canonical_url"] == "/gutter-guard-cost-hub/gutter-guard-cost"
    assert match["page_map_entry_count"] == 1


def test_upsert_and_update_curated_entry(db_session):
    entry = upsert_entry(
        db_session,
        PageMapEntryCreate(
            domain="mastershield.com",
            url="/gutter-guard-cost",
            anchor_keyword="gutter guard cost",
            page_type="cluster",
            parent_pillar="Gutter Guard Cost Hub",
            status="next",
            folds_in=["repair cost", "installation cost"],
        ),
    )
    assert entry.normalized_url == "/gutter-guard-cost"
    assert entry.normalized_keyword == "gutter guard cost"

    update_entry(
        db_session,
        entry,
        PageMapEntryPatch(status="queued", folds_in=["repair cost"]),
    )
    assert entry.status == "queued"
    assert entry.folds_in == ["repair cost"]
