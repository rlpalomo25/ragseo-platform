"""KB Master Library sheet -> Docs 114-KB / 114-KBH."""

from datetime import datetime

from app.services.kb_library import HOLD_DOC, PUBLISHABLE_DOC, classify_status, parse_rows, render_docs

HEADER = (
    "Theme Cluster", "Source Tab", "Source Row Link", "Main Keyword", "Duplicate Note", "Pillar",
    "Fact / Quote / Proof Point / FAQ Answer", "Suggested Visibility", "Source URL",
    "Review Status (resolution)", "Sources / Notes",
)


def _values():
    return [
        ("MasterShield Knowledge Base — Master Consolidated Library",),
        ("Theme Cluster", "Row Count"),  # summary table header, not the data header
        HEADER,
        ("THEME CLUSTER 1: CORE", "6 Tabs"),
        ("Type: Fact", "Fact (3 rows)"),
        ("Core", "AEGIS 5X", "Row 2", "kw", None, "Pillar A", "Approved fact.", "Internal + Dealer",
         "https://x", "Approved - 2026 - 11 -10", None),
        ("Core", "AEGIS 5X", "Row 3", "kw", None, "Pillar A", "Internal fact.", "Internal Only",
         "https://x", "APPROVED - 2026- 11 -3", None),
        ("Core", "AEGIS 5X", "Row 4", "kw", None, "Pillar A", "Unreviewed fact.", "Internal + Dealer",
         "https://x", "Needs review", None),
        ("Type: Verbatim Quote", "Verbatim Quote (1 rows)"),
        ("Core", "Testimonials", "Row 5", "kw", None, "Pillar B", "\"Great product.\"", "Internal + Dealer",
         "https://y", datetime(2026, 11, 23), None),
    ]


def test_parse_and_split():
    rows = parse_rows(_values())
    assert [r.text for r in rows] == ["Approved fact.", "Internal fact.", "Unreviewed fact.", '"Great product."']
    assert [r.publishable for r in rows] == [True, False, False, True]
    assert rows[3].extraction_type == "Verbatim Quote"

    docs = render_docs(rows, "test")
    assert "Approved fact." in docs[PUBLISHABLE_DOC]
    assert "VERBATIM QUOTE" in docs[PUBLISHABLE_DOC]
    assert "Internal fact." not in docs[PUBLISHABLE_DOC]
    assert "Internal fact." in docs[HOLD_DOC]
    assert "Unreviewed fact." in docs[HOLD_DOC]


def test_status_classes():
    assert classify_status("Approved — Karen confirmed, 2026-07-16.") == "approved"
    assert classify_status("Karen Approved - 11/3/2026") == "approved"
    assert classify_status("2026-11-23") == "approved"
    assert classify_status("Needs SOT review") == "needs_review"
    assert classify_status("Resolved by current page 2026-07-15 — retired and superseded.") == "retired"
    assert classify_status("Not approved yet") != "approved"
    assert classify_status("") == "unclear"


def test_committed_docs_exist_and_fit_the_agent_budget():
    import pathlib

    from app.config import get_settings

    folder = pathlib.Path(__file__).resolve().parents[1] / "doctrine"
    limit = get_settings().agent_doc_max_chars
    for name in (PUBLISHABLE_DOC, HOLD_DOC, "Doc 210_ Revenue Intelligence & Prioritization Engine.md"):
        text = (folder / name).read_text(encoding="utf-8")
        assert len(text) < limit, name
