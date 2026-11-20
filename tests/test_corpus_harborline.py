"""Regression test for the synthetic Harborline corpus."""
from __future__ import annotations

from pathlib import Path

from ledbetter.glossary import read_glossary, reconcile
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "harborline"


def test_harborline_corpus_extracts_across_sources(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))

    assert store.conn.execute("SELECT COUNT(*) FROM source_table").fetchone()[0] == 17
    roles = {r[0] for r in store.conn.execute("SELECT DISTINCT role FROM source_table")}
    assert {"entity", "dimension", "fact"} <= roles

    domains = {r["name"] for r in store.conn.execute("SELECT * FROM domain")}
    assert domains == {"Finance", "Sales", "Operations", "Support"}

    claims = store.definition_claims()
    assert len(claims) >= 25
    terms = {c["term"].lower() for c in claims}
    assert {"customer", "shipment", "consignment", "active customer", "dwell time"} <= terms

    # Email claims are present, so the mbox path really ran.
    email_count = store.conn.execute(
        """SELECT COUNT(*) FROM definition_claim c
           JOIN type_candidate t USING (candidate_id) WHERE t.extractor='email'"""
    ).fetchone()[0]
    assert email_count >= 4

    # Exactly the three intended disagreements survive de-duplication.
    rows = store.disagreements()
    assert len(rows) == 3
    conflict_terms = {d["term"].lower() for d in rows}
    assert conflict_terms == {"active customer", "dwell time", "shipment"}
    assert all(d["holder_a"] and d["holder_b"] and d["at_a"] and d["at_b"]
               for d in store.disagreements())

    people = {s["person"] for s in store.stewards()}
    assert {"D. Okafor", "M. Chen", "T. Nguyen", "J. Ruiz"} <= people

    store.close()


def test_harborline_glossary_reconciliation(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    rows = read_glossary(CORPUS / "glossaries" / "baseline_glossary.csv")
    result = reconcile(store, rows)
    assert len(result["matched"]) >= 8
    assert {r["term"] for r in result["new"]} == {"Spot rate"}
    assert {"Severity"} <= {r["term"] for r in result["missing"]}
    store.close()
