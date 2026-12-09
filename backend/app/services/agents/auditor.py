
"""RAGSEO Auditor Agent.

Audits a content draft against the Doc 328 auditor rubric (loaded live from
the corpus, not hardcoded) plus brand context when provided. Returns a
structured verdict — pass / pass_with_notes / fail — with per-check findings.
A critical-severity failure always forces an overall FAIL, mirroring Doc 328's
critical-fail rule.
"""

import json
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.models.agent_task import AgentTask
from app.services.agent_runner import build_retrieval_context
from app.services.agents.fact_checks import draft_counts, run_fact_checks
from app.services.agents.llm_output import extract_json, generate_validated
from app.services.doctrine import (
    AUDITOR_CORE_DOCS,
    BRAND_CONFIG,
    detect_brand,
    kb_docs_for,
    load_governing_docs,
)
from app.services.llm_client import CACHE_BREAK, call_llm

AUDITOR_SYSTEM_PROMPT = """You are the RAGSEO Auditor Agent (Doc 328). You audit a Stage 1 (Markdown) draft against the Doc 328 rubric provided to you. You are strict and evidence-based, and you never invent checks that are not in the rubric or the supplementary doctrine.

## Verdict Rules (Doc 328 Phase 3 "Pass/Fail Decision")
- Any item on Doc 328's Critical Fail list that fails => "fail". There is no score that overrides it.
- Passes every Critical item but has Non-Critical issues => "pass_with_notes".
- Passes everything => "pass".
- A finding for a Critical Fail item uses severity "critical" and status "fail".
- A Non-Critical issue or a "Flag only" item uses status "warn" (severity "minor" or "note"). Never mark a Non-Critical issue as "fail".
- Facts: MasterShield facts must be in Doc 114-KB (KB Master Library, publishable rows); a claim that appears only in Doc 114-KBH (internal only, needs review, retired) or in neither is a critical fail. Usage rules (trademarks, attribution, locks): Doc 114. Klean Gutter / MMGG facts: Doc 114 and the brand module. Citations and Scope Notes: Doc 113. Brand vs. dealer: Doc 110 Constraint 15.

## Stage scoping (Doc 328 "Audit Stages")
- "content" scope = the draft's substance: structure and H2/H3 architecture,
  claims and evidence, trust flow, CTA placement and phrasing, brand voice,
  AEGIS guardians, keyword intent, plan adherence, FAQ provenance.
- "packaging" scope = Stage 2 (HTML) production format only: YAML front matter
  object form, embedded stylesheet / CSS, JSON-LD serialization, Publish-
  Readiness Manifest, URL slug mechanics, Tech-Sources <ol> markup, Doc 194
  callout CSS classes. Doc 328 applies these at Stage 2, so mark them
  "packaging"; they are tracked and do not block this Stage 1 verdict.

## System counts
The user message includes counts computed by code (H1s, words, marks, images,
reading level). Use those numbers; do not recount them.

## Output Format (mandatory)
Return ONLY a JSON object:
```json
{
  "verdict": "pass" | "pass_with_notes" | "fail",
  "summary": "plain summary for Karen, at most 120 words: what must change, or why it passes",
  "findings": [
    {"check": "Doc 328 gate name", "severity": "critical|minor|note",
     "status": "fail|warn", "scope": "content|packaging",
     "notes": "the problem, a short quote or count as evidence, and the fix (at most 40 words)"}
  ],
  "gate_ledger": [
    {"gate": "Doc 328 gate name", "result": "PASS|FAIL|FLAG|N/A", "proof": "one-line quote or count"}
  ]
}
```
- "findings" lists every gate that is FAIL or FLAG (the "Needs Your Attention" items). These go back to the Writer.
- "gate_ledger" is Doc 328's Full Gate Ledger: every gate you checked, including passes, each with a one-line minimal proof. An audit without the ledger is not a completed audit (Doc 328 "How This Gate Proves It Ran").
- Keep each proof under 20 words."""


class AuditFinding(BaseModel):
    check: str = Field(min_length=1)
    severity: Literal["critical", "major", "minor", "note"] = "minor"
    status: Literal["pass", "fail", "warn", "n/a"] = "warn"
    scope: Literal["content", "packaging"] = "content"
    notes: str = ""

    @field_validator("status", mode="before")
    @classmethod
    def coerce_status(cls, v):
        if isinstance(v, str):
            v = v.strip().lower()
            if v in {"pass", "fail", "warn", "n/a"}:
                return v
            return "warn"
        return v

    @field_validator("scope", mode="before")
    @classmethod
    def coerce_scope(cls, v):
        if isinstance(v, str):
            v = v.strip().lower()
            if v in {"content", "packaging"}:
                return v
            return "content"
        return v


class GateLedgerEntry(BaseModel):
    gate: str = Field(min_length=1)
    result: Literal["PASS", "FAIL", "FLAG", "N/A"] = "FLAG"
    proof: str = ""

    @field_validator("result", mode="before")
    @classmethod
    def coerce_result(cls, v):
        if isinstance(v, str):
            v = v.strip().upper()
            if v in {"PASS", "FAIL", "FLAG", "N/A"}:
                return v
            return "FLAG"
        return v


class AuditorOutput(BaseModel):
    verdict: Literal["pass", "pass_with_notes", "fail"]
    summary: str = ""
    findings: list[AuditFinding] = []
    gate_ledger: list[GateLedgerEntry] = []


def _load_content(db: DBSession, input_data: dict) -> tuple[str, dict]:
    content = input_data.get("content")
    if content:
        return content, {}

    source_task_id = input_data.get("source_task_id")
    if source_task_id:
        task = db.query(AgentTask).filter(AgentTask.id == UUID(str(source_task_id))).first()
        if not task:
            raise ValueError(f"Source task {source_task_id} not found")
        output = (task.output_data or {}).get("output") or {}
        content = output.get("content_markdown")
        if not content:
            raise ValueError(f"Source task {source_task_id} has no content_markdown")
        meta = {
            k: output.get(k)
            for k in ("title", "meta_title", "meta_description", "archetype", "content_type", "brand")
            if output.get(k)
        }
        return content, meta

    raise ValueError("Provide either 'content' or 'source_task_id' in input_data")


def run_auditor(db: DBSession, input_data: dict) -> dict:
    content, draft_meta = _load_content(db, input_data)

    brand_input = input_data.get("brand") or ""
    brand = detect_brand(brand_input) if brand_input else detect_brand(content)

    # Governing doctrine: Doc 328 rubric + brand module for tone-anchor checks.
    governing_nums = ["328"]
    config = BRAND_CONFIG.get(brand)
    if config:
        governing_nums.append(config["brand_module"])
    for num in AUDITOR_CORE_DOCS + kb_docs_for(brand, "auditor"):
        if num not in governing_nums:
            governing_nums.append(num)
    governing_context, provenance = load_governing_docs(
        db, governing_nums, max_chars_each=get_settings().agent_doc_max_chars
    )

    supplement_context, sources = build_retrieval_context(
        db,
        f"audit checks {input_data.get('content_type') or ''} {brand}".strip(),
        top_k=6,
    )
    loaded_numbers = {p["doc_number"] for p in provenance}
    extra_sources = [s for s in sources if s["doc_number"] not in loaded_numbers]

    plan_context = ""
    execution_plan = input_data.get("execution_plan")
    if execution_plan:
        plan_context = f"""
## Approved Execution Plan (Doc 153 Phase 2 — audit against this, not an assumption)
The plan below was human-approved. Treat its locked fields as required checks:
H1, H2 headings and their order, meta title, canonical URL, CTA plan, narrative
roles, prohibited moves, honesty constraints, execution targets, required
entities, internal links, and FAQ questions. Flag any drift as an audit finding;
do not invent plan requirements the plan does not contain.

```json
{json.dumps(execution_plan, indent=2, sort_keys=True)}
```
"""

    counts, count_findings = draft_counts(content, draft_meta, execution_plan)

    user_message = f"""## Audit Rubric (Doc 328, live version) and fact authorities
For MasterShield, Doc 114-KB (KB Master Library) is the source for every brand fact;
Doc 114-KBH lists claims that are NOT cleared. Doc 114 governs trademark and
attribution usage (and is the fact source for Klean Gutter and MMGG).
Doc 113 is the source for every outside citation; a cited claim with no Scope
Note, or stated beyond its Scope Note, is a finding. Doc 110 Constraint 15
governs brand vs. dealer language. Doc 192 defines the deliverable shape.

{governing_context}
{CACHE_BREAK}
## Supplementary Doctrine Excerpts
{supplement_context if extra_sources else "(none beyond the rubric)"}

## Brand
{brand}

## Draft Metadata (provided by the writer — audit against this, not an assumed YAML block)
{draft_meta if draft_meta else "(no metadata provided)"}
{plan_context}

## System Counts (computed by code; use these numbers)
```json
{json.dumps(counts, indent=2, ensure_ascii=False)}
```

## Content Draft Under Audit
{content}

Run the audit and return your JSON verdict."""

    def _validate(response: str):
        parsed_json = extract_json(response)
        if parsed_json is None:
            raise ValueError(
                "Your reply did not contain a parseable JSON object. "
                "Reply with ONLY the JSON verdict object and nothing else."
            )
        try:
            return parsed_json, AuditorOutput(**parsed_json)
        except ValidationError as e:
            raise ValueError(f"Auditor output failed validation: {e}") from e

    # One repair attempt covers both unparseable JSON and schema errors.
    _parsed, result = generate_validated(
        call_llm,
        system_prompt=AUDITOR_SYSTEM_PROMPT,
        user_message=user_message,
        validate=_validate,
        max_tokens=16384,
    )

    scoped_demoted = False
    if get_settings().scope_packaging_checks:
        for f in result.findings:
            if f.scope == "packaging":
                demoted = False
                if f.severity == "critical":
                    f.severity = "major"
                    demoted = True
                if f.status == "fail":
                    f.status = "warn"
                    demoted = True
                if demoted:
                    scoped_demoted = True
                    f.notes = (f.notes + " [Scoped: Doc 192 packaging until Phase 4]").strip()

    # Deterministic checks for Doc 114 / Doc 328 critical fails and the
    # Counts Block gates. They run on every draft, whatever the model noticed.
    fact_findings = run_fact_checks(content, draft_meta, brand) + count_findings
    if not result.gate_ledger:
        fact_findings.append(
            {
                "check": "[auto] Full Gate Ledger (Doc 328)",
                "severity": "minor",
                "status": "warn",
                "scope": "content",
                "notes": "The auditor returned no gate ledger, so passing gates are unproven. Re-run the audit.",
            }
        )
    result.findings.extend(AuditFinding(**finding) for finding in fact_findings)

    # Doc 328 has two kinds of issue: Critical (blocks) and Non-Critical (a
    # note). A non-critical item marked "fail" is a flag, not a block.
    for f in result.findings:
        if f.status == "fail" and f.severity in ("minor", "note"):
            f.status = "warn"

    output = result.model_dump()
    output["counts"] = counts

    blocking = [
        f for f in result.findings
        if f.status == "fail" and f.severity in ("critical", "major") and f.scope == "content"
    ]
    flagged = [f for f in result.findings if f.status in ("fail", "warn")]
    if blocking and output["verdict"] != "fail":
        output["verdict"] = "fail"
        output["summary"] = (
            output["summary"] + "\n\nVerdict forced to FAIL: one or more critical checks failed."
        ).strip()
    elif not blocking and output["verdict"] == "fail" and scoped_demoted:
        # Only Stage 2 packaging checks were blocking, not content failures.
        output["verdict"] = "pass_with_notes"
        output["summary"] = (
            output["summary"] + "\n\nStage 2 packaging checks are tracked, not blocking, "
            "at the Markdown stage; no content-critical fails remain."
        ).strip()
    elif output["verdict"] == "pass" and flagged:
        # Doc 328: passes every Critical item but has Non-Critical issues.
        output["verdict"] = "pass_with_notes"

    result_payload = {
        "agent": "auditor",
        "brand": brand,
        "provenance": provenance,
        "supplementary_sources": extra_sources,
        "output": output,
    }
    if execution_plan:
        result_payload["execution_plan_id"] = input_data.get("execution_plan_id")
    return result_payload
