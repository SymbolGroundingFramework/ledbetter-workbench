"""Synonym-aware matching: Ingredient <-> Part across units."""
from __future__ import annotations

from ledbetter import synonyms
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def test_ingredient_part_is_found(tmp_path):
    corpus = tmp_path / "corpus"
    for unit, term in (("alpha", "ingredient"), ("beta", "part")):
        folder = corpus / "systems" / unit / "departments" / "inventory"
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            f"CREATE TABLE {term} ({term}_id INTEGER PRIMARY KEY, "
            f"{term}_name TEXT, unit_cost REAL);\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    found = synonyms.find_synonyms(store)
    pairs = {(c["a"].lower(), c["b"].lower()) for c in found}
    assert ("ingredient", "part") in pairs or ("part", "ingredient") in pairs
    top = found[0]
    assert top["structure"] >= 0.6
    assert top["shared_columns"]
    store.close()


def test_same_name_is_not_a_synonym(tmp_path):
    corpus = tmp_path / "corpus"
    for unit in ("alpha", "beta"):
        folder = corpus / "systems" / unit / "departments" / "inventory"
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            "CREATE TABLE part (part_id INTEGER PRIMARY KEY, part_name TEXT);\n",
            encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    found = synonyms.find_synonyms(store)
    assert not any(c["a"].lower() == c["b"].lower() for c in found)
    store.close()
