"""Deterministic Doc 114 / Doc 328 checks that run on every draft."""

from app.services.agents.fact_checks import run_fact_checks


def _checks(content, meta=None, brand="mastershield"):
    return [(f["check"], f["severity"], f["status"]) for f in run_fact_checks(content, meta, brand)]


def _critical(content, **kw):
    return [c for c, sev, status in _checks(content, **kw) if sev == "critical" and status == "fail"]


def test_clean_draft_has_no_findings():
    text = (
        "MasterShield® uses the AEGIS 5X™ standard with PitchPerfect™.\n"
        "Trust: 0.009% warranty claim rate, 17+ patents insured by IPISC.\n"
        "Karen Sager holds nine utility patents.\n"
        "Most homeowners pay $1,200-$2,400; your dealer gives a free estimate."
    )
    assert run_fact_checks(text, {"meta_title": "Gutter guards that last"}, "mastershield") == []


def test_guardian_marked_registered_is_critical():
    assert _critical("Our ShingleSafe® design and AEGIS 5X ® standard.")


def test_stale_warranty_rate_is_critical():
    assert _critical("A 0.00001% warranty claim rate.")
    assert _critical("A 0.0008% warranty claim rate.")


def test_never_paid_a_claim_is_critical():
    assert _critical("We have never paid a warranty claim.")


def test_nine_patents_outside_karen_bio_is_critical():
    assert _critical("Backed by 9 patents. [Get my estimate]")
    assert not _critical("Karen Sager holds 9 utility patents.")


def test_mastershield_stats_on_other_brands_are_critical():
    assert _critical("ASTM B117 tested, 0.009% claims.", brand="kleangutter")
    assert not _critical("ASTM B117 tested, 0.009% claims.", brand="mastershield")


def test_fixed_price_is_flagged_but_range_is_not():
    flagged = [c for c, *_ in _checks("Installed for $1,850 today.")]
    assert any("Fixed price" in c for c in flagged)
    assert _checks("Expect $1,200 to $2,400 depending on the home.") == []


def test_trademark_symbols_in_meta_fail():
    checks = _checks("Body.", meta={"meta_title": "MasterShield® Review"})
    assert any("meta" in c and status == "fail" for c, _sev, status in checks)


def test_draft_counts_and_gates():
    from app.services.agents.fact_checks import draft_counts

    content = "---\ntitle: x\n# yaml comment\n---\n# Title\n\nText — here.\n\n📷 Gutter edge photo\n\nCTA: Get my estimate"
    counts, findings = draft_counts(
        content,
        {"meta_title": "x" * 61},
        {"media_plan": {"image_budget": {"value": 3}}},
    )
    assert counts["h1_count"] == 1
    assert counts["em_dashes"] == 1
    assert counts["image_markers"] == 1
    assert counts["cta_markers"] == 1
    checks = {f["check"]: (f["severity"], f["status"]) for f in findings}
    assert checks["[auto] Title length (Doc 328 Title/H1)"] == ("critical", "fail")
    assert checks["[auto] Media budget (Doc 328 §4B)"] == ("minor", "warn")
