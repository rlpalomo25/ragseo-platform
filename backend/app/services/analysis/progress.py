"""Derived progress for one analysis run, from artifacts it has committed.

The overseer does not store a progress field: it commits keyword signals,
then the executive summary, then the Intel Pack / Router Decision /
Strategist / Execution Plan batches, in that order. So stage state is
derived honestly from what is actually in the database for the run:

- a stage with its committed artifact present is ``done``;
- on a running/queued run the first stage without one is ``active`` and
  the rest ``pending``;
- on a failed run the first stage without one is ``failed`` (the stage it
  died in) and the rest ``pending``;
- on a completed run a stage without an artifact is ``unavailable``
  (that generator failed/was skipped; see the run summary text).
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session as DBSession

from app.models.analysis import (
    AnalysisKeywordSignal,
    AnalysisRun,
    ExecutionPlanBatch,
    IntelPackBatch,
    RouterDecisionBatch,
    StrategicDirectiveBatch,
)

STAGE_LABELS = {
    "analyst": "Collect evidence & score keywords (Analyst)",
    "summary": "Executive summary",
    "intel_pack": "Intel Pack (Doc 300)",
    "router": "Router Decision (Doc 306)",
    "strategist": "Strategic Directive (Doc 304)",
    "execution_plan": "Execution Plan skeletons (Doc 153)",
}
STAGE_KEYS = list(STAGE_LABELS)


def _batch_for(db: DBSession, model: Any, run_id: Any) -> Any | None:
    return db.query(model).filter_by(run_id=run_id).first()


def run_progress(db: DBSession, run: AnalysisRun) -> dict[str, Any]:
    signal_count = db.query(AnalysisKeywordSignal).filter_by(run_id=run.id).count()
    batches = {
        "intel_pack": _batch_for(db, IntelPackBatch, run.id),
        "router": _batch_for(db, RouterDecisionBatch, run.id),
        "strategist": _batch_for(db, StrategicDirectiveBatch, run.id),
        "execution_plan": _batch_for(db, ExecutionPlanBatch, run.id),
    }
    done: dict[str, bool] = {
        "analyst": signal_count > 0,
        "summary": bool(run.analyst_summary),
        **{key: batch is not None for key, batch in batches.items()},
    }
    details_done = {
        "analyst": f"{signal_count} keywords scored and stored",
        "summary": "Executive summary written",
    }
    for key, batch in batches.items():
        if batch is not None:
            details_done[key] = f"Batch {batch.status}"

    stages: list[dict[str, Any]] = []
    first_open_seen = False
    for key in STAGE_KEYS:
        if done[key]:
            status = "done"
            detail = details_done[key]
        elif run.status == "completed":
            status = "unavailable"
            detail = "No artifact stored for this run (see run summary)"
        elif not first_open_seen:
            status = "failed" if run.status == "failed" else "active"
            first_open_seen = True
            if key == "analyst":
                detail = (
                    "Scoring stores all keywords in one commit when finished — "
                    "no partial results are shown before then"
                )
            elif status == "failed":
                detail = "The run failed during this stage"
            else:
                detail = "In progress"
        else:
            status = "pending"
            detail = "Waiting for earlier stages"
        stages.append({"key": key, "label": STAGE_LABELS[key], "status": status, "detail": detail})

    def _aware(value: datetime) -> datetime:
        return value if value.tzinfo else value.replace(tzinfo=UTC)

    end = _aware(run.completed_at) if run.completed_at else datetime.now(UTC)
    elapsed = None
    if run.started_at is not None:
        elapsed = max(0, int((end - _aware(run.started_at)).total_seconds()))
    return {
        "run": {
            "id": str(run.id),
            "status": run.status,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "started_by": run.started_by,
            "keyword_count": run.keyword_count or signal_count,
            "signal_count": signal_count,
            "error_message": run.error_message,
            "summary": run.summary,
            "elapsed_seconds": elapsed,
        },
        "stages": stages,
        "stages_done": sum(1 for s in done.values() if s),
        "stages_total": len(STAGE_KEYS),
    }


def latest_progress(db: DBSession) -> dict[str, Any]:
    """Progress for the active run if one is running, else the latest run."""
    from app.services.analysis.overseer import active_run

    run = active_run(db) or (db.query(AnalysisRun).order_by(AnalysisRun.started_at.desc()).first())
    if run is None:
        return {"run": None, "stages": [], "stages_done": 0, "stages_total": len(STAGE_KEYS)}
    return run_progress(db, run)
