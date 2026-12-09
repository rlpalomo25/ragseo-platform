"""MasterShield KB Master Library -> doctrine markdown.

Karen's Google Sheet "MasterShield_KB_Master_Library" is the source of truth
for MasterShield facts (Roberto, Dec 9, 2026). Its "Master Consolidated" tab is
turned into two doctrine docs that the Writer and Auditor load:

* Doc 114-KB  - rows cleared for public use: visibility "Internal + Dealer"
  and an approved review status. This is the only fact list the Writer may use.
* Doc 114-KBH - every other row (Internal Only, needs review, retired). The
  Auditor uses it to flag a draft that states one of these claims.

Refresh with ``scripts/sync_kb_library.py`` (from the live sheet or an .xlsx
export), then reingest doctrine.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime

SHEET_TAB = "Master Consolidated"
PUBLISHABLE_DOC = "Doc 114-KB_ MasterShield KB Master Library (Publishable Facts).md"
HOLD_DOC = "Doc 114-KBH_ MasterShield KB Master Library (Not Cleared for Publication).md"

_HEADER_FIRST = "Theme Cluster"
_FACT_COL = "Fact / Quote / Proof Point / FAQ Answer"

_APPROVED = re.compile(r"\bapproved\b|^\s*ready\b", re.I)
_NOT_APPROVED = re.compile(r"\bnot\s+approved\b|\bunapproved\b", re.I)
_DATE_ONLY = re.compile(r"^\s*\d{4}-\d{2}-\d{2}(\s+00:00:00)?\s*$")
_RETIRED = re.compile(r"\bretired\b|\bsuperseded\b|\bdo not use\b", re.I)
_NEEDS = re.compile(r"needs|verify|verification|pending|hold", re.I)


@dataclass
class KBRow:
    kb_id: str
    theme: str
    source_tab: str
    keyword: str
    pillar: str
    extraction_type: str
    text: str
    visibility: str
    source_url: str
    review_status: str
    notes: str

    @property
    def status_class(self) -> str:
        return classify_status(self.review_status)

    @property
    def publishable(self) -> bool:
        return self.visibility.lower().startswith("internal + dealer") and self.status_class == "approved"


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime | date):
        return value.strftime("%Y-%m-%d")
    return " ".join(str(value).split())


def classify_status(status: str) -> str:
    """approved | retired | needs_review | unclear, from the free-text Review Status."""
    text = (status or "").strip()
    if not text:
        return "unclear"
    if _APPROVED.search(text) and not _NOT_APPROVED.search(text):
        return "approved"
    if _DATE_ONLY.match(text):
        # A bare date in Review Status is how Karen stamped a batch approval.
        return "approved"
    if text.lower().startswith("resolved"):
        return "retired" if _RETIRED.search(text) else "approved"
    if _NEEDS.search(text):
        return "needs_review"
    return "unclear"


def parse_rows(values: Iterable[Sequence]) -> list[KBRow]:
    """Parse the Master Consolidated tab (list of rows, any cell types)."""
    rows: list[KBRow] = []
    header: list[str] | None = None
    extraction_type = ""
    for raw in values:
        cells = [_cell(v) for v in raw]
        if not any(cells):
            continue
        if header is None:
            if cells[0] == _HEADER_FIRST and _FACT_COL in cells:
                header = cells
            continue
        if cells[0].startswith("Type:"):
            extraction_type = cells[0].split(":", 1)[1].strip()
            continue
        record = dict(zip(header, cells + [""] * (len(header) - len(cells)), strict=False))
        text = record.get(_FACT_COL, "")
        if not text or cells[0].upper().startswith("THEME CLUSTER"):
            continue
        rows.append(
            KBRow(
                kb_id=f"KB-{len(rows) + 1:04d}",
                theme=record.get("Theme Cluster", ""),
                source_tab=record.get("Source Tab", ""),
                keyword=record.get("Main Keyword", ""),
                pillar=record.get("Pillar", ""),
                extraction_type=extraction_type or "Fact",
                text=text,
                visibility=record.get("Suggested Visibility", "") or "Unspecified",
                source_url=record.get("Source URL", ""),
                review_status=record.get("Review Status (resolution)", ""),
                notes=record.get("Sources / Notes", ""),
            )
        )
    if header is None:
        raise ValueError(f"No '{_HEADER_FIRST}' header row found in the {SHEET_TAB} tab")
    return rows


def _line(row: KBRow, with_status: bool) -> str:
    kind = "VERBATIM QUOTE (never paraphrase)" if "quote" in row.extraction_type.lower() else row.extraction_type
    parts = [f"- **{row.kb_id}** [{kind}] {row.text}"]
    meta = []
    if row.pillar:
        meta.append(f"pillar: {row.pillar}")
    if row.source_url:
        meta.append(f"source: {row.source_url}")
    if with_status:
        meta.append(f"visibility: {row.visibility}")
        status = row.review_status[:160] + ("..." if len(row.review_status) > 160 else "")
        meta.append(f"status: {status or 'none'}")
    if meta:
        parts.append(f"  ({'; '.join(meta)})")
    return "\n".join(parts)


def _grouped(rows: list[KBRow], with_status: bool) -> str:
    out: list[str] = []
    current = None
    for row in rows:
        group = row.source_tab or row.theme or "Other"
        if group != current:
            out.append(f"\n## {group}\n")
            current = group
        out.append(_line(row, with_status))
    return "\n".join(out)


def render_docs(rows: list[KBRow], source_note: str) -> dict[str, str]:
    publishable = [r for r in rows if r.publishable]
    held = [r for r in rows if not r.publishable]
    reasons: dict[str, int] = {}
    for r in held:
        if not r.visibility.lower().startswith("internal + dealer"):
            key = f"visibility '{r.visibility}'"
        else:
            key = f"review status '{r.status_class}'"
        reasons[key] = reasons.get(key, 0) + 1
    reason_lines = "\n".join(f"- {k}: {v} rows" for k, v in sorted(reasons.items()))

    publishable_doc = f"""# Doc 114-KB: MasterShield KB Master Library (Publishable Facts)

Source of truth for MasterShield facts, quotes and proof points. Generated from Karen
Sager's KB Master Library Google Sheet ({SHEET_TAB} tab). {source_note}
Do not edit by hand: refresh with `scripts/sync_kb_library.py`.

## Rules
- These {len(publishable)} rows are cleared for public MasterShield content: visibility
  "Internal + Dealer" and an approved review status.
- A MasterShield fact, stat, quote or proof point that is not in this list must not be
  published. Doc 114 still governs usage rules (trademark symbols, attribution, story
  and quote locks); where Doc 114's fact list disagrees with this library, this library wins.
- VERBATIM QUOTE rows must be reproduced word for word, never paraphrased.
- Every row is source material, not finished copy: rewrite Fact rows in the page's
  voice without changing their meaning or scope.
- Cite the row ID (e.g. KB-0012) in the draft's internal notes when you use a row.
{_grouped(publishable, with_status=False)}
"""
    hold_doc = f"""# Doc 114-KBH: MasterShield KB Master Library (Not Cleared for Publication)

Every KB Master Library row that is NOT cleared for public content. {source_note}
Do not edit by hand: refresh with `scripts/sync_kb_library.py`.

## Rules
- A draft that states any of these claims is a critical fail unless the same claim
  also appears in Doc 114-KB.
- Internal Only rows are internal reference only. Rows that need review, are
  retired/superseded, or have no clear approval may not be published until Karen
  approves them in the sheet.

Held rows by reason:
{reason_lines}
{_grouped(held, with_status=True)}
"""
    return {PUBLISHABLE_DOC: publishable_doc, HOLD_DOC: hold_doc}


def load_xlsx_values(path: str) -> list[tuple]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    if SHEET_TAB not in workbook.sheetnames:
        raise ValueError(f"Workbook has no '{SHEET_TAB}' tab")
    return list(workbook[SHEET_TAB].iter_rows(values_only=True))


def fetch_sheet_values(sheet_id: str, credentials_file: str) -> list[list]:
    """Read the live sheet through the Sheets API (read-only scope)."""
    from googleapiclient.discovery import build

    from app.services.google_credentials import load_google_credentials

    creds = load_google_credentials(
        credentials_file, ["https://www.googleapis.com/auth/spreadsheets.readonly"]
    )
    service = build("sheets", "v4", credentials=creds, cache_discovery=False)
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=sheet_id, range=f"'{SHEET_TAB}'", valueRenderOption="FORMATTED_VALUE")
        .execute()
    )
    return result.get("values", [])
