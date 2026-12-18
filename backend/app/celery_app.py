from celery import Celery
from celery.schedules import crontab

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "ragseo",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    # A hung LLM call must not permanently occupy one of the two worker slots.
    # Hard-limit worker loss is deliberate: with acks_late + reject_on_worker_lost
    # the task is redelivered and run_agent re-runs, resetting a stale running row.
    task_soft_time_limit=600,
    task_time_limit=900,
    # Long LLM work runs on its own queue/worker (celery-analysis-worker) with
    # per-task limits set on the task decorators in app/tasks.py.
    task_routes={
        "analysis.build": {"queue": "analysis"},
        "analysis.full_plan": {"queue": "analysis"},
    },
    task_reject_on_worker_lost=True,
    worker_cancel_long_running_tasks_on_connection_loss=True,
    broker_connection_retry_on_startup=True,
    broker_connection_max_retries=10,
    result_expires=60 * 60,
    beat_schedule={
        # Registered task name is "doctrine.reconcile" (explicit name= in
        # app/tasks.py); beat must reference that, not the module path — the
        # old "app.tasks.reconcile_doctrine" never matched a registered task
        # so the hourly reconcile silently never ran.
        "doctrine-reconcile-hourly": {
            "task": "doctrine.reconcile",
            "schedule": crontab(minute=0),  # hourly at :00
        },
        # Fix 8: prune_expired_sessions was implemented but never scheduled.
        # Sessions expire after session_expiry_hours (24h), so every 6h is
        # far more frequent than needed; picks up stragglers promptly anyway.
        "session-prune": {
            "task": "auth.prune_sessions",
            "schedule": crontab(minute=30, hour="*/6"),
        },
        # Fix 5: reclaim AgentTasks stuck in `running` (worker lost / revoked
        # on connection loss). Runs every 5 min; cheap scan on an indexed
        # status column, only acting on tasks idle past the 30-min threshold.
        "task-sweeper": {
            "task": "pipeline.sweep_stale",
            "schedule": crontab(minute="*/5"),
        },
        # GSC: D-3 is final; D-2/D-1 stay provisional until they age into final.
        # Both tasks no-op unless the source kill switches are on.
        "gsc-daily-finalize": {
            "task": "gsc.daily_finalize",
            "schedule": crontab(minute=10, hour=4),
        },
        "gsc-provisional-refresh": {
            "task": "gsc.provisional_refresh",
            "schedule": crontab(minute=40, hour=6),
        },
        # GA4: D-3 final, D-2/D-1 provisional. Realtime is admin-triggered only.
        "ga4-daily-refresh": {
            "task": "ga4.daily_refresh",
            "schedule": crontab(minute=20, hour=4),
        },
        "ga4-stale-check": {
            "task": "ga4.stale_check",
            "schedule": crontab(minute=0, hour=7),
        },
        # Paid sources: beat entries no-op until their written approval flags
        # and kill switches are both enabled.
        # DataForSEO: daily snapshot pull so analysis/Zeus always have fresh
        # keyword estimates. The task no-ops unless the source is enabled and
        # configured, skips if already pulled today, and is cost-capped by
        # DATAFORSEO_MAX_COST_PER_REFRESH. Manual admin refresh stays available.
        "dataforseo-daily-refresh": {
            "task": "dataforseo.daily_refresh",
            "schedule": crontab(minute=45, hour=5),  # daily 05:45 UTC
        },
        "ahrefs-usage-check": {
            "task": "ahrefs.usage_check",
            "schedule": crontab(minute=0, hour=3),
        },
        "ahrefs-domain-sweep": {
            "task": "ahrefs.domain_sweep",
            "schedule": crontab(minute=0, hour=5, day_of_week=1),
        },
        # Ubersuggest/Visby also stay inert until their written-approval flags
        # and kill switches are enabled; no browser automation is scheduled.
        "ubersuggest-weekly-sweep": {
            "task": "ubersuggest.domain_sweep",
            "schedule": crontab(minute=15, hour=4, day_of_week=2),
        },
        "visby-weekly-summary": {
            "task": "visby.project_sweep",
            "schedule": crontab(minute=0, hour=7, day_of_week=1),
        },
        # Local CSVs only; inert unless the sanctioned source directory exists.
        "visby-weekly-modules": {
            "task": "visby.modules_weekly",
            "schedule": crontab(minute=30, hour=7, day_of_week=1),
        },
    },
)
