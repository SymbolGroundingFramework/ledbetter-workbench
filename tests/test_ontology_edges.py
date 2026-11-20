"""Ontology-specific edge cases: normalization, placeholders, cycles, revisions."""
from __future__ import annotations

from pathlib import Path

import pytest

from ledbetter.conflicts import normalize, term_key
from ledbetter.glossary import import_rows, read_glossary, reconcile
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.review import resolve
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"


def _corpus(tmp_path, files: dict[str, str]) -> Path:
    root = tmp_path / "corpus"
    root.mkdir()
    for name, text in files.items():
        (root / name).write_text(text, encoding="utf-8")
    return root


def _doc(term: str, definition: str, holder: str, date: str) -> str:
    return (f"# Notes\n\n## {term}\n\n"
            f"- **Definition:** {definition}  \n  Holder: {holder} · {date}\n")


def test_unicode_and_invisible_characters_normalize(tmp_path):
    assert normalize("Custo\u200bmer") == normalize("Customer")
    assert normalize("Ｃｕｓｔｏｍｅｒ") == normalize("Customer")
    corpus = _corpus(tmp_path, {
        "a.md": _doc("Customer", "A party with a signed contract.", "A", "2025-01-01"),
        "b.md": _doc("Custo\u200bmer", "A party with a signed contract.", "B", "2025-01-02"),
        "c.md": _doc("Ｃｕｓｔｏｍｅｒ", "A party with a signed contract.", "C", "2025-01-03"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    # Same sense, same wording: no conflict, even across invisible/full-width text.
    assert store.conn.execute("SELECT COUNT(*) FROM disagreement").fetchone()[0] == 0
    store.close()


def test_placeholder_is_not_a_definition(tmp_path):
    corpus = _corpus(tmp_path, {
        "a.md": _doc("Widget", "TBD TBD TBD TBD TBD", "A", "2025-01-01"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    assert store.conn.execute("SELECT COUNT(*) FROM definition_claim").fetchone()[0] == 0
    store.close()


def test_duplicate_glossary_term_is_a_conflict(tmp_path):
    path = tmp_path / "glossary.csv"
    path.write_text(
        "term,definition,owner\n"
        "Customer,A party that buys.,Sales\n"
        "Customer,A party with a signed contract.,Finance\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    result = reconcile(store, read_glossary(path))
    assert len(result["conflicting"]) == 1
    assert len(result["conflicting"][0]["variants"]) == 2
    store.close()


def test_same_holder_revision_is_informational(tmp_path):
    corpus = _corpus(tmp_path, {
        "old.md": _doc("Active customer", "An account with an invoice in 12 months.",
                       "D. Okafor", "2023-01-01"),
        "new.md": _doc("Active customer", "An account with an invoice in 6 months.",
                       "D. Okafor", "2025-01-01"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    rows = store.disagreements()
    assert len(rows) == 1
    assert rows[0]["severity"] == "informational"   # same holder, later date
    store.close()


def test_foreign_key_cycle_is_flagged(tmp_path):
    corpus = _corpus(tmp_path, {
        "cyc.sql": (
            "CREATE TABLE a (id INTEGER PRIMARY KEY, b_id INTEGER REFERENCES b(id));\n"
            "CREATE TABLE b (id INTEGER PRIMARY KEY, a_id INTEGER REFERENCES a(id));\n"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE reason LIKE '%cycle%'").fetchone()
    assert gap is not None
    store.close()


def test_scope_partition_requires_distinct_scopes(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    did = store.disagreements()[0]["disagreement_id"]
    with pytest.raises(ValueError):
        resolve(store, did, "scope_partition", "A",
                scope_a="Finance", scope_b="finance")
    store.close()


def test_leading_article_does_not_split_term_identity():
    assert term_key("an active project") == term_key("Active project")
    assert term_key("The customer") == term_key("customer")


def test_plural_terms_share_a_sense(tmp_path):
    corpus = _corpus(tmp_path, {
        "a.md": _doc("Customer", "A party with a signed contract.", "A", "2025-01-01"),
        "b.md": _doc("Customers", "A party with a signed contract.", "B", "2025-01-02"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    assert store.conn.execute("SELECT COUNT(*) FROM disagreement").fetchone()[0] == 0

    path = tmp_path / "g.csv"
    path.write_text("term,definition,owner\n"
                    "Customers,A party with a signed contract.,Sales\n",
                    encoding="utf-8")
    result = reconcile(store, read_glossary(path))
    assert len(result["matched"]) == 1
    store.close()


def test_three_way_junction_is_not_a_class(tmp_path):
    corpus = _corpus(tmp_path, {
        "j.sql": (
            "CREATE TABLE a (id INTEGER PRIMARY KEY);\n"
            "CREATE TABLE b (id INTEGER PRIMARY KEY);\n"
            "CREATE TABLE c (id INTEGER PRIMARY KEY);\n"
            "CREATE TABLE link (a_id INTEGER REFERENCES a(id),\n"
            "                   b_id INTEGER REFERENCES b(id),\n"
            "                   c_id INTEGER REFERENCES c(id),\n"
            "                   PRIMARY KEY (a_id, b_id, c_id));\n"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    role = store.conn.execute(
        "SELECT role FROM source_table WHERE table_name='link'").fetchone()[0]
    assert role == "junction"
    assert store.conn.execute(
        "SELECT 1 FROM type_candidate WHERE kind='class' AND label='Link'"
    ).fetchone() is None
    store.close()


def test_supersede_requires_distinct_dates(tmp_path):
    corpus = _corpus(tmp_path, {
        "a.md": _doc("Status", "A state of being active.", "A", "2025-01-01"),
        "b.md": _doc("Status", "A state of being inactive.", "A", "2025-01-01"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    did = store.disagreements()[0]["disagreement_id"]
    with pytest.raises(ValueError):
        resolve(store, did, "supersede", "A")
    store.close()


def test_split_cannot_reuse_an_existing_term(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    g = tmp_path / "g.csv"
    g.write_text("term,definition,owner\n"
                 "Customer,A party with a signed contract.,Sales\n",
                 encoding="utf-8")
    import_rows(store, read_glossary(g), g)
    did = store.disagreements()[0]["disagreement_id"]
    with pytest.raises(ValueError):
        resolve(store, did, "split", "A",
                term_a="Customer", term_b="Prospect")
    store.close()


def test_reserved_words_and_schema_qualified_tables(tmp_path):
    corpus = _corpus(tmp_path, {
        "ddl.sql": ('CREATE TABLE "order" (order_id INTEGER PRIMARY KEY);\n'
                    "CREATE TABLE public.customer (customer_id INTEGER PRIMARY KEY);\n"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    labels = {r[0] for r in store.conn.execute(
        "SELECT label FROM type_candidate WHERE kind='class'")}
    assert {"Order", "Customer"} <= labels
    store.close()
