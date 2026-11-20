"""A rollup proposes a parent concept; it never merges the children."""
from __future__ import annotations

from ledbetter import org, rollups
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    root = tmp_path / "corpus"
    tables = {"group": "office", "north": "employee", "south": "employee"}
    for unit, table in tables.items():
        folder = root / "systems" / unit / "departments" / "hr"
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            f"CREATE TABLE {table} (id INTEGER);\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    org.ensure_units(store)
    org.set_parent(store, "north", "group")
    org.set_parent(store, "south", "group")
    return store


def test_rollup_is_proposed_at_the_common_parent(tmp_path):
    store = _store(tmp_path)
    assert rollups.propose(store) == 1
    item = rollups.proposals(store)[0]
    assert item["label"] == "Employee"
    assert item["parent_unit"] == "group"
    assert {member["unit"] for member in item["members"]} == {"north", "south"}
    # Re-running must not duplicate the proposal.
    assert rollups.propose(store) == 0
    store.close()


def test_accepting_creates_a_parent_concept_without_merging(tmp_path):
    store = _store(tmp_path)
    rollups.propose(store)
    item = rollups.proposals(store)[0]
    result = rollups.decide(store, item["rollup_id"], "accepted", actor="Dana")
    assert result["candidate_id"]
    group_employee = store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE system='group' "
        "AND department='hr' AND label='Employee' AND extractor='rollup:accepted'"
    ).fetchone()[0]
    assert group_employee == 1
    children = store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE system IN ('north','south') "
        "AND label='Employee'").fetchone()[0]
    assert children == 2
    store.close()


def test_rejecting_creates_nothing(tmp_path):
    store = _store(tmp_path)
    rollups.propose(store)
    item = rollups.proposals(store)[0]
    rollups.decide(store, item["rollup_id"], "rejected")
    assert store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE extractor='rollup:accepted'"
    ).fetchone()[0] == 0
    store.close()
