"""LLM mining of predicates and rules from prose, quote-verified."""
from __future__ import annotations

from ledbetter import mine, ontology as onto
from ledbetter.llm_extract import LLMOptions
from ledbetter.store import Store

DOC = """Customer rules

A customer may place many orders, but every order is placed by exactly one
customer. Customer places Order. An order must contain at least one order line
before it can be confirmed.
"""

CANNED = ('<answer>{"predicates":['
          '{"subject":"Customer","predicate":"places","object":"Order",'
          '"quote":"Customer places Order."}],'
          '"rules":['
          '{"statement":"Every order is placed by exactly one customer.",'
          '"kind":"cardinality","subject":"Order",'
          '"quote":"every order is placed by exactly one customer"},'
          '{"statement":"An order must contain at least one order line.",'
          '"kind":"cardinality","subject":"Order",'
          '"quote":"must contain at least one order line"},'
          '{"statement":"Unverifiable rule with no matching quote.",'
          '"kind":"invariant","quote":"this text is not in the document"}]}'
          "</answer>")


def _stub(text, options, out_dir, namespace=None, runner=None):
    return CANNED, None, False


def test_mine_stores_quote_verified_proposals(tmp_path, monkeypatch):
    monkeypatch.setattr(mine, "run_resilient", _stub)
    store = Store(tmp_path / "studio.db")
    stats = mine.mine_text(store, "rules.md", DOC,
                           LLMOptions(enabled=True, model="stub"), tmp_path)
    assert stats["predicates"] == 1
    assert stats["rules"] == 2
    assert stats["dropped"] == 1  # the unverifiable quote is discarded

    preds = onto.predicates(store, "proposed")
    assert any(p["label"] == "places" and p["subject"] == "Customer"
               and p["object"] == "Order" for p in preds)
    rules = onto.rules(store, "proposed")
    statements = " ".join(r["statement"] for r in rules)
    assert "exactly one customer" in statements
    assert "at least one order line" in statements
    assert all(r["kind"] == "cardinality" for r in rules)
    # evidence cites the file and quote
    assert any("rules.md" in (r["evidence"] or "") for r in rules)
    store.close()


def test_mine_handles_llm_error_as_gap(tmp_path, monkeypatch):
    monkeypatch.setattr(mine, "run_resilient",
                        lambda *a, **k: (None, "timeout", False))
    store = Store(tmp_path / "studio.db")
    stats = mine.mine_text(store, "rules.md", DOC,
                           LLMOptions(enabled=True, model="stub"), tmp_path)
    assert stats["error"] == "timeout"
    assert stats["predicates"] == 0 and stats["rules"] == 0
    store.close()


RICH_DOC = """A member is the person entitled to covered services. A manager is a
kind of employee. A claim contains claim lines. A contractor is not an employee.
"""

RICH_CANNED = ('<answer>{"predicates":[],'
               '"rules":[],'
               '"definitions":[{"term":"Member",'
               '"definition":"the person entitled to covered services",'
               '"quote":"A member is the person entitled to covered services"}],'
               '"taxonomy":[{"child":"manager","parent":"employee",'
               '"quote":"A manager is a kind of employee"}],'
               '"mereology":[{"part":"claim lines","whole":"claim",'
               '"quote":"A claim contains claim lines"}]}'
               "</answer>")


def test_mine_extracts_definitions_taxonomy_mereology(tmp_path, monkeypatch):
    monkeypatch.setattr(mine, "run_resilient",
                        lambda *a, **k: (RICH_CANNED, None, False))
    store = Store(tmp_path / "studio.db")
    stats = mine.mine_text(store, "glossary.md", RICH_DOC,
                           LLMOptions(enabled=True, model="stub"), tmp_path)
    assert stats["definitions"] == 1
    assert stats["taxonomy"] == 1
    assert stats["mereology"] == 1
    from ledbetter import ontology as onto
    concepts = [c["label"] for c in onto.concepts(store)]
    assert "Member" in concepts
    preds = {(p["subject"], p["label"], p["object"]) for p in onto.predicates(store)}
    assert ("manager", "isA", "employee") in preds
    assert ("claim lines", "partOf", "claim") in preds
    store.close()
