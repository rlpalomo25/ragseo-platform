"""Deterministic checks for brand-fact rules an LLM auditor can miss.

Each rule comes from Doc 114 (Brand Fact Registry), Doc 316 §3 and Doc 328.
They run on every draft in plain Python, so a known critical fail can never
pass just because the model overlooked it. Findings use the Auditor's finding
shape and are merged into its verdict (a critical fail forces FAIL).
"""

from __future__ import annotations

import re

# AEGIS 5X and the five guardians are ™ (TM filing), never ® (Doc 114 §2).
_TM_ONLY = r"(AEGIS\s*5X|PitchPerfect|ShingleSafe|CopperCare|HydroVortex|SelfClean(?:™)?\s*Mesh|SelfClean)"
_TM_AS_REGISTERED = re.compile(_TM_ONLY + r"\s*(®|\(R\))")

# Warranty-claim rate figures Doc 114 marks as stale (current figure: 0.009%).
_STALE_WARRANTY = re.compile(r"0\.0*0001\s?%|0\.0008\s?%|0\.00008\s?%")

# Doc 114: do NOT claim "we have never paid a claim".
_NEVER_PAID = re.compile(
    r"never\s+(?:paid|had|received)\s+(?:a\s+|one\s+|any\s+)?(?:single\s+)?(?:warranty\s+)?claims?",
    re.I,
)

# "9 patents" is Karen Sager's personal count: author bios only, never a
# trust bar (Doc 114 §4.2). The trust-bar figure is "17+ patents insured by IPISC".
_NINE_PATENTS = re.compile(r"\b(?:9|nine)\s+(?:utility\s+)?patents?\b", re.I)

# MasterShield-only product-performance stats (Doc 114 §5.2).
_MS_ONLY_STATS = re.compile(r"0\.009\s?%|ASTM\s*B117", re.I)

# A dollar figure that is not part of a range ("$1,200-$2,400", "$12 to $25").
_DOLLAR = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?")
_RANGE_NEAR = re.compile(r"(?:\u2013|\u2014|-|\bto\b|\bper\b|/)", re.I)

_MARKS = re.compile(r"[™®]")


def _finding(check: str, severity: str, status: str, notes: str) -> dict:
    return {
        "check": f"[auto] {check}",
        "severity": severity,
        "status": status,
        "scope": "content",
        "notes": notes,
    }


def _snippet(text: str, match: re.Match, width: int = 40) -> str:
    start = max(match.start() - width, 0)
    return " ".join(text[start : match.end() + width].split())


def _is_price_range(text: str, match: re.Match) -> bool:
    before = text[max(match.start() - 6, 0) : match.start()]
    after = text[match.end() : match.end() + 6]
    return bool(_RANGE_NEAR.search(before) or _RANGE_NEAR.search(after))


def run_fact_checks(content: str, meta: dict | None, brand: str | None) -> list[dict]:
    """Return Auditor-shaped findings for every rule the draft breaks."""
    findings: list[dict] = []
    meta = meta or {}

    for match in _TM_AS_REGISTERED.finditer(content):
        findings.append(
            _finding(
                "Trademark status (Doc 114 §2)",
                "critical",
                "fail",
                f"'{match.group(1)}' is ™, never ®. Found: \"{_snippet(content, match)}\"",
            )
        )

    for match in _STALE_WARRANTY.finditer(content):
        findings.append(
            _finding(
                "Warranty claim rate (Doc 114)",
                "critical",
                "fail",
                f"Stale figure {match.group(0)}; the current figure is 0.009%.",
            )
        )

    for match in _NEVER_PAID.finditer(content):
        findings.append(
            _finding(
                "Never-paid-a-claim wording (Doc 114)",
                "critical",
                "fail",
                f"Doc 114 forbids this claim. Found: \"{_snippet(content, match)}\"",
            )
        )

    for line in content.splitlines():
        match = _NINE_PATENTS.search(line)
        if match and "karen" not in line.lower():
            findings.append(
                _finding(
                    "Trust-bar patent count (Doc 114 §4.2)",
                    "critical",
                    "fail",
                    "'9 patents' is Karen Sager's personal count, for her bio only. "
                    "Use '17+ patents insured by IPISC'.",
                )
            )

    if brand in {"kleangutter", "mmgg"}:
        for match in _MS_ONLY_STATS.finditer(content):
            findings.append(
                _finding(
                    "MasterShield-only stat on another brand (Doc 114 §5.2)",
                    "critical",
                    "fail",
                    f"{match.group(0)} is a MasterShield-only product stat.",
                )
            )

    for match in _DOLLAR.finditer(content):
        if not _is_price_range(content, match):
            findings.append(
                _finding(
                    "Fixed price (Doc 316 §3, Doc 110 Constraint 15)",
                    "major",
                    "warn",
                    f"Single price {match.group(0)}: use a category range routed to the "
                    "dealer's free estimate, never a fixed installed price.",
                )
            )

    for field in ("meta_title", "meta_description"):
        value = meta.get(field) or ""
        if _MARKS.search(value):
            findings.append(
                _finding(
                    "Trademark symbols in meta (Doc 316 §3)",
                    "major",
                    "fail",
                    f"{field} contains ™/®; symbols belong in on-page copy only.",
                )
            )

    return findings
