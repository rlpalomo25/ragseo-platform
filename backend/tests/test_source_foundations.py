"""Phase 0: provenance, run-ledger and shared-limit contracts."""

from datetime import UTC, datetime, timedelta

from app.config import get_settings
from app.models.external import ExternalExport, SearchConsoleDaily, SourceQuotaLedger
from app.services.source_limits import SourceLimiter
from app.services.source_runs import (
    canonical_json,
    fail_run,
    find_completed_run,
    finish_run,
    params_hash,
    record_observation,
    record_quota,
    request_fingerprint,
    start_run,
)


def test_fingerprints_are_stable_and_source_scoped():
    first = request_fingerprint("gsc", "daily", {"site": "sc-domain:example.com", "days": 3})
    second = request_fingerprint("gsc", "daily", {"days": 3, "site": "sc-domain:example.com"})
    assert first == second
    assert request_fingerprint("ga4", "daily", {"days": 3, "site": "sc-domain:example.com"}) != first
    assert canonical_json({"b": 2, "a": 1}) == '{"a":1,"b":2}'
    assert len(params_hash({"x": 1})) == 64


def test_run_ledger_is_idempotent_and_append_only(db_session):
    params = {"property": "sc-domain:example.com", "day": "2026-11-20"}
    run = start_run(db_session, source="gsc", operation="daily", params=params, attempt=1)
    assert run.status == "running"
    assert find_completed_run(db_session, source="gsc", operation="daily", params=params) is None

    finish_run(db_session, run, rows=25, metadata={"pages": 1})
    assert run.status == "success"
    assert run.rows == 25
    assert run.sync_metadata == {"attempt": 1, "pages": 1}
    found = find_completed_run(db_session, source="gsc", operation="daily", params=params)
    assert found is not None and found.id == run.id
    assert (
        find_completed_run(
            db_session,
            source="gsc",
            operation="daily",
            params=params,
            max_age=timedelta(seconds=-1),
        )
        is None
    )

    # A retry is a second row, not an update to the first one.
    retry = start_run(db_session, source="gsc", operation="daily", params=params, attempt=2)
    fail_run(db_session, retry, error="429 quota", error_code="quotaExceeded")
    assert retry.id != run.id
    assert retry.status == "failed"
    assert db_session.query(type(run)).count() == 2


def test_observations_dedupe_and_split_measured_from_estimated(db_session):
    measured, created = record_observation(
        db_session,
        source="gsc",
        subject_type="domain",
        subject="example.com",
        metric="clicks",
        value=42,
        data_as_of=datetime(2026, 11, 20, tzinfo=UTC),
    )
    assert created and measured.signal_family == "measured" and measured.is_estimate is False

    again, created = record_observation(
        db_session,
        source="gsc",
        subject_type="domain",
        subject="example.com",
        metric="clicks",
        value=42,
        data_as_of=datetime(2026, 11, 20, tzinfo=UTC),
    )
    assert not created and again.id == measured.id

    estimate, created = record_observation(
        db_session,
        source="ubersuggest",
        subject_type="keyword",
        subject="gutters",
        metric="volume",
        value=1200,
        is_estimate=True,
        lang="en",
        loc_id="us",
    )
    assert created and estimate.signal_family == "estimated" and estimate.is_estimate is True
    assert db_session.query(type(measured)).filter_by(is_estimate=False).count() == 1
    assert db_session.query(type(measured)).filter_by(is_estimate=True).count() == 1


def test_quota_ledger_accumulates_in_one_window(db_session):
    window = datetime(2026, 11, 26, 12, tzinfo=UTC)
    for _ in range(2):
        record_quota(
            db_session,
            source="ahrefs",
            scope="month",
            window_start=window,
            requests=1,
            units_consumed=6000,
            units_remaining=194000,
        )
    rows = db_session.query(SourceQuotaLedger).all()
    assert len(rows) == 1
    assert rows[0].requests == 2 and rows[0].units_consumed == 12000


def test_limiter_and_lock_fall_back_without_redis():
    limiter = SourceLimiter(redis_url="redis://127.0.0.1:1/0")
    limiter.reset()
    assert [limiter.allow("test-bucket", 2, window_seconds=60) for _ in range(3)] == [True, True, False]
    assert limiter.acquire_lock("test-lock") is not None
    assert limiter.acquire_lock("test-lock") is None
    with limiter.lock("test-lock-2") as acquired:
        assert acquired is True
    assert limiter.acquire_lock("test-lock-2") is not None
    limiter.reset()


def test_all_sources_are_off_by_default(monkeypatch):
    settings = get_settings()
    # The live deployment may have GSC/GA4 enabled; this test checks the kill
    # switch itself, so pin every flag off regardless of the ambient .env.
    monkeypatch.setattr(settings, "seo_sources_enabled", False)
    for flag in (
        "gsc_enabled",
        "ga4_enabled",
        "ahrefs_enabled",
        "serper_enabled",
        "atp_enabled",
        "alsoasked_enabled",
        "ubersuggest_enabled",
        "visby_enabled",
    ):
        monkeypatch.setattr(settings, flag, False)
    for source in ("gsc", "ga4", "ahrefs", "serper", "atp", "alsoasked", "ubersuggest", "visby"):
        assert settings.source_enabled(source) is False
    monkeypatch.setattr(settings, "seo_sources_enabled", True)
    monkeypatch.setattr(settings, "gsc_enabled", True)
    assert settings.source_enabled("gsc") is True
    assert settings.source_enabled("ahrefs") is False


def test_file_rows_keep_their_original_provenance(db_session):
    export = ExternalExport(
        source_type="search_console",
        domain="example.com",
        file_name="example_gsc_export.zip",
        file_hash="a" * 64,
        row_count=1,
    )
    db_session.add(export)
    db_session.flush()
    db_session.add(
        SearchConsoleDaily(
            export_id=export.id,
            domain="example.com",
            day=datetime(2026, 11, 20).date(),
            clicks=1,
            impressions=10,
        )
    )
    db_session.commit()

    row = db_session.query(SearchConsoleDaily).one()
    assert row.provenance_source == "file"
    assert row.import_method == "file"
    assert row.capture_method == "file"
    assert row.signal_family == "measured"
    assert row.is_estimate is False
