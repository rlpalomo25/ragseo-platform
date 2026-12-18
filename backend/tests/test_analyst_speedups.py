"""Analyst speed levers: parallel batches, evidence cache, triage, model.

Covers overseer Step 3: fingerprinting, cache round-trip, triage
selection, parallel batch execution, and analyst_model plumbing.
No LLM calls are made (all faked).
"""

import threading
from types import SimpleNamespace

from app.models.analysis import AnalystResultCache
from app.services.analysis import overseer


def _key(**overrides):
    base = {
        "domain": "mastershield.com",
        "brand": "mastershield",
        "keyword": "Gutter Guards",
        "evidence": {"gsc": {"impressions": 100, "clicks": 5}},
        "is_priority": False,
        "build_phase": 1,
        "domain_context": {},
        "model": "claude-sonnet-5-5",
    }
    base.update(overrides)
    return overseer._analyst_cache_key(**base)


def test_fingerprint_stable_and_sensitive():
    assert _key() == _key()
    assert _key() != _key(evidence={"gsc": {"impressions": 101, "clicks": 5}})
    assert _key() != _key(model="claude-haiku-5-5")
    assert _key() != _key(is_priority=True)
    assert _key(keyword="gutter guards") == _key(keyword="Gutter Guards")


def _ev(keyword, impressions=0, clicks=0):
    return (keyword, None, {"gsc": {"impressions": impressions, "clicks": clicks}})


def test_triage_selects_priority_then_opportunity():
    items = [
        _ev("low kw", impressions=10),
        _ev("hot kw", impressions=5000, clicks=100),
        _ev("priority kw", impressions=1),
        _ev("mid kw", impressions=500),
    ]
    selected = overseer._triage_select(items, {"priority kw"}, cap=2)
    assert selected == {"priority kw", "hot kw"}
    assert overseer._triage_select(items, set(), cap=0) == {k for k, _, _ in items}
    assert overseer._triage_select(items, set(), cap=99) == {k for k, _, _ in items}


def test_cache_lookup_and_store_roundtrip(db_session):
    key = _key()
    result = {"keyword": "gutter guards", "revenue_signal": "medium"}
    overseer._analyst_cache_store(
        db_session, domain="mastershield.com",
        items={"gutter guards": (key, result)}, model="claude-sonnet-5-5",
    )
    hits = overseer._analyst_cache_lookup(db_session, {"gutter guards": key})
    assert hits == {"gutter guards": result}
    assert overseer._analyst_cache_lookup(db_session, {"gutter guards": "deadbeef"}) == {}
    row = db_session.query(AnalystResultCache).filter_by(cache_key=key).one()
    assert row.domain == "mastershield.com"


class _FakeSession:
    def close(self):
        pass


def test_run_analyst_batches_parallel_and_merges(monkeypatch):
    threads = set()
    lock = threading.Lock()
    barrier = threading.Barrier(3)

    def fake_try(db, batch, domain, brand, priority, build_phase, domain_context=None, model=None):
        barrier.wait(timeout=2)
        with lock:
            threads.add(threading.current_thread().name)
        return [
            {"keyword": kw["keyword"], "model_used": model}
            for kw in batch
        ]

    monkeypatch.setattr(overseer, "_try_analyst_batch", fake_try)
    batches = [[{"keyword": f"kw-{i}"}] for i in range(6)]
    results, any_failed = overseer._run_analyst_batches(
        batches,
        domain="mastershield.com", brand="mastershield", priority=set(),
        build_phase=1, domain_context=None, model="claude-haiku-5-5",
        concurrency=3, session_factory=lambda: _FakeSession(),
    )
    assert not any_failed
    assert set(results) == {f"kw-{i}" for i in range(6)}
    assert all(r["model_used"] == "claude-haiku-5-5" for r in results.values())
    assert len(threads) > 1  # actually ran on multiple worker threads


def test_run_analyst_batches_flags_failed_batch(monkeypatch):
    def fake_try(db, batch, domain, brand, priority, build_phase, domain_context=None, model=None):
        if batch[0]["keyword"] == "bad":
            return None
        return [{"keyword": batch[0]["keyword"]}]

    monkeypatch.setattr(overseer, "_try_analyst_batch", fake_try)
    results, any_failed = overseer._run_analyst_batches(
        [[{"keyword": "good"}], [{"keyword": "bad"}]],
        domain="mastershield.com", brand="mastershield", priority=set(),
        build_phase=1, domain_context=None, model=None,
        concurrency=2, session_factory=lambda: _FakeSession(),
    )
    assert results == {"good": {"keyword": "good"}}
    assert any_failed is True


def test_try_analyst_batch_passes_configured_model(monkeypatch):
    captured = {}

    def fake_analyze(db=None, keywords=None, domain=None, brand=None,
                     priority_keywords=None, build_phase=None, domain_context=None, model=None):
        captured["model"] = model
        return [SimpleNamespace(model_dump=lambda: {"keyword": keywords[0]["keyword"]})]

    import app.services.agents.analyst as analyst_module

    monkeypatch.setattr(analyst_module, "analyze_keyword_batch", fake_analyze)
    monkeypatch.setattr(
        overseer, "get_settings",
        lambda: SimpleNamespace(anthropic_api_key="test-key"),
    )
    out = overseer._try_analyst_batch(
        None, [{"keyword": "gutter guards"}], "mastershield.com",
        "mastershield", set(), 1, model="claude-haiku-5-5",
    )
    assert captured["model"] == "claude-haiku-5-5"
    assert out == [{"keyword": "gutter guards"}]
