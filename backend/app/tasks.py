import logging
import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID

from app.celery_app import celery_app
from app.config import get_settings
from app.database import session_scope
from app.services.agent_runner import run_agent
from app.services.agents.auditor import run_auditor
from app.services.agents.router import run_router
from app.services.agents.writer import run_writer
from app.services.ahrefs_sync import check_usage as ahrefs_check_usage
from app.services.ahrefs_sync import sync_rank_snapshot, sync_refdomains
from app.services.alsoasked_sync import check_account as alsoasked_check_account
from app.services.alsoasked_sync import run_search as alsoasked_run_search
from app.services.analysis.runner import run_analysis
from app.services.auth_service import prune_expired_sessions
from app.services.dataforseo_client import DataForSeoError
from app.services.dataforseo_client import readiness as dataforseo_readiness
from app.services.dataforseo_report import latest_snapshot as latest_dataforseo_snapshot
from app.services.dataforseo_report import refresh as refresh_dataforseo_snapshot
from app.services.doc_ingestion import reconcile_doctrine as reconcile_doctrine_service
from app.services.ga4_sync import (
    capture_realtime,
    ensure_connections,
    stale_connections,
    sync_ga4_day,
)
from app.services.gsc_sync import ensure_properties, sync_gsc_day
from app.services.orchestrator import advance_job, sweep_stale_tasks
from app.services.serper_sync import run_search as serper_run_search
from app.services.ubersuggest_sync import sync_mcp_report as ubersuggest_mcp_report
from app.services.visby_modules import MODULES, import_module_csv
from app.services.visby_sync import sync_mcp_summary as visby_mcp_summary

logger = logging.getLogger(__name__)

AGENT_FUNCTIONS = {
    "router": run_router,
    "writer": run_writer,
    "auditor": run_auditor,
}


# Writer/Auditor calls carry ~100k-token prompts and up to 32k output tokens;
# 600/900s was too tight for one call plus a repair retry.
AGENT_SOFT_LIMIT = 1500
AGENT_HARD_LIMIT = 1800
ANALYSIS_SOFT_LIMIT = 3600
ANALYSIS_HARD_LIMIT = 3900


@celery_app.task(
    name="agents.run_agent_task",
    bind=True,
    soft_time_limit=AGENT_SOFT_LIMIT,
    time_limit=AGENT_HARD_LIMIT,
)
def run_agent_task(self, task_id: str, agent_type: str, input_data: dict):
    with session_scope() as db:
        agent_fn = AGENT_FUNCTIONS.get(agent_type)
        if not agent_fn:
            raise ValueError(f"Unknown agent type: {agent_type}")

        task = run_agent(
            db=db,
            task_id=UUID(task_id),
            agent_fn=agent_fn,
            input_data=input_data,
        )

        # Advance the pipeline if this task belongs to a job. Orchestration
        # errors must not lose the already-persisted task result.
        try:
            advance_job(db, task)
        except Exception:
            logger.exception("Orchestration failed after task %s (%s)", task_id, agent_type)

        return {"task_id": str(task.id), "status": task.status}


@celery_app.task(name="doctrine.reconcile", bind=True, soft_time_limit=3600, time_limit=3900)
def reconcile_doctrine(self):
    """Scheduled task to reconcile doctrine DB with filesystem.

    A full library ingest embeds every new document's chunks and can run well
    past the global 600s/900s limits; when it is hard-killed mid-run the whole
    transaction rolls back, so the next hourly pass repeats the same work
    forever (new doctrine — including Doc 114-KB — never lands). The service
    now commits each file, and the larger budget lets a first ingest finish in
    one or two passes; unchanged hourly passes still skip quickly.
    """
    with session_scope() as db:
        try:
            stats = reconcile_doctrine_service(db)
        except Exception:
            logger.exception("Doctrine reconciliation failed")
            raise
        logger.info("Doctrine reconciliation completed: %s", stats)
        return stats


@celery_app.task(name="auth.prune_sessions", bind=True)
def prune_sessions_task(self):
    """Scheduled task to clean up expired sessions."""
    with session_scope() as db:
        try:
            count = prune_expired_sessions(db)
        except Exception:
            logger.exception("Session pruning failed")
            raise
        logger.info("Session pruning completed: %d expired sessions deleted", count)
        return {"deleted": count}


@celery_app.task(name="pipeline.sweep_stale", bind=True)
def sweep_stale_tasks_task(self):
    """Scheduled task to reclaim AgentTasks stuck in ``running`` (Fix 5)."""
    with session_scope() as db:
        try:
            stats = sweep_stale_tasks(db)
        except Exception:
            logger.exception("Sweep of stale running tasks failed")
            raise
        if stats["stale_tasks"]:
            logger.info("Sweep reclaimed %d stale running tasks", stats["stale_tasks"])
        return stats


@celery_app.task(name="gsc.daily_sync")
def gsc_daily_sync(site_url: str, day: str, provisional: bool = False, search_type: str = "web"):
    """One property/day pull. Beat and the admin endpoint enqueue this name."""
    with session_scope() as db:
        return sync_gsc_day(
            db,
            site_url=site_url,
            day=date.fromisoformat(day),
            provisional=provisional,
            search_type=search_type,
        )


@celery_app.task(name="gsc.daily_finalize")
def gsc_daily_finalize():
    """D-3 is authoritative in GSC; finalize it once per configured property."""
    settings = get_settings()
    if not settings.source_enabled("gsc"):
        return {"skipped": "disabled"}
    day = datetime.utcnow().date() - timedelta(days=3)
    results = []
    with session_scope() as db:
        for prop in ensure_properties(db):
            results.append(sync_gsc_day(db, site_url=prop.site_url, day=day, provisional=False))
    return {"day": day.isoformat(), "results": results}


@celery_app.task(name="gsc.provisional_refresh")
def gsc_provisional_refresh():
    """D-2/D-1 are provisional; refresh without treating them as final totals."""
    settings = get_settings()
    if not settings.source_enabled("gsc"):
        return {"skipped": "disabled"}
    today = datetime.utcnow().date()
    results = []
    with session_scope() as db:
        properties = ensure_properties(db)
        for offset in (1, 2):
            day = today - timedelta(days=offset)
            for prop in properties:
                results.append(sync_gsc_day(db, site_url=prop.site_url, day=day, provisional=True))
    return {"days": [(today - timedelta(days=o)).isoformat() for o in (1, 2)], "results": results}


@celery_app.task(name="gsc.backfill")
def gsc_backfill(site_url: str, from_day: str, to_day: str):
    """Bounded re-pull for a property. Final data only; max 30 days per call."""
    settings = get_settings()
    if not settings.source_enabled("gsc"):
        return {"skipped": "disabled"}
    start, end = date.fromisoformat(from_day), date.fromisoformat(to_day)
    if (end - start).days > 30 or end < start:
        raise ValueError("GSC backfill window must be 0-30 days, end >= start")
    results = []
    with session_scope() as db:
        for offset in range((end - start).days + 1):
            day = start + timedelta(days=offset)
            results.append(sync_gsc_day(db, site_url=site_url, day=day, provisional=False))
    return {"site_url": site_url, "results": results}


@celery_app.task(name="ga4.daily_sync")
def ga4_daily_sync(property_id: str, day: str, provisional: bool = False):
    """One property/day GA4 pull. Uses the same named task from the admin UI."""
    with session_scope() as db:
        return sync_ga4_day(
            db,
            property_id=property_id,
            day=date.fromisoformat(day),
            provisional=provisional,
        )


@celery_app.task(name="ga4.daily_refresh")
def ga4_daily_refresh():
    """D-3 final, D-2/D-1 provisional; realtime is deliberately excluded."""
    settings = get_settings()
    if not settings.source_enabled("ga4"):
        return {"skipped": "disabled"}
    today = datetime.utcnow().date()
    schedule = [(3, False), (2, True), (1, True)]
    results = []
    with session_scope() as db:
        properties = ensure_connections(db)
        for offset, provisional in schedule:
            day = today - timedelta(days=offset)
            for prop in properties:
                results.append(
                    sync_ga4_day(
                        db,
                        property_id=prop.property_id,
                        day=day,
                        provisional=provisional,
                    )
                )
    return {"days": [(today - timedelta(days=o)).isoformat() for o, _ in schedule], "results": results}


@celery_app.task(name="ga4.realtime_snapshot")
def ga4_realtime_snapshot(property_id: str):
    """Operational only: writes ga4_realtime_snapshots, never KPI history."""
    with session_scope() as db:
        return capture_realtime(db, property_id=property_id)


@celery_app.task(name="ga4.stale_check")
def ga4_stale_check():
    """Alert (via logs) when a configured GA4 connection has gone stale."""
    with session_scope() as db:
        stale = stale_connections(db)
        for row in stale:
            logger.warning(
                "GA4 connection %s has no successful sync since %s",
                row.property_id,
                row.last_success_at,
            )
        if not get_settings().source_enabled("ga4"):
            return {"skipped": "disabled", "stale": len(stale)}
        return {"stale": len(stale)}


@celery_app.task(name="ahrefs.rank_snapshot")
def ahrefs_rank_snapshot(domain: str, day: str | None = None):
    with session_scope() as db:
        return sync_rank_snapshot(db, domain=domain, day=date.fromisoformat(day) if day else None)


@celery_app.task(name="ahrefs.refdomains")
def ahrefs_refdomains(domain: str, day: str | None = None):
    with session_scope() as db:
        return sync_refdomains(db, domain=domain, day=date.fromisoformat(day) if day else None)


@celery_app.task(name="ahrefs.usage_check")
def ahrefs_usage_check():
    with session_scope() as db:
        return ahrefs_check_usage(db)


@celery_app.task(name="ahrefs.domain_sweep")
def ahrefs_domain_sweep():
    """Bounded daily sweep; no-op until approval and domain list are configured."""
    settings = get_settings()
    if not (settings.source_enabled("ahrefs") and settings.source_approved("ahrefs")):
        return {"skipped": "not_approved"}
    results = []
    with session_scope() as db:
        for domain in settings.ahrefs_domain_list:
            results.append(sync_rank_snapshot(db, domain=domain))
    return {"results": results}


@celery_app.task(name="dataforseo.daily_refresh")
def dataforseo_daily_refresh():
    """Daily DataForSEO snapshot pull (beat at 05:45 UTC).

    Keeps ``latest_snapshot()`` fresh so analysis runs and Zeus recommendations
    always have today's keyword estimates without anyone remembering the manual
    admin refresh. No-ops when DataForSEO is disabled/unconfigured, and skips
    when a snapshot was already pulled today (so a manual re-trigger the same
    day does not spend twice). A failed pull — including a low account
    balance — is logged and swallowed: yesterday's snapshot stays latest and
    the next daily run retries. Cost is bounded by
    ``DATAFORSEO_MAX_COST_PER_REFRESH`` in the client.
    """
    ready, reason = dataforseo_readiness(get_settings())
    if not ready:
        logger.info("DataForSEO daily refresh skipped: %s", reason)
        return {"skipped": reason}
    with session_scope() as db:
        latest = latest_dataforseo_snapshot(db)
        if latest is not None and latest.collected_at is not None:
            collected_day = (
                latest.collected_at.astimezone(UTC).date()
                if latest.collected_at.tzinfo
                else latest.collected_at.date()
            )
            if collected_day >= datetime.now(UTC).date():
                logger.info("DataForSEO daily refresh skipped: snapshot %s already pulled today", latest.id)
                return {"skipped": "already_pulled_today", "snapshot_id": str(latest.id)}
        try:
            snapshot = refresh_dataforseo_snapshot(db, created_by="celery-beat:daily")
        except DataForSeoError as exc:
            logger.error("DataForSEO daily refresh failed (%s): %s", exc.error_code, exc)
            return {"error": str(exc), "error_code": exc.error_code}
    keyword_count = snapshot.get("summary", {}).get("keywords", len(snapshot.get("keywords") or []))
    logger.info(
        "DataForSEO daily refresh stored snapshot %s (%s keywords, $%.4f)",
        snapshot.get("snapshot_id"),
        keyword_count,
        snapshot.get("cost_usd") or 0.0,
    )
    return {
        "snapshot_id": snapshot.get("snapshot_id"),
        "keyword_count": keyword_count,
        "cost_usd": snapshot.get("cost_usd"),
        "status": snapshot.get("status"),
    }


@celery_app.task(name="serper.search")
def serper_search(query: str, language: str | None = None, region: str | None = None):
    with session_scope() as db:
        return serper_run_search(db, query=query, language=language, region=region)


@celery_app.task(name="alsoasked.account")
def alsoasked_account():
    return alsoasked_check_account()


@celery_app.task(name="alsoasked.search")
def alsoasked_search(
    terms: list[str],
    language: str | None = None,
    region: str | None = None,
    depth: int | None = None,
    fresh: bool = False,
):
    with session_scope() as db:
        return alsoasked_run_search(
            db,
            terms=terms,
            language=language,
            region=region,
            depth=depth,
            fresh=fresh,
        )


@celery_app.task(name="ubersuggest.mcp_report")
def ubersuggest_report(domain: str, report_type: str, lang: str = "en", loc_id: str = "2840"):
    with session_scope() as db:
        return ubersuggest_mcp_report(db, domain=domain, report_type=report_type, lang=lang, loc_id=loc_id)


@celery_app.task(name="visby.summary_sync")
def visby_summary(domain: str, project_id: str):
    with session_scope() as db:
        return visby_mcp_summary(db, domain=domain, project_id=project_id)


@celery_app.task(name="ubersuggest.domain_sweep")
def ubersuggest_domain_sweep():
    """Weekly, bounded MCP sweep. No-op until kill switch and approval are set."""
    settings = get_settings()
    if not (settings.source_enabled("ubersuggest") and settings.source_approved("ubersuggest")):
        return {"skipped": "not_approved"}
    results = []
    with session_scope() as db:
        for domain in settings.ubersuggest_domain_list:
            for report_type in ("domain_keywords", "top_pages", "backlinks"):
                results.append(ubersuggest_mcp_report(db, domain=domain, report_type=report_type))
    return {"results": results}


@celery_app.task(name="visby.project_sweep")
def visby_project_sweep():
    """Weekly snapshot sweep; no browser automation, no CAPTCHA/2FA bypass."""
    settings = get_settings()
    if not (settings.source_enabled("visby") and settings.source_approved("visby")):
        return {"skipped": "not_approved"}
    results = []
    with session_scope() as db:
        for domain in settings.visby_domain_list:
            results.append(visby_mcp_summary(db, domain=domain, project_id=domain))
    return {"results": results}


@celery_app.task(name="visby.modules_weekly")
def visby_modules_weekly():
    """Bounded weekly import of sanctioned local CSVs only.

    No MCP tools are called: the existing OAuth token is not valid, and module
    endpoints have no sanctioned live tool. Without an explicitly configured
    source directory (and files in it) this is a no-op.
    """
    settings = get_settings()
    if not (settings.source_enabled("visby") and settings.source_approved("visby")):
        return {"skipped": "not_approved"}
    configured = os.environ.get("VISBY_MODULE_SOURCE_DIR", "").strip()
    if not configured or not Path(configured).is_dir():
        return {"skipped": "no_sanctioned_source"}
    pending = []
    for domain in settings.visby_domain_list[:5]:
        for module in MODULES:
            path = Path(configured) / f"{module}.csv"
            if path.is_file() and path.stat().st_size <= 20 * 1024 * 1024:
                pending.append((module, domain, path))
    if not pending:
        return {"skipped": "no_sanctioned_source"}
    results = []
    with session_scope() as db:
        for module, domain, path in pending:
            results.append(
                import_module_csv(
                    db,
                    module=module,
                    domain=domain,
                    project_id=domain,
                    content=path.read_bytes(),
                    file_name=path.name,
                )
            )
    return {"results": results}


@celery_app.task(
    name="analysis.full_plan",
    soft_time_limit=AGENT_SOFT_LIMIT,
    time_limit=AGENT_HARD_LIMIT,
)
def full_plan_generate(run_id: str, plan_id: str):
    """Doc 153 Phase 2 for one approved skeleton, off the HTTP request."""
    from app.services.analysis.full_plan import generate_full_plan_by_id

    with session_scope() as db:
        return generate_full_plan_by_id(db, run_id, plan_id)


@celery_app.task(
    name="analysis.build",
    soft_time_limit=ANALYSIS_SOFT_LIMIT,
    time_limit=ANALYSIS_HARD_LIMIT,
)
def analysis_build(started_by: str = "weekly_schedule"):
    """Run a full analysis: collect, fuse, score keywords across all domains."""
    from app.services.analysis.overseer import active_run

    with session_scope() as db:
        running = active_run(db)
        if running is not None:
            # A double click or the weekly beat landing mid-run: skip, don't
            # pay for a second parallel run.
            logger.warning("analysis.build skipped: run %s is still in progress", running.id)
            return {"run_id": str(running.id), "status": "skipped_already_running"}
        run = run_analysis(db, started_by=started_by)
        return {
            "run_id": str(run.id),
            "status": run.status,
            "summary": run.summary,
            "keyword_count": run.keyword_count,
        }
