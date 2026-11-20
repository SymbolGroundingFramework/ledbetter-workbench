"""Vantora: six units, two departments each, disagreeing local ontologies."""
from __future__ import annotations

from pathlib import Path

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store
from ledbetter.systems import links, overview, propose_links

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "vantora"


def test_vantora_has_units_departments_and_cross_scope_links(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    scopes = overview(store)
    for unit in ("boreworks", "railworks", "highwayworks", "interchange",
                 "spanworks", "haulworks"):
        assert f"{unit}/it" in scopes
        assert any(k.startswith(f"{unit}/") and not k.endswith("/it")
                   for k in scopes)
    tables = store.conn.execute("SELECT COUNT(*) FROM source_table").fetchone()[0]
    assert tables == 24
    # Cross-unit differences are alignment findings, not same-scope
    # contradictions: contradictions require one scope.
    conflicts = store.conn.execute("SELECT COUNT(*) FROM disagreement").fetchone()[0]
    assert conflicts == 0
    assert propose_links(store) >= 1
    rows = links(store)
    assert all(r["system_a"] != r["system_b"] for r in rows)
    assert all((r["department_a"] or "").lower() == (r["department_b"] or "").lower()
               for r in rows)
    assert any(r["relation"] == "definitionConflict" for r in rows)
    store.close()
