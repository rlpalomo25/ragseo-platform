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
                f"Stale figure {match.group(0)}. Use only a warranty figure that is in the KB Master Library (Doc 114-KB).",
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
                    "Use only a patent count that is in the KB Master Library (Doc 114-KB).",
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
                    "Trademark symbols in meta (Doc 316 §3, Doc 328 Title/H1)",
                    "critical",
                    "fail",
                    f"{field} contains ™/®; symbols belong in on-page copy only.",
                )
            )

    return findings


# ---------------------------------------------------------------------------
# Doc 328 Counts Block, computed in code
# ---------------------------------------------------------------------------

_IMAGE_MARKER = re.compile(
    r"\U0001F4F7|!\[|<figure|\[(?:image|photo|diagram)\b|^\s*(?:image|photo|diagram)( note)?\s*:",
    re.I,
)
_CTA_MARKER = re.compile(r"\bCTA\b|\[button|\.cta\b", re.I)
_MARK_USE = re.compile(r"([A-Za-z][\w.]*(?:\s5X)?)\s*([™®])")
_VOWEL_GROUPS = re.compile(r"[aeiouy]+", re.I)
_SENTENCE_END = re.compile(r"[.!?]+(?:\s|$)")
_WORD = re.compile(r"[A-Za-z][A-Za-z'\u2019-]*")


def _strip_front_matter(content: str) -> list[str]:
    lines = content.splitlines()
    if lines and lines[0].strip() == "---":
        for i, line in enumerate(lines[1:], start=1):
            if line.strip() == "---":
                return lines[i + 1 :]
    return lines


def _body_lines(content: str) -> list[str]:
    out, in_code = [], False
    for line in _strip_front_matter(content):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if not in_code:
            out.append(line)
    return out


def _syllables(word: str) -> int:
    word = word.lower().strip("'\u2019-")
    if len(word) <= 3:
        return 1
    if word.endswith("e") and not word.endswith(("le", "ee")):
        word = word[:-1]
    return max(1, len(_VOWEL_GROUPS.findall(word)))


def _reading_grade(prose_lines: list[str]) -> float | None:
    text = " ".join(prose_lines)
    words = _WORD.findall(text)
    sentences = max(1, len(_SENTENCE_END.findall(text)))
    if len(words) < 100:
        return None
    syllables = sum(_syllables(w) for w in words)
    grade = 0.39 * (len(words) / sentences) + 11.8 * (syllables / len(words)) - 15.59
    return round(grade, 1)


def draft_counts(content: str, meta: dict | None, plan: dict | None = None) -> tuple[dict, list[dict]]:
    """Doc 328's Counts Block plus the mechanical gates that follow from it."""
    meta = meta or {}
    lines = _body_lines(content)
    h1s = [line for line in lines if re.match(r"#\s+\S", line)]
    prose = [
        line
        for line in lines
        if line.strip() and not re.match(r"\s*(#|\||[-*+]\s|\d+\.\s|>|<)", line)
    ]
    marks: dict[str, int] = {}
    for match in _MARK_USE.finditer(content):
        key = f"{match.group(1)}{match.group(2)}"
        marks[key] = marks.get(key, 0) + 1

    budget = None
    if plan:
        budget = (((plan.get("media_plan") or {}).get("image_budget")) or {}).get("value")

    counts = {
        "stage": "1 (Markdown)",
        "words": len(_WORD.findall("\n".join(lines))),
        "h1_count": len(h1s),
        "em_dashes": content.count("—"),
        "image_markers": sum(1 for line in lines if _IMAGE_MARKER.search(line)),
        "image_budget": budget,
        "cta_markers": sum(1 for line in lines if _CTA_MARKER.search(line)),
        "trademark_marks": marks,
        "meta_title_chars": len(meta.get("meta_title") or ""),
        "reading_grade": _reading_grade(prose),
    }

    findings: list[dict] = []
    if counts["h1_count"] != 1:
        findings.append(
            _finding(
                "Single H1 (Doc 328)",
                "critical",
                "fail",
                f"Found {counts['h1_count']} H1 headings; the page needs exactly one.",
            )
        )
    if counts["meta_title_chars"] > 60:
        findings.append(
            _finding(
                "Title length (Doc 328 Title/H1)",
                "critical",
                "fail",
                f"Meta title is {counts['meta_title_chars']} characters; the limit is 60.",
            )
        )
    if isinstance(budget, int) and counts["image_markers"] < budget:
        findings.append(
            _finding(
                "Media budget (Doc 328 §4B)",
                "minor",
                "warn",
                f"Found {counts['image_markers']} image notes; the plan's image_budget is {budget}. "
                "Confirm every image slot has a placeholder note.",
            )
        )
    grade = counts["reading_grade"]
    if grade is not None and not 6 <= grade <= 8:
        findings.append(
            _finding(
                "Reading level (Doc 328 §4D)",
                "minor",
                "warn",
                f"Computed Flesch-Kincaid grade {grade}; the target is grade 6-8.",
            )
        )
    return counts, findings
