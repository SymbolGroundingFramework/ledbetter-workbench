"""Filters on the match table keep the underlying counts intact."""
from __future__ import annotations

from ledbetter import triage

ITEMS = [
    {"a": "Customer", "b": "Client", "scope": "alpha / beta",
     "relation": "sameConcept", "reason": "same concept at 92%", "status": "proposed",
     "color": "green", "kind": "term", "confidence": 0.92},
    {"a": "Customer", "b": "Buyer", "scope": "alpha / beta",
     "relation": "conditional", "reason": "holds under a condition", "status": "proposed",
     "color": "yellow", "kind": "term", "confidence": 0.8},
    {"a": "employee", "b": "staff", "scope": "alpha / beta",
     "relation": "same_entity", "reason": "only 20% columns", "status": "rejected",
     "color": "red", "kind": "table", "confidence": 0.9},
]


def test_filter_by_colour_and_substring():
    assert [item["a"] for item in triage.filter_items(ITEMS, color="red")] == ["employee"]
    assert [item["a"] for item in triage.filter_items(ITEMS, query="cust")] == [
        "Customer", "Customer"]
    assert triage.filter_items(ITEMS, kind="table")[0]["b"] == "staff"
    assert triage.filter_items(ITEMS, status="rejected")[0]["color"] == "red"
    assert len(triage.filter_items(ITEMS)) == 3
