"""Identifier-variant matching: spelling, abbreviations, and proximity."""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from ledbetter.cli import main
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.similarity import canonical, score, similar_pairs
from ledbetter.store import Store
from ledbetter.web import create_app

CORPUS = """CREATE TABLE customer (
    cust_id      INTEGER PRIMARY KEY,
    cust_nm      VARCHAR(120),
    cust_addr    VARCHAR(200)
);
"""

MDM = """CREATE TABLE customer (
    customer_id      INTEGER PRIMARY KEY,
    customer_name    VARCHAR(120),
    customer_address VARCHAR(200)
);
"""


def _corpus(tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "crm.sql").write_text(CORPUS, encoding="utf-8")
    (root / "mdm.sql").write_text(MDM, encoding="utf-8")
    return root


def test_canonical_variants_collapse():
    variants = ["cust_nm", "cust_name", "custname", "customer_name",
                "customer_nm", "customername"]
    assert {canonical(v) for v in variants} == {"customer name"}
    assert all(score("cust_nm", v) == 1.0 for v in variants)
    assert 0.6 <= score("customer", "customer_name") < 0.85
    assert score("exception_code", "exception_id") < 0.65
    assert score("gate_in_at", "gate_out_at") < 0.65


def test_variant_pairs_use_same_table_context(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    pairs = similar_pairs(store, threshold=0.85)
    keys = {(p["a"], p["b"]) for p in pairs}
    assert ("Customer.cust_nm", "Customer.customer_name") in keys
    assert ("Customer.cust_addr", "Customer.customer_address") in keys
    assert ("Customer.cust_id", "Customer.customer_id") in keys
    match = next(p for p in pairs
                 if p["a"] == "Customer.cust_nm" and p["b"] == "Customer.customer_name")
    assert match["score"] == 1.0
    assert "same-table" in match["context"]
    store.close()


def test_similar_cli_writes_report(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    store.close()
    code = main(["--db", str(tmp_path / "studio.db"), "similar",
                 "--out", str(tmp_path / "out")])
    assert code == 0
    text = (tmp_path / "out" / "similarity.md").read_text(encoding="utf-8")
    assert "Customer.cust_nm" in text
    assert "same-table" in text


def test_similarity_web_page(tmp_path):
    db = tmp_path / "studio.db"
    store = Store(db)
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    store.close()
    client = TestClient(create_app(str(db), str(tmp_path / "dist")))
    response = client.get("/similarity")
    assert response.status_code == 200
    assert "customer_name" in response.text
