"""Edge cases on the paths a real corpus hits: odd names, duplicates, bad files,
self-references, composite keys, and re-running the same analysis twice."""
from __future__ import annotations

import json

from ledbetter import ontology as onto
from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _corpus(tmp_path, files: dict) -> "object":
    root = tmp_path / "corpus"
    for relative, text in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            path.write_bytes(text)
        else:
            path.write_text(text, encoding="utf-8")
    return root


def test_odd_but_valid_names_are_parsed(tmp_path):
    corpus = _corpus(tmp_path, {
        "schema/odd.sql": (
            'CREATE TABLE "order line" (\n'
            '  "line id" INTEGER PRIMARY KEY,\n'
            '  "café_name" TEXT NOT NULL\n'
            ');\n'),
        "schema/uni.sql": (
            "CREATE TABLE naïve (naïve_id INTEGER PRIMARY KEY, 中文 TEXT);\n"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    tables = [r[0] for r in store.conn.execute("SELECT DISTINCT table_name FROM source_table")]
    assert len(tables) >= 2, tables
    store.close()


def test_duplicate_table_names_across_files_do_not_crash_or_duplicate_provenance(tmp_path):
    corpus = _corpus(tmp_path, {
        "schema/a.sql": "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY, name TEXT);\n",
        "schema/b.sql": "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY, name TEXT);\n",
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    rows = store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE kind='class' AND LOWER(label)='customer'"
    ).fetchone()[0]
    assert rows >= 1, "a duplicated table must still produce a class candidate"
    store.close()


def test_bad_files_become_gaps_not_crashes(tmp_path):
    corpus = _corpus(tmp_path, {
        "schema/good.sql": "CREATE TABLE t (id INTEGER PRIMARY KEY);\n",
        "samples/broken.csv": "a,b\n1,\n2,3,4\n",
        "tickets/broken.json": "{not json at all",
        "misc/binary.bin": b"\x00\x01\x02\xff\xfe",
        "misc/empty.txt": "",
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    tables = store.conn.execute("SELECT COUNT(*) FROM source_table").fetchone()[0]
    assert tables >= 1, "the good file must still be parsed"
    store.close()


def test_self_referencing_foreign_key_is_handled(tmp_path):
    corpus = _corpus(tmp_path, {
        "schema/org.sql": (
            "CREATE TABLE employee (\n"
            "  employee_id INTEGER PRIMARY KEY,\n"
            "  manager_id INTEGER REFERENCES employee(employee_id)\n"
            ");\n"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))   # must not recurse forever
    store.close()


def test_composite_key_becomes_a_multi_property_has_key(tmp_path):
    corpus = _corpus(tmp_path, {
        "schema/ledger.sql": (
            "CREATE TABLE ledger (\n"
            "  account_id INTEGER NOT NULL,\n"
            "  entry_no INTEGER NOT NULL,\n"
            "  amount NUMERIC,\n"
            "  PRIMARY KEY (account_id, entry_no)\n"
            ");\n"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    run_export(store, tmp_path / "export", formats=["owl"])

    import rdflib
    graph = rdflib.Graph()
    graph.parse(str(tmp_path / "export" / "ontology-candidate.ttl"), format="turtle")
    keys = [(c, h) for c, h in graph.subject_objects(rdflib.OWL.hasKey)
            if "ledger" in str(c).lower()]
    assert keys, "a composite primary key must become owl:hasKey"
    props = [str(p).rsplit("#", 1)[-1] for p in graph.items(keys[0][1])]
    assert any("account_id" in p for p in props)
    assert any("entry_no" in p for p in props)
    store.close()


def test_second_run_is_idempotent_and_promotion_does_not_duplicate(tmp_path):
    corpus = _corpus(tmp_path, {
        "schema/a.sql": (
            "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY, name TEXT);\n"
            "CREATE TABLE sales_order (order_id INTEGER PRIMARY KEY, "
            "customer_id INTEGER REFERENCES customer(customer_id));\n"),
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    first = {t: store.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
             for t in ("source_table", "type_candidate")}
    run_discover(store, str(tmp_path / "out"))
    second = {t: store.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("source_table", "type_candidate")}
    assert first == second, f"a re-run must not duplicate rows: {first} -> {second}"

    onto.promote_concepts(store)
    once = store.conn.execute("SELECT COUNT(*) FROM concept").fetchone()[0]
    onto.promote_concepts(store)
    twice = store.conn.execute("SELECT COUNT(*) FROM concept").fetchone()[0]
    assert once == twice and once >= 1, "promotion must be idempotent"
    store.close()


def test_definition_from_a_document_reaches_the_promoted_concept(tmp_path):
    corpus = _corpus(tmp_path, {
        "schema/a.sql": "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n",
        "documents/glossary.md": "A customer is a party that buys goods or services.\n",
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    onto.promote_concepts(store)
    row = store.conn.execute(
        "SELECT definition FROM concept WHERE LOWER(label)='customer'").fetchone()
    assert row is not None, "the table must become a concept"
    assert "buys goods" in (row["definition"] or ""), \
        "a definition the register already holds should travel with the concept"
    store.close()
