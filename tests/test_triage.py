"""Traffic-light triage: colour, reason, and automatic acceptance of green."""
from __future__ import annotations

from ledbetter import triage
from ledbetter.store import Store


def _table(store, mid, relation, confidence, coverage, status="proposed"):
    store.conn.execute(
        """INSERT INTO table_match
           (match_id, a_key, b_key, a_table, b_table, a_unit, b_unit, department,
            score, coverage, relationship, confidence, rationale, conditions,
            differences, purpose, status, method, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (mid, "a", "b", "employee", "staff", "alpha", "beta", "hr",
         0.9, coverage, relation, confidence, "", "[]", "[]", "",
         status, "test", "2026-11-16"))


def _link(store, lid, relation, confidence, status="proposed"):
    store.conn.execute(
        """INSERT INTO system_link
           (link_id, system_a, system_b, department_a, department_b, label_a,
            label_b, relation, confidence, status, method, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (lid, "alpha", "beta", "hr", "hr", "Employee", "Staff", relation,
         confidence, status, "test", "2026-11-16"))


def _term(store, pid, relation, confidence):
    store.conn.execute(
        """INSERT INTO reconcile_proposal
           (proposal_id, term_a, term_b, file_a, file_b, relation, confidence,
            method, status, why, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (pid, "customer", "client", "a.sql", "b.sql", relation, confidence,
         "test", "proposed", "", "2026-11-16"))


def _store() -> Store:
    store = Store(":memory:")
    _table(store, "t-green", "same_entity", 0.95, 0.9)
    _table(store, "t-yellow", "conditional", 0.9, 0.7)
    _table(store, "t-red", "same_entity", 0.9, 0.2)
    _link(store, "l-green", "closeMatch", 0.9)
    _link(store, "l-yellow", "definitionConflict", 0.9)
    _term(store, "p-green", "sameConcept", 0.9)
    _term(store, "p-red", "conflict", 0.9)
    store.conn.commit()
    return store


def test_colours_and_reasons_are_explicit():
    store = _store()
    items = {(item["kind"], item["id"]): item for item in triage.classify(store)}
    assert items[("table", "t-green")]["color"] == "green"
    assert "column coverage" in items[("table", "t-green")]["reason"]
    assert items[("table", "t-red")]["color"] == "red"
    assert "columns correspond" in items[("table", "t-red")]["reason"]
    assert items[("link", "l-yellow")]["color"] == "yellow"
    assert "definitions differ" in items[("link", "l-yellow")]["reason"]
    assert items[("term", "p-red")]["color"] == "red"
    store.close()


def test_auto_apply_accepts_only_green_pending():
    store = _store()
    result = triage.auto_apply(store)
    assert result["total"] == 3
    statuses = {row["match_id"]: row["status"] for row in store.conn.execute(
        "SELECT match_id, status FROM table_match")}
    assert statuses["t-green"] == "accepted"
    assert statuses["t-yellow"] == "proposed"
    assert statuses["t-red"] == "proposed"
    store.close()
