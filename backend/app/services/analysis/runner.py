"""Analysis runner: delegates to the overseer for the full pipeline.

This module is kept as the public entry point so tasks.py and tests
import from the same place. The actual orchestration lives in overseer.py.
"""

from sqlalchemy.orm import Session as DBSession

from app.models import AnalysisRun
from app.services.analysis.overseer import run_analysis  # re-export


def run_analysis_legacy(db: DBSession, started_by: str) -> AnalysisRun:
    """Legacy deterministic-only runner (kept for reference/testing)."""
    return run_analysis(db, started_by)
