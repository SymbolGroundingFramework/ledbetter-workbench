"""Scope-aware search across the register."""
from __future__ import annotations

from pathlib import Path

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.search import search
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    root = tmp_path / "corpus"
    for unit, dept, table in (("alpha", "sales", "customer"),
                              ("beta", "hr", "employee")):
        folder = root / "systems" / unit / "departments" / dept
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            f"-- A {table} record.\nCREATE TABLE {table} (id INTEGER);\n",
            encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_search_finds_candidates_and_definitions(tmp_path):
    store = _store(tmp_path)
    result = search(store, "customer")
    names = {group["name"] for group in result["groups"]}
    assert "Candidates" in names
    labels = {item["label"].lower() for group in result["groups"]
              for item in group["results"]}
    assert "customer" in labels
    store.close()


def test_scope_filter_excludes_other_units(tmp_path):
    store = _store(tmp_path)
    result = search(store, "customer", unit="beta")
    labels = {item["label"].lower() for group in result["groups"]
              for item in group["results"]}
    assert "customer" not in labels
    store.close()


def test_empty_query_returns_nothing(tmp_path):
    store = _store(tmp_path)
    result = search(store, "")
    assert result["groups"] == []
    store.close()
