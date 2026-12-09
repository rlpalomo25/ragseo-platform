
"""RAGSEO Analyst Agent.

Reads fused keyword evidence from all measurement sources and produces
structured analysis: revenue signals, confidence assessments, opportunity
flags, and actionable recommendations. Operates on batches of keywords
for a single domain so the LLM has full context.

The analyst replaces the hardcoded decision tree in rules.py. The
deterministic rules remain as a fallback when the LLM is unavailable.
"""

import json
import logging
from typing import Any

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.orm import Session as DBSession

from app.config import get_settings
from app.services.agent_runner import build_retrieval_context
from app.services.agents.llm_output import extract_json
from app.services.doctrine import load_governing_docs
from app.services.llm_client import call_llm

logger = logging.getLogger(__name__)

ANALYST_SYSTEM_PROMPT = """You are the RAGSEO Search Intelligence Analyst. You receive measured keyword data from multiple sources (Google Search Console, GA4, SERP analysis, Ahrefs, Ubersuggest, Visby AI, lead tracking, call tracking) and produce rigorous, evidence-based analysis.

## Your role
- You read RAW EVIDENCE — clicks, impressions, positions, volumes, leads, calls, SERP features, AI overviews, content gaps — and determine what each keyword means for the business.
- You NEVER invent data. If a source is null, say it's missing. Never guess a volume, a position, or a conversion number.
- You are the analyst. The numbers inform your judgment, but YOU make the call on revenue potential, confidence, and what to do next.

## Revenue Signal Rules (from Doc 300)
- **high**: Real leads or calls exist for this keyword — actual business conversions.
- **medium**: Measured search traffic (GSC impressions/clicks) but no keyword-level conversion proof.
- **low**: Only estimated volume or SERP presence without measured traffic.
- **conflicting**: Sources disagree (e.g., high volume but zero traffic, or traffic exists but conversion data contradicts).

## Data Confidence Rules (from Doc 300)
- **high**: 3+ independent sources corroborate, OR conversions + measured traffic.
- **medium**: GSC data + at least one supporting source, OR GSC alone.
- **low**: Estimates only, no measured traffic.

## Flags (apply ONLY when evidence supports them)
- `near_page_1`: GSC average position 4-20 (striking distance).
- `high_impressions_low_ctr`: >100 impressions, CTR <5% — title/description needs work.
- `ai_overview_gap`: AI Overview present in SERP but we're not cited.
- `content_gap`: SERP shows content types or topics we don't cover.
- `weak_serp_position`: Our tracked SERP position > 20.
- `priority_keyword`: Only if it appears in the priority list provided.

## Output format
For each keyword, return a JSON object. Your response must be a JSON array of objects, one per keyword, in the same order as the input. Each object:
```json
{
  "keyword": "the keyword exactly as given",
  "revenue_signal": "high|medium|low|conflicting",
  "revenue_signal_reason": "2-3 sentences explaining your reasoning citing specific numbers",
  "data_confidence": "high|medium|low",
  "requires_human_review": true/false,
  "flags": ["flag_name", ...],
  "recommendation": "1-2 sentence actionable recommendation for the content team",
  "insight": "1 sentence key insight about this keyword's business value"
}
```

## Human review triggers
Flag `requires_human_review: true` when:
- Conversions exist but no GSC traffic to explain the channel.
- Volume estimate exists but no measured traffic (is the volume real?).
- Both revenue_signal and data_confidence are "low" (not enough to decide).
- Sources genuinely conflict with each other.

## Rules
- Respond with ONLY the JSON array. No markdown fences, no commentary.
- Every keyword in the input must appear in your output, in order.
- Use only the flag names listed above.
- Be specific in reasons: cite impression counts, click counts, positions, volumes. Never say "significant traffic" — say "1,247 impressions, 83 clicks".
"""

SUMMARY_SYSTEM_PROMPT = """You are the RAGSEO Search Intelligence Analyst writing an executive summary of an analysis run.

You will receive aggregate statistics and the top opportunities from an analysis. Write:
1. A 2-3 paragraph executive summary of what the data shows.
2. A list of 3-5 top strategic actions the team should take, in priority order.

Be specific. Cite numbers. Never invent data. Write for a marketing director who needs to make decisions.

Return ONLY a JSON object:
```json
{
  "summary": "The executive summary paragraphs...",
  "top_actions": [
    "First priority action with specific numbers...",
    "Second priority action...",
    ...
  ]
}
```
"""


class KeywordAnalysis(BaseModel):
    keyword: str = Field(min_length=1)
    revenue_signal: str = Field(pattern=r"^(high|medium|low|conflicting)$")
    revenue_signal_reason: str = Field(min_length=10)
    data_confidence: str = Field(pattern=r"^(high|medium|low)$")
    requires_human_review: bool
    flags: list[str] = []
    recommendation: str = ""
    insight: str = ""

    @field_validator("flags", mode="before")
    @classmethod
    def coerce_flags(cls, v: Any) -> list[str]:
        if isinstance(v, str):
            return [f.strip() for f in v.split(",") if f.strip()]
        if isinstance(v, list):
            return [str(f).strip() for f in v if f]
        return []

    @field_validator("revenue_signal", mode="before")
    @classmethod
    def coerce_revenue(cls, v: str) -> str:
        v = str(v).strip().lower()
        if v in {"high", "medium", "low", "conflicting"}:
            return v
        return "low"

    @field_validator("data_confidence", mode="before")
    @classmethod
    def coerce_confidence(cls, v: str) -> str:
        v = str(v).strip().lower()
        if v in {"high", "medium", "low"}:
            return v
        return "low"


VALID_FLAGS = {
    "near_page_1", "high_impressions_low_ctr", "ai_overview_gap",
    "content_gap", "weak_serp_position", "priority_keyword",
}


def _format_keyword_evidence(keyword: str, evidence: dict) -> str:
    """Format one keyword's evidence block for the analyst prompt."""
    lines = [f"### {keyword}"]
    for source, data in evidence.items():
        if data is None:
            continue
        lines.append(f"  {source}:")
        if isinstance(data, dict):
            for k, v in data.items():
                if v is not None:
                    lines.append(f"    {k}: {v}")
        else:
            lines.append(f"    {data}")
    return "\n".join(lines)


def analyze_keyword_batch(
    db: DBSession,
    keywords: list[dict],
    domain: str,
    brand: str,
    priority_keywords: set[str],
    build_phase: int,
    domain_context: dict | None = None,
) -> list[KeywordAnalysis]:
    """Send a batch of keyword evidence to the analyst LLM.

    Each item in `keywords` has keys: keyword, gsc, ga4, serp, ahrefs,
    ubersuggest, visby, leads, calls (each a dict or None).

    Returns a list of KeywordAnalysis in the same order.
    """
    # Build the evidence section
    evidence_blocks = []
    for kw in keywords:
        evidence_blocks.append(
            _format_keyword_evidence(kw["keyword"], {
                "GSC (28 days)": kw.get("gsc"),
                "GA4 (7 days)": kw.get("ga4"),
                "SERP": kw.get("serp"),
                "Ahrefs": kw.get("ahrefs"),
                "Ubersuggest": kw.get("ubersuggest"),
                "Visby AI": kw.get("visby"),
                "Leads (7 days)": kw.get("leads"),
                "Calls (7 days)": kw.get("calls"),
            })
        )

    # Doc 300 explicitly requires these governing documents before analysis.
    # Doc 210 is left out: it is only in the old Drive archive, not the Source
    # Manifest, so loading it would only add a NOT FOUND marker.
    # load_governing_docs inserts a visible NOT FOUND marker when a required
    # document is absent, so the Analyst cannot silently invent coverage.
    governing_context, doctrine_provenance = load_governing_docs(
        db,
        ["300", "111", "150", "306"],
        max_chars_each=get_settings().agent_doc_max_chars,
    )
    supplementary_context, _ = build_retrieval_context(
        db, "Doc 300 keyword revenue signal analysis", top_k=4,
    )

    priority_note = ""
    if priority_keywords:
        present = [kw["keyword"] for kw in keywords if kw["keyword"] in priority_keywords]
        if present:
            priority_note = (
                "\n## Priority Keywords (flag these as priority_keyword)\n"
                + ", ".join(present)
            )

    domain_context_text = ""
    if domain_context:
        domain_context_text = f"""
## Domain-level measurement context
These measurements apply to {domain} as a whole. They MUST NOT be attributed
to an individual keyword. Use them only to describe overall measurement
coverage and confidence:
{json.dumps(domain_context, indent=2)}
"""

    user_message = f"""## Domain: {domain} (brand: {brand})
## Build Phase: {build_phase}
## Keyword Count: {len(keywords)}
{priority_note}
{domain_context_text}

## Governing Doctrine Documents
Doc 210 (Revenue Intelligence / Opportunity Score) is archived and not loaded: do not compute, estimate or cite an Opportunity Score; rank on the supplied evidence only.
{governing_context if governing_context else "(no governing doctrine loaded)"}
## Loaded Doctrine Provenance
{json.dumps(doctrine_provenance, indent=2)}

## Supplementary Doctrine Retrieval
{supplementary_context if supplementary_context else "(no supplementary doctrine loaded)"}

## Keyword Evidence
{chr(10).join(evidence_blocks)}

Analyze each keyword and return the JSON array."""

    response = call_llm(
        system_prompt=ANALYST_SYSTEM_PROMPT,
        user_message=user_message,
        max_tokens=min(len(keywords) * 400, 16000),
    )

    # Parse the response
    results = _parse_batch_response(response, [kw["keyword"] for kw in keywords])

    # Validate flags
    for r in results:
        r.flags = [f for f in r.flags if f in VALID_FLAGS]

    return results


def _parse_batch_response(
    response: str,
    expected_keywords: list[str],
) -> list[KeywordAnalysis]:
    """Parse and validate the analyst's JSON array response."""
    # Try to extract JSON array
    text = response.strip()
    if text.startswith("```"):
        text = text.split("```", 1)[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.rsplit("```", 1)[0].strip()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        # Try extracting a JSON array from the response
        start = text.find("[")
        end = text.rfind("]")
        if start >= 0 and end > start:
            try:
                parsed = json.loads(text[start:end + 1])
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Analyst response is not valid JSON. First 500 chars: {text[:500]}"
                ) from exc
        else:
            raise ValueError(
                f"Analyst response contains no JSON array. First 500 chars: {text[:500]}"
            ) from None

    if not isinstance(parsed, list):
        raise ValueError(f"Analyst response is not a JSON array, got {type(parsed).__name__}")

    results: list[KeywordAnalysis] = []
    for i, item in enumerate(parsed):
        if not isinstance(item, dict):
            logger.warning("Analyst batch item %d is not a dict, skipping", i)
            continue
        try:
            analysis = KeywordAnalysis(**item)
            results.append(analysis)
        except ValidationError as e:
            logger.warning("Analyst batch item %d failed validation: %s", i, e)
            # Create a fallback with the keyword name
            kw_name = item.get("keyword", expected_keywords[i] if i < len(expected_keywords) else f"unknown_{i}")
            results.append(KeywordAnalysis(
                keyword=kw_name,
                revenue_signal="low",
                revenue_signal_reason="Analyst output failed validation; falling back to low signal.",
                data_confidence="low",
                requires_human_review=True,
                flags=[],
                recommendation="Manual review needed — automated analysis was inconclusive.",
                insight="Analysis validation error.",
            ))

    # Check completeness
    result_keywords = {r.keyword.lower() for r in results}
    for expected in expected_keywords:
        if expected.lower() not in result_keywords:
            logger.warning("Analyst missed keyword: %s", expected)
            results.append(KeywordAnalysis(
                keyword=expected,
                revenue_signal="low",
                revenue_signal_reason="Keyword was not returned by the analyst; requires manual review.",
                data_confidence="low",
                requires_human_review=True,
                flags=[],
                recommendation="Analyst did not return this keyword — review manually.",
                insight="Missing from analyst output.",
            ))

    return results


def generate_run_summary(
    db: DBSession,
    stats: dict,
    domain_breakdown: list[dict],
    top_opportunities: list[dict],
) -> dict[str, Any]:
    """Generate an executive summary for a completed analysis run.

    Returns {"summary": str, "top_actions": list[str]}.
    """
    user_message = f"""## Run Statistics
- Total keywords: {stats.get('keyword_count', 0)}
- High revenue: {stats.get('high_revenue_count', 0)}
- Near page 1: {stats.get('near_page1_count', 0)}
- Needs human review: {stats.get('requires_review_count', 0)}
- Total GSC impressions: {stats.get('total_impressions', 0)}
- Total GSC clicks: {stats.get('total_clicks', 0)}
- Average position (impressions-weighted across tracked keywords): {stats.get('avg_position', 'N/A')}

## Domain Breakdown
{json.dumps(domain_breakdown, indent=2)}

## Top 10 Opportunities (by rank score)
{json.dumps(top_opportunities, indent=2)}

Write the executive summary and top actions."""

    response = call_llm(
        system_prompt=SUMMARY_SYSTEM_PROMPT,
        user_message=user_message,
        max_tokens=2000,
    )

    parsed = extract_json(response)
    if parsed and "summary" in parsed:
        return {
            "summary": parsed["summary"],
            "top_actions": parsed.get("top_actions", []),
        }

    # Fallback: use the raw text as summary
    return {
        "summary": response.strip()[:2000],
        "top_actions": [],
    }
