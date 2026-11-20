"""The group chart: parents, siblings, cousins, cycles."""
from __future__ import annotations

from pathlib import Path

import pytest

from ledbetter import org
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    root = tmp_path / "corpus"
    for unit in ("group", "north", "south", "east"):
        folder = root / "systems" / unit / "departments" / "hr"
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            "CREATE TABLE employee (id INTEGER);\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    org.ensure_units(store)
    return store


def test_relationships_are_hierarchical(tmp_path):
    store = _store(tmp_path)
    org.set_parent(store, "north", "group")
    org.set_parent(store, "south", "group")
    org.set_parent(store, "east", "north")
    assert org.relationship(store, "group", "north") == "parent"
    assert org.relationship(store, "north", "group") == "child"
    assert org.relationship(store, "north", "south") == "sibling"
    assert org.relationship(store, "east", "south") == "cousin"
    store.close()


def test_cycle_is_rejected(tmp_path):
    store = _store(tmp_path)
    org.set_parent(store, "north", "group")
    with pytest.raises(ValueError):
        org.set_parent(store, "group", "north")
    store.close()


def test_subtree_includes_descendants(tmp_path):
    store = _store(tmp_path)
    org.set_parent(store, "north", "group")
    org.set_parent(store, "east", "north")
    assert set(org.subtree(store, "group")) == {"group", "north", "east"}
    store.close()


def test_org_page_renders(tmp_path):
    from fastapi.testclient import TestClient
    from ledbetter.web import create_app

    store = _store(tmp_path)
    db = store.conn.execute("PRAGMA database_list").fetchone()[2]
    store.close()
    app = create_app(str(db), str(tmp_path / "dist"), demo=True)
    with TestClient(app) as client:
        page = client.get("/org")
        assert page.status_code == 200
        assert "Org chart" in page.text
        assert "north" in page.text
