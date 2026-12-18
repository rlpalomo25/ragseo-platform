"""Zeus mission view: one article's full journey in a single payload.

Aggregates the job, its agent stages, the linked execution plan (skeleton +
full plan), and the analysis artifacts that produced the plan (analyst
signal, Intel Pack, Router Decision, Strategic Directive) so the frontend
can render a step-by-step mission timeline with approvals and chat in one
place. Read-only: mutations stay on the existing job/plan endpoints.
"""

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session as DBSession

from app.models import (
    AnalysisKeywordSignal,
    AnalysisRun,
    ExecutionPlanBatch,
    ExecutionPlanItem,
    IntelPack,
    IntelPackBatch,
    RouterDecision,
    RouterDecisionBatch,
    StrategicDirective,
    StrategicDirectiveBatch,
)
from app.models.agent_task import AgentTask
from app.models.job import AgentJob, JobStage
from app.services.analysis.rules import MIN_RECOMMENDATION_IMPRESSIONS, MIN_RECOMMENDATION_VOLUME


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None and hasattr(value, "isoformat") else value


def _stage_details(db: DBSession, job: AgentJob) -> list[dict[str, Any]]:
    stages = db.query(JobStage).filter(JobStage.job_id == job.id).order_by(JobStage.sequence.asc()).all()
    details = []
    for stage in stages:
        task = db.query(AgentTask).filter(AgentTask.id == stage.task_id).first() if stage.task_id else None
        details.append(
            {
                "id": str(stage.id),
                "sequence": stage.sequence,
                "agent_type": stage.agent_type,
                "status": stage.status,
                "task_status": task.status if task else None,
                "feedback": stage.feedback,
                "error_message": task.error_message if task else None,
                "output_data": task.output_data if task else None,
            }
        )
    return details


def _latest_stage(stages: list[dict], agent_type: str) -> dict | None:
    for stage in reversed(stages):
        if stage["agent_type"] == agent_type:
            return stage
    return None


def _writer_output(stage: dict | None) -> dict:
    if not stage or not isinstance(stage.get("output_data"), dict):
        return {}
    return stage["output_data"].get("output") or {}


def _plan_summary(db: DBSession, plan: ExecutionPlanItem | None) -> dict[str, Any] | None:
    if plan is None:
        return None
    batch = db.query(ExecutionPlanBatch).filter(ExecutionPlanBatch.id == plan.batch_id).first()
    skeleton = plan.skeleton or {}
    full = plan.full_plan_payload or {}
    structure = full.get("structure") or {}
    return {
        "run_id": str(batch.run_id) if batch else None,
        "execution_plan_id": plan.execution_plan_id,
        "keyword": plan.keyword,
        "brand": plan.brand,
        "page_type": plan.page_type,
        "page_subtype": plan.page_subtype,
        "plan_status": plan.plan_status,
        "human_approval_status": plan.human_approval_status,
        "page_map_status": plan.page_map_status,
        "page_map_confirmed": bool(plan.page_map_confirmed),
        "canonical_url": plan.canonical_url,
        "skeleton": {
            "h1": skeleton.get("h1"),
            "win_vector": skeleton.get("win_vector"),
            "content_angle": skeleton.get("content_angle"),
            "intent_verdict": skeleton.get("intent_verdict"),
            "h2_sections": [s.get("h2") for s in skeleton.get("h2_sections", [])],
        },
        "full_plan": {
            "generated": bool(full),
            "h1": structure.get("h1") or skeleton.get("h1"),
            "h2_sections": [s.get("h2") for s in structure.get("h2_sections", [])],
            "primary_cta": (full.get("cta_plan") or {}).get("primary_cta"),
            "trust_level": (full.get("execution_targets") or {}).get("trust_level"),
            "generated_at": _iso(plan.full_plan_generated_at),
            "validation_errors": plan.full_plan_validation_errors or [],
        },
    }


def _row_text(row: Any, fields: list[str]) -> dict[str, Any]:
    return {field: _iso(getattr(row, field, None)) for field in fields}


def _analysis_for_plan(db: DBSession, plan: ExecutionPlanItem | None) -> dict[str, Any] | None:
    if plan is None:
        return None
    batch = db.query(ExecutionPlanBatch).filter(ExecutionPlanBatch.id == plan.batch_id).first()
    if batch is None:
        return None
    run_id = batch.run_id
    run = db.query(AnalysisRun).filter(AnalysisRun.id == run_id).first()
    keyword = (plan.keyword or "").strip().lower()

    signal = (
        db.query(AnalysisKeywordSignal)
        .filter(
            AnalysisKeywordSignal.run_id == run_id,
            AnalysisKeywordSignal.keyword == keyword,
        )
        .first()
    )
    intel = (
        db.query(IntelPack)
        .join(IntelPackBatch, IntelPack.batch_id == IntelPackBatch.id)
        .filter(IntelPackBatch.run_id == run_id)
        .all()
    )
    intel_row = next((p for p in intel if (p.keyword or "").strip().lower() == keyword), None)
    router = (
        db.query(RouterDecision)
        .join(RouterDecisionBatch, RouterDecision.batch_id == RouterDecisionBatch.id)
        .filter(RouterDecisionBatch.run_id == run_id)
        .all()
    )
    router_row = next((d for d in router if (d.keyword or "").strip().lower() == keyword), None)
    # RouterDecisionBatch.run_id may not exist on older rows; fall back via intel batch link.
    if router_row is None and intel_row is not None:
        alt = db.query(RouterDecision).filter(RouterDecision.intel_pack_id == intel_row.id).first()
        router_row = alt
    directive = (
        db.query(StrategicDirective)
        .join(StrategicDirectiveBatch, StrategicDirective.batch_id == StrategicDirectiveBatch.id)
        .filter(StrategicDirectiveBatch.run_id == run_id)
        .all()
    )
    directive_row = next((d for d in directive if (d.keyword or "").strip().lower() == keyword), None)

    return {
        "run": (
            {
                "id": str(run.id),
                "status": run.status,
                "summary": run.summary,
                "keyword_count": run.keyword_count,
                "started_at": _iso(run.started_at),
                "completed_at": _iso(run.completed_at),
            }
            if run
            else None
        ),
        "analyst_signal": (_row_text(signal, ANALYST_SIGNAL_FIELDS) if signal else None),
        "intel_pack": (
            _row_text(
                intel_row,
                [
                    "keyword",
                    "keyword_type",
                    "win_vector",
                    "pillar_alignment",
                    "cluster_role",
                    "revenue_signal",
                    "revenue_justification",
                    "search_volume",
                    "competitive_gap",
                    "top_competitor",
                    "data_confidence",
                    "brand_deployment_recommendation",
                    "requires_human_review",
                ],
            )
            if intel_row
            else None
        ),
        "router_decision": (
            _row_text(
                router_row,
                [
                    "keyword",
                    "intent",
                    "buyer_state",
                    "evaluation_state",
                    "brand",
                    "page_type",
                    "deployment_mode",
                    "deployment_reason",
                    "canonical_url",
                    "cannibalization_status",
                    "next_agent",
                    "confidence",
                    "requires_human_review",
                ],
            )
            if router_row
            else None
        ),
        "strategic_directive": (
            _row_text(
                directive_row,
                [
                    "keyword",
                    "directive_type",
                    "business_objective",
                    "target_audience",
                    "evidence_requirements",
                    "prohibited_claims",
                    "content_angle",
                    "primary_cta_intent",
                ],
            )
            if directive_row
            else None
        ),
    }


def _stage_status(stage: dict | None) -> str:
    if stage is None:
        return "pending"
    if stage["status"] == "completed":
        return "done"
    if stage["status"] == "failed":
        return "failed"
    if stage["status"] in ("running", "dispatched"):
        return "active"
    return "pending"


def build_steps(
    *,
    job: AgentJob,
    stages: list[dict],
    plan: dict[str, Any] | None,
    analysis: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Ordered Olympus steps for the mission timeline (status derived, read-only)."""
    writer = _latest_stage(stages, "writer")
    auditor = _latest_stage(stages, "auditor")
    router_stage = _latest_stage(stages, "router")
    audit_output = _writer_output(auditor)
    verdict = audit_output.get("verdict")

    def present(value: Any) -> str:
        return "done" if value else "pending"

    steps = [
        {
            "key": "analyst",
            "god": "Clio",
            "label": "Analyst",
            "subtitle": "Keyword evidence scored",
            "status": "unavailable" if analysis is None else present(analysis.get("analyst_signal")),
            "agent": "analyst",
        },
        {
            "key": "intel",
            "god": "Pythia",
            "label": "Intel Pack",
            "subtitle": "Doc 300 evidence pack",
            "status": "unavailable" if analysis is None else present(analysis.get("intel_pack")),
            "agent": "router",
        },
        {
            "key": "router",
            "god": "Hermes",
            "label": "Router Decision",
            "subtitle": "Doc 306 routing",
            "status": (
                present(analysis.get("router_decision"))
                if analysis is not None
                else _stage_status(router_stage)
            ),
            "agent": "router",
        },
        {
            "key": "strategist",
            "god": "Athena",
            "label": "Strategist",
            "subtitle": "Doc 304 strategic directive",
            "status": "unavailable" if analysis is None else present(analysis.get("strategic_directive")),
            "agent": "router",
        },
        {
            "key": "skeleton",
            "god": "Daedalus",
            "label": "Blueprint Skeleton",
            "subtitle": "Doc 153 direction checkpoint",
            "status": (
                "unavailable"
                if plan is None
                else "failed"
                if plan["plan_status"] == "rejected"
                else "done"
                if plan["plan_status"] in ("skeleton_approved", "pending_sot", "approved")
                else "active"
            ),
            "agent": "router",
        },
        {
            "key": "fullplan",
            "god": "Hephaestus",
            "label": "Full Plan",
            "subtitle": "Doc 153 Phase 2 structured plan",
            "status": (
                "unavailable"
                if plan is None
                else "done"
                if plan["full_plan"]["generated"]
                else "active"
                if plan["plan_status"] == "skeleton_approved"
                else "pending"
            ),
            "agent": "writer",
        },
        {
            "key": "writer",
            "god": "Apollo",
            "label": "Writer Draft",
            "subtitle": "Draft from the approved plan",
            "status": _stage_status(writer),
            "agent": "writer",
        },
        {
            "key": "auditor",
            "god": "Artemis",
            "label": "Auditor",
            "subtitle": "Doc 328 gate review",
            "status": ("failed" if verdict == "fail" else _stage_status(auditor)),
            "agent": "auditor",
        },
        {
            "key": "approval",
            "god": "Themis",
            "label": "Final Judgement",
            "subtitle": "Your approval of the article",
            "status": (
                "done"
                if job.status == "approved"
                else "failed"
                if job.status == "cancelled"
                else "active"
                if job.status == "awaiting_approval"
                else "pending"
            ),
            "agent": "auditor",
        },
        {
            "key": "export",
            "god": "Iris",
            "label": "Export",
            "subtitle": "Markdown out to WordPress",
            "status": "done" if job.status == "approved" else "pending",
            "agent": "auditor",
        },
    ]
    return steps


def mission_for_job(db: DBSession, job: AgentJob) -> dict[str, Any]:
    stages = _stage_details(db, job)
    plan_row = None
    if job.source_plan_id:
        plan_row = db.query(ExecutionPlanItem).filter(ExecutionPlanItem.id == job.source_plan_id).first()
    plan = _plan_summary(db, plan_row)
    analysis = _analysis_for_plan(db, plan_row)

    writer = _latest_stage(stages, "writer")
    auditor = _latest_stage(stages, "auditor")
    writer_output = _writer_output(writer)
    audit_output = _writer_output(auditor)

    return {
        "job": {
            "id": str(job.id),
            "title": job.title,
            "brand": job.brand,
            "content_type": job.content_type,
            "status": job.status,
            "request": job.request,
            "notes": job.notes,
            "revision_count": job.revision_count,
            "max_revisions": job.max_revisions,
            "source_plan_id": str(job.source_plan_id) if job.source_plan_id else None,
            "created_at": _iso(job.created_at),
            "updated_at": _iso(job.updated_at),
        },
        "stages": stages,
        "plan": plan,
        "analysis": analysis,
        "draft": {
            "markdown": writer_output.get("content_markdown"),
            "title": writer_output.get("title"),
            "meta_title": writer_output.get("meta_title"),
            "provenance": writer.get("output_data", {}).get("provenance", []) if writer else [],
        },
        "audit": {
            "verdict": audit_output.get("verdict"),
            "summary": audit_output.get("summary"),
            "findings": audit_output.get("findings") or [],
            "gate_ledger": audit_output.get("gate_ledger") or [],
            "counts": audit_output.get("counts"),
        },
        "steps": build_steps(job=job, stages=stages, plan=plan, analysis=analysis),
    }


def recommendations(db: DBSession, limit: int = 10) -> dict[str, Any]:
    """Analyst-first starting point: best keywords from the latest completed run.

    Ranked by the signal rank_score (revenue/confidence/flags/impressions).
    Each entry carries its execution plan when one exists so the UI can
    walk it straight into skeleton/full-plan approval and writer creation.
    """
    run = (
        db.query(AnalysisRun)
        .filter(AnalysisRun.status == "completed")
        .order_by(AnalysisRun.started_at.desc())
        .first()
    )
    if run is None:
        return {"run": None, "recommendations": []}

    from app.models import AnalysisKeywordSignal as _Signal

    all_signals = (
        db.query(_Signal)
        .filter(_Signal.run_id == run.id)
        .order_by(_Signal.rank_score.desc())
        .all()
    )
    intel_rows = (
        db.query(IntelPack)
        .join(IntelPackBatch, IntelPack.batch_id == IntelPackBatch.id)
        .filter(IntelPackBatch.run_id == run.id)
        .all()
    )
    intel_by_keyword = {
        (row.keyword or "").strip().lower(): row
        for row in intel_rows
    }

    def recommendation_tier(signal: _Signal) -> tuple[str, str]:
        leads = int(signal.leads_count or 0)
        calls = int(signal.calls_count or 0)
        clicks = int(signal.gsc_clicks or 0)
        impressions = int(signal.gsc_impressions or 0)
        volume = signal.dataforseo_volume or signal.ahrefs_volume or signal.ubersuggest_volume
        if leads or calls:
            return "conversion_signal", "Keyword-level leads or calls are recorded."
        if clicks > 0 or impressions >= MIN_RECOMMENDATION_IMPRESSIONS:
            return "measured_demand", (
                f"Measured search demand: {impressions} impressions and {clicks} clicks."
            )
        if volume is not None and volume >= MIN_RECOMMENDATION_VOLUME:
            return "estimated_demand", f"Estimated search volume: {int(volume)}."
        return "research_only", (
            "Insufficient demand evidence: fewer than 25 impressions, no clicks, "
            "and no volume estimate of at least 100."
        )

    ranked = []
    for signal in all_signals:
        tier, tier_reason = recommendation_tier(signal)
        if tier != "research_only":
            ranked.append((signal, tier, tier_reason, intel_by_keyword.get((signal.keyword or "").strip().lower())))
    signals = ranked[: max(1, min(limit, 50))]

    def plan_for(keyword: str) -> dict[str, Any] | None:
        rows = (
            db.query(ExecutionPlanItem)
            .filter(ExecutionPlanItem.keyword == keyword)
            .order_by(ExecutionPlanItem.created_at.desc())
            .all()
        )
        plan = next(
            (p for p in rows if (p.keyword or "").strip().lower() == keyword.strip().lower()),
            None,
        )
        if plan is None and rows:
            plan = rows[0]
        if plan is None:
            return None
        batch = db.query(ExecutionPlanBatch).filter(ExecutionPlanBatch.id == plan.batch_id).first()
        return {
            "execution_plan_id": plan.execution_plan_id,
            "run_id": str(batch.run_id) if batch else None,
            "plan_status": plan.plan_status,
            "human_approval_status": plan.human_approval_status,
            "page_map_status": plan.page_map_status,
            "page_map_confirmed": bool(plan.page_map_confirmed),
            "has_full_plan": plan.full_plan_payload is not None,
            "brand": plan.brand,
            "page_type": plan.page_type,
        }

    return {
        "run": {
            "id": str(run.id),
            "status": run.status,
            "keyword_count": run.keyword_count,
            "completed_at": _iso(run.completed_at),
            "summary": run.summary,
        },
        "recommendations": [
            {
                "keyword": s.keyword,
                "domain": s.domain,
                "brand": s.brand,
                "rank_score": s.rank_score,
                "revenue_signal": s.revenue_signal,
                "revenue_signal_reason": s.revenue_signal_reason,
                "data_confidence": s.data_confidence,
                "requires_human_review": bool(s.requires_human_review),
                "recommendation_tier": tier,
                "recommendation_reason": tier_reason,
                "keyword_type": intel.keyword_type if intel else None,
                "cluster_role": intel.cluster_role if intel else None,
                "pillar_alignment": intel.pillar_alignment if intel else None,
                "flags": s.flags,
                "gsc_impressions": s.gsc_impressions,
                "gsc_clicks": s.gsc_clicks,
                "gsc_position": s.gsc_position,
                "dataforseo_volume": s.dataforseo_volume,
                "dataforseo_difficulty": s.dataforseo_difficulty,
                "dataforseo_cpc": s.dataforseo_cpc,
                "analyst_recommendation": s.analyst_recommendation,
                "analyst_insight": s.analyst_insight,
                "plan": plan_for(s.keyword or ""),
            }
            for s, tier, tier_reason, intel in signals
        ],
    }


ANALYST_SIGNAL_FIELDS = [
    "keyword",
    "domain",
    "brand",
    "revenue_signal",
    "revenue_signal_reason",
    "data_confidence",
    "requires_human_review",
    "flags",
    "rank_score",
    "gsc_impressions",
    "gsc_clicks",
    "gsc_ctr",
    "gsc_position",
    "gsc_pages",
    "ga4_sessions",
    "ga4_conversions",
    "ga4_conversion_rate",
    "dataforseo_volume",
    "dataforseo_difficulty",
    "dataforseo_cpc",
    "dataforseo_trend",
    "ahrefs_volume",
    "ahrefs_difficulty",
    "ubersuggest_volume",
    "ubersuggest_difficulty",
    "serp_page_type",
    "serp_ai_overview",
    "serp_our_position",
    "serp_top_competitor",
    "serp_question_count",
    "visby_ai_visibility",
    "visby_citation_count",
    "leads_count",
    "calls_count",
    "analyst_recommendation",
    "analyst_insight",
]


def analyst_signal_lines(signal: dict[str, Any]) -> str:
    """One-line-per-field rendering of an analyst signal dict (nulls skipped)."""
    parts = []
    for field in ANALYST_SIGNAL_FIELDS:
        value = signal.get(field)
        if value is None or value == "":
            continue
        text = str(value)
        if len(text) > 400:
            text = text[:400] + "…"
        parts.append(f"{field}={text}")
    return "; ".join(parts)


def analyst_signal_for_run(
    db: DBSession, run_id: UUID, keyword: str, domain: str | None = None
) -> AnalysisKeywordSignal | None:
    query = db.query(AnalysisKeywordSignal).filter(
        AnalysisKeywordSignal.run_id == run_id,
        AnalysisKeywordSignal.keyword == (keyword or "").strip().lower(),
    )
    if domain:
        query = query.filter(AnalysisKeywordSignal.domain == domain)
    return query.first()


def analyst_signal_context(db: DBSession, run_id: UUID, keyword: str, domain: str | None = None) -> str:
    """Full evidence + judgment text for one keyword in one run (for Clio chat)."""
    signal = analyst_signal_for_run(db, run_id, keyword, domain)
    if signal is None:
        return ""
    return analyst_signal_lines(_row_text(signal, ANALYST_SIGNAL_FIELDS))


def mission_context_text(db: DBSession, job_id: UUID) -> str:
    """Compact, prompt-ready summary of one job for Zeus-scoped chat."""
    job = db.query(AgentJob).filter(AgentJob.id == job_id).first()
    if job is None:
        return ""
    mission = mission_for_job(db, job)
    plan = mission["plan"] or {}
    lines = [
        f"Zeus mission context for job {job.id}:",
        f"- Title: {job.title} | Brand: {job.brand} | Type: {job.content_type} | Status: {job.status}",
        f"- Original request: {(job.request or '')[:600]}",
    ]
    if plan:
        lines.append(
            f"- Linked plan {plan.get('execution_plan_id')}: keyword={plan.get('keyword')} "
            f"brand={plan.get('brand')} page_type={plan.get('page_type')} "
            f"plan_status={plan.get('plan_status')} canonical_url={plan.get('canonical_url')}"
        )
        lines.append(f"- Skeleton H1: {(plan.get('skeleton') or {}).get('h1')}")
        lines.append("- Skeleton H2 order: " + " > ".join(plan.get("skeleton", {}).get("h2_sections") or []))
        lines.append(
            "- Full plan H2 order: " + " > ".join(plan.get("full_plan", {}).get("h2_sections") or [])
        )
    analysis = mission.get("analysis") or {}
    signal = analysis.get("analyst_signal") or {}
    if signal:
        lines.append("- Analyst signal: " + analyst_signal_lines(signal))
    for stage in mission["stages"]:
        lines.append(
            f"- Stage {stage['sequence']} {stage['agent_type']}: {stage['status']}"
            + (f" feedback: {stage['feedback'][:300]}" if stage.get("feedback") else "")
            + (f" error: {stage['error_message'][:300]}" if stage.get("error_message") else "")
        )
    audit = mission.get("audit") or {}
    if audit.get("verdict"):
        lines.append(f"- Latest audit verdict: {audit['verdict']} — {str(audit.get('summary') or '')[:400]}")
        for finding in (audit.get("findings") or [])[:8]:
            lines.append(
                f"  audit finding: {finding.get('check')} [{finding.get('severity')}/{finding.get('status')}] "
                f"{str(finding.get('notes') or '')[:240]}"
            )
    draft_md = (mission.get("draft") or {}).get("markdown") or ""
    if draft_md:
        lines.append(f"- Latest draft ({len(draft_md)} chars, first 6000):\n{draft_md[:6000]}")
    return "\n".join(lines)[:14000]
