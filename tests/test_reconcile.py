"""Reconciliation without a whole-corpus prompt: pairs in, verdicts out."""
from __future__ import annotations

import json
import re

from ledbetter import reconcile
from ledbetter.llm_extract import LLMOptions
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

CRM = """-- A party that buys goods from us.
CREATE TABLE crm.customer (
    cust_id INTEGER PRIMARY KEY,
    cust_nm  TEXT
);
"""

ERP = """-- The buyer of record for billing.
CREATE TABLE erp.client (
    client_id INTEGER PRIMARY KEY,
    client_name TEXT
);
"""

SWEEP = """<answer>{"clusters": [
  {"canonical": "customer", "members": ["client"], "relation": "sameConcept",
   "why": "Both name the party that buys; only the label differs."}
], "notes": "One cross-system synonym."}</answer>"""


def _corpus(tmp_path):
    root = tmp_path / "corpus"
    (root / "dept_a").mkdir(parents=True)
    (root / "dept_b").mkdir(parents=True)
    (root / "dept_a" / "crm.sql").write_text(CRM, encoding="utf-8")
    (root / "dept_b" / "erp.sql").write_text(ERP, encoding="utf-8")
    return root


def _store(tmp_path) -> Store:
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    return store


def _stub(verdicts_for: dict[str, dict] | None = None):
    """Answer sweeps with SWEEP and adjudication with one verdict per pair."""
    def wrapper(prompt, options, out_dir):
        if "concept clusters" in prompt:
            return SWEEP, None
        pairs = []
        for block in re.findall(r'<pair id="(p\d+)">(.*?)</pair>', prompt, re.S):
            pair_id, body = block
            a = re.search(r"^  A: (.*?)  \[file:", body, re.M)
            b = re.search(r"^  B: (.*?)  \[file:", body, re.M)
            pairs.append((pair_id, a.group(1).strip() if a else "",
                          b.group(1).strip() if b else ""))
        verdicts = []
        for pair_id, a_name, b_name in pairs:
            verdict = (verdicts_for or {}).get(pair_id) \
                or (verdicts_for or {}).get("*") \
                or {"relation": "sameConcept", "confidence": 0.8,
                    "why": "same party under two labels"}
            verdicts.append({"id": pair_id, "a": a_name, "b": b_name, **verdict})
        return "<answer>" + json.dumps({"verdicts": verdicts}) + "</answer>", None
    return wrapper


def test_plan_is_computed_before_any_call(tmp_path):
    store = _store(tmp_path)
    info = reconcile.plan(store)
    assert info["terms"] >= 4            # two tables, two name columns
    assert info["calls"] == info["sweeps"] + info["batches"]
    assert info["batches"] == 0 or info["pairs"] > 0
    store.close()


def test_sweep_then_adjudicate_grounds_every_proposal(tmp_path, monkeypatch):
    store = _store(tmp_path)
    monkeypatch.setattr(reconcile, "run_wrapper", _stub())

    stats = reconcile.propose(store, LLMOptions(enabled=True, model="stub"),
                              tmp_path / "out")

    assert stats["calls"] >= 2           # a sweep call and an adjudication call
    assert stats["sweep_calls"] >= 1
    assert stats["accepted"] >= 1
    rows = reconcile.proposals(store)
    assert rows, "expected at least one proposal"
    for row in rows:
        assert row["status"] == "proposed"
        assert (row["quote_a"] or "").strip()      # evidence travels with the pair
        assert (row["quote_b"] or "").strip()
        assert row["method"].startswith("sweep+judge@")
    assert (tmp_path / "out" / "reconciliation.md").is_file()
    assert (tmp_path / "out" / "reconciliation.json").is_file()
    store.close()


def test_unrelated_verdicts_are_dropped(tmp_path, monkeypatch):
    store = _store(tmp_path)
    monkeypatch.setattr(reconcile, "run_wrapper",
                        _stub({"*": {"relation": "unrelated", "confidence": 0.9,
                                     "why": "coincidence"}}))
    stats = reconcile.propose(store, LLMOptions(enabled=True, model="stub"),
                              tmp_path / "out")
    assert stats["unrelated"] >= 1
    assert stats["accepted"] == 0
    store.close()


def test_a_wrapper_error_is_a_gap_not_a_crash(tmp_path, monkeypatch):
    store = _store(tmp_path)
    monkeypatch.setattr(reconcile, "run_wrapper",
                        lambda prompt, options, out: (None, "no credential"))
    stats = reconcile.propose(store, LLMOptions(enabled=True, model="stub"),
                              tmp_path / "out")
    assert stats["accepted"] == 0
    assert stats["errors"]
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE reason LIKE '%unavailable%'").fetchone()
    assert gap is not None
    store.close()


def test_call_budget_is_a_ceiling_with_a_stated_gap(tmp_path, monkeypatch):
    store = _store(tmp_path)
    monkeypatch.setattr(reconcile, "run_wrapper", _stub())
    options = LLMOptions(enabled=True, model="stub", sweep_calls=1, judge_calls=0)
    stats = reconcile.propose(store, options, tmp_path / "out")
    assert stats["calls"] == 1
    assert stats["accepted"] == 0
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE reason LIKE '%call budget%'").fetchone()
    assert gap is not None
    store.close()


def test_proposals_can_be_decided_without_merging(tmp_path, monkeypatch):
    store = _store(tmp_path)
    monkeypatch.setattr(reconcile, "run_wrapper", _stub())
    reconcile.propose(store, LLMOptions(enabled=True, model="stub"), tmp_path / "out")
    row = reconcile.proposals(store)[0]

    reconcile.decide(store, row["proposal_id"], "accepted")
    assert reconcile.proposals(store)[0]["status"] == "accepted"
    labels = {r[0] for r in store.conn.execute(
        "SELECT label FROM type_candidate WHERE kind='class'")}
    assert "Customer" in labels and "Client" in labels
    store.close()


def test_reviewer_can_record_distinct_and_unresolved(tmp_path, monkeypatch):
    import pytest

    store = _store(tmp_path)
    monkeypatch.setattr(reconcile, "run_wrapper", _stub())
    reconcile.propose(store, LLMOptions(enabled=True, model="stub"), tmp_path / "out")
    row = reconcile.proposals(store)[0]

    reconcile.decide(store, row["proposal_id"], "distinct")
    assert reconcile.proposals(store)[0]["status"] == "distinct"
    events = list(store.conn.execute(
        "SELECT action, actor FROM review_event WHERE subject_id=?",
        (row["proposal_id"],)))
    assert events and events[0]["action"] == "adjudicate"
    assert events[0]["actor"] == "local"
    reconcile.decide(store, row["proposal_id"], "unresolved")
    assert reconcile.proposals(store)[0]["status"] == "unresolved"

    with pytest.raises(ValueError):
        reconcile.decide(store, row["proposal_id"], "probably")
    store.close()


def test_unresolved_decision_becomes_a_visible_question(tmp_path, monkeypatch):
    store = _store(tmp_path)
    monkeypatch.setattr(reconcile, "run_wrapper", _stub())
    reconcile.propose(store, LLMOptions(enabled=True, model="stub"), tmp_path / "out")
    row = reconcile.proposals(store)[0]

    assert reconcile.questions(store) == []
    reconcile.decide(store, row["proposal_id"], "unresolved")
    open_questions = reconcile.questions(store)
    assert len(open_questions) == 1
    assert "one concept" in open_questions[0]["question"]
    assert open_questions[0]["suggested_action"] in ("inspect_implementation",
                                                     "retrieve_definition")

    reconcile.decide(store, row["proposal_id"], "accepted")
    assert reconcile.questions(store) == []
    store.close()


def test_spelling_twin_is_not_a_finding_but_a_conflict_is():
    from ledbetter import scale
    from ledbetter.reconcile import _spelling_twin

    same = scale.Term(name="Customer", kind="table", file="a.sql",
                      quote="q", definition="A buyer.")
    twin = scale.Term(name="customer", kind="table", file="b.sql",
                      quote="q", definition="A buyer.")
    other = scale.Term(name="customer", kind="table", file="c.sql",
                       quote="q", definition="The party paying invoices.")
    assert _spelling_twin(same, twin) is True
    assert _spelling_twin(same, other) is False


def test_conditional_verdict_is_stored_and_never_merges(tmp_path, monkeypatch):
    from ledbetter.concepts import build_concepts

    store = _store(tmp_path)
    monkeypatch.setattr(reconcile, "run_wrapper", _stub({
        "*": {"relation": "conditional", "confidence": 0.7,
              "why": "same role only after filtering",
              "conditions": ["exclude contractors"]}}))
    reconcile.propose(store, LLMOptions(enabled=True, model="stub"), tmp_path / "out")
    rows = [r for r in reconcile.proposals(store) if r["relation"] == "conditional"]
    assert rows
    assert "exclude contractors" in rows[0]["conditions"]

    view = build_concepts(store)
    assert not [c for c in view["concepts"] if len(c["aliases"]) > 1]
    assert any(link["relation"] == "conditional" for link in view["links"])
    store.close()
