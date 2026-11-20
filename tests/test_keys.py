"""Key identification: PK, FK, composite keys, unique indexes, dbt tests."""
from __future__ import annotations

from pathlib import Path

from ledbetter.parsers import parse_dbt, parse_ddl
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

DDL = """
CREATE TABLE parent (
    a INT,
    b INT,
    PRIMARY KEY (a, b),
    UNIQUE (a)
);
CREATE TABLE child (
    x INT,
    y INT,
    CONSTRAINT fk_pair FOREIGN KEY (x, y) REFERENCES parent (a, b)
);
CREATE UNIQUE INDEX ux_child ON child (x);
"""

DBT = """
version: 2
models:
  - name: dim_customer
    description: Customer dimension.
    columns:
      - name: customer_id
        description: Surrogate key.
        data_tests:
          - unique
          - not_null
      - name: customer_name
        description: Legal name.
"""


def test_ddl_keys_are_parsed():
    tables, gaps = parse_ddl(DDL, "keys.sql")
    by = {t.name: t for t in tables}
    assert by["parent"].pk == ["a", "b"]
    assert by["parent"].unique[0][0] == ["a"]
    assert by["child"].unique[0][0] == ["x"]
    assert by["child"].columns[0].fk_table == "parent"
    assert by["child"].columns[0].fk_column == "a"
    assert by["child"].columns[1].fk_column == "b"
    assert gaps == []


def test_keys_become_candidates_with_annotations(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "keys.sql").write_text(DDL, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))

    def props(label):
        row = store.conn.execute(
            "SELECT definition FROM type_candidate WHERE kind='property' AND label=?",
            (label,)).fetchone()
        return row["definition"] if row else None

    assert "Primary key" in props("Parent.a")
    assert "Primary key" in props("Parent.b")
    assert "Foreign key -> Parent.a" in props("Child.x")
    assert "Foreign key -> Parent.b" in props("Child.y")
    assert "Unique key" in props("Child.x")

    labels = {r[0] for r in store.conn.execute(
        "SELECT label FROM type_candidate WHERE kind='constraint'")}
    assert "Parent primary key" in labels
    assert "Parent unique (a)" in labels
    assert "Child unique (x)" in labels

    relations = {r[0] for r in store.conn.execute(
        "SELECT label FROM type_candidate WHERE kind='relation'")}
    assert "Child.x -> Parent" in relations
    assert "Child.y -> Parent" in relations
    store.close()


def test_dbt_unique_and_not_null_tests_become_key_signals(tmp_path):
    tables, gaps = parse_dbt(DBT, "schema.yml")
    table = tables[0]
    col = next(c for c in table.columns if c.name == "customer_id")
    assert col.unique is True
    assert col.nullable is False
    assert gaps == []

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "schema.yml").write_text(DBT, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    prop = store.conn.execute(
        "SELECT definition FROM type_candidate WHERE kind='property' "
        "AND label='DimCustomer.customer_id'").fetchone()
    assert prop and "Unique key" in prop["definition"]
    store.close()
