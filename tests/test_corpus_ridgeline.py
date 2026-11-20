"""A multi-business-unit civil contractor corpus, richer than Harborline."""
from __future__ import annotations

from pathlib import Path

from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.similarity import similar_pairs
from ledbetter.store import Store
from ledbetter.validate import run_validate

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "ridgeline"


def _run(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_ridgeline_corpus_survives_multi_unit_scale(tmp_path):
    store = _run(tmp_path)
    one = lambda sql: store.conn.execute(sql).fetchone()[0]
    assert one("SELECT COUNT(*) FROM source_table") == 54
    assert one("SELECT COUNT(*) FROM type_candidate WHERE kind='class'") >= 50
    assert one("SELECT COUNT(*) FROM type_candidate WHERE kind='property'") >= 350
    assert one("SELECT COUNT(*) FROM type_candidate WHERE kind='relation'") >= 55
    assert one("SELECT COUNT(*) FROM definition_claim") >= 50
    assert one("SELECT COUNT(*) FROM disagreement") >= 5
    assert one("SELECT COUNT(*) FROM gap_item WHERE kind='other'") <= 26

    roles = {r[0] for r in store.conn.execute(
        "SELECT DISTINCT role FROM source_table")}
    assert {"entity", "junction", "history", "reference"} <= roles

    tables = {r[0] for r in store.conn.execute(
        "SELECT DISTINCT table_name FROM source_table")}
    assert {"business_unit", "project", "cost_code", "production_batch",
            "well", "tunnel_segment", "federal_contract"} <= tables

    # Every candidate has a citation.
    assert store.conn.execute(
        """SELECT COUNT(*) FROM type_candidate c
           LEFT JOIN candidate_evidence e USING (candidate_id)
           WHERE e.candidate_id IS NULL""").fetchone()[0] == 0
    store.close()


def test_ridgeline_domains_and_exports(tmp_path):
    store = _run(tmp_path)
    domains = {r[0] for r in store.conn.execute("SELECT name FROM domain")}
    assert {"RIDGE", "Tunnel", "Water", "Riverbend", "Pacific"} <= domains

    dist = tmp_path / "dist"
    run_export(store, str(dist))
    for name in ("skos.ttl", "ontology-candidate.ttl", "shapes.ttl",
                 "ontology.db", "graph.cypher", "loss-report.md"):
        assert (dist / name).is_file(), name
    result = run_validate(dist / "shapes.ttl",
                          dist / "ontology-candidate.ttl", dist)
    assert result["conforms"] is True
    store.close()


def test_ridgeline_legacy_spellings_are_proposed_not_merged(tmp_path):
    store = _run(tmp_path)
    pairs = similar_pairs(store, threshold=0.65, limit=500)
    seen = {(p["a"], p["b"]) for p in pairs} | {(p["b"], p["a"]) for p in pairs}
    expected = [
        ("CustomerLegacy.cust_nm", "InvoiceHdr.customer_name"),
        ("InvoiceHdr.invoicedt", "InvoiceHdr.inv_dt"),
        ("JobMaster.job_no", "Project.project_number"),
        ("JobMaster.contract_amt", "Project.contract_value"),
        ("InvoiceLine.qty", "SalesOrderLine.quantity"),
    ]
    missing = [pair for pair in expected if pair not in seen]
    assert not missing, missing
    # Proposals only: the legacy and canonical columns remain distinct candidates.
    labels = {r[0] for r in store.conn.execute(
        "SELECT label FROM type_candidate WHERE kind='property'")}
    assert {"CustomerLegacy.cust_nm", "Customer.customer_id",
            "InvoiceHdr.invoicedt", "InvoiceHdr.inv_dt"} <= labels
    store.close()


def test_ridgeline_key_relations_present(tmp_path):
    store = _run(tmp_path)
    labels = {r[0] for r in store.conn.execute(
        "SELECT label FROM type_candidate WHERE kind='relation'")}
    assert any("Project" in label and "BusinessUnit" in label for label in labels)
    assert any("CostCode" in label and "CostCode" in label for label in labels)
    assert any("TbmRun" in label or "Tbm" in label for label in labels)
    store.close()
