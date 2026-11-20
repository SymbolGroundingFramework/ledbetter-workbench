"""Taxonomy: the is-a hierarchy from prose and code."""
from __future__ import annotations

from ledbetter import taxonomy


def test_prose_is_a_and_negated():
    text = "A contractor is not an employee. A manager is a kind of employee."
    links, negated = taxonomy.from_prose(text)
    assert any(l["child"] == "manager" and l["parent"] == "employee" for l in links)
    assert any(n["child"] == "contractor" and n["parent"] == "employee"
               for n in negated)


def test_code_inheritance():
    text = "class SalesOrder(Order):\n    pass\n"
    links = taxonomy.from_code(text)
    assert any(l["child"] == "SalesOrder" and l["parent"] == "Order" for l in links)


def test_transitive_closure():
    links = [{"child": "manager", "parent": "employee"},
             {"child": "employee", "parent": "person"},
             {"child": "director", "parent": "manager"}]
    assert set(taxonomy.descendants(links, "person")) == {"manager", "employee", "director"}
    assert taxonomy.ancestors(links, "director") == ["manager", "employee", "person"]


def test_cycle_detected():
    links = [{"child": "a", "parent": "b"}, {"child": "b", "parent": "a"}]
    assert taxonomy.cycles(links)
