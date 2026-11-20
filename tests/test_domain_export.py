"""A domain becomes a portable bundle, not just a page."""
from __future__ import annotations

from pathlib import Path

from rdflib import Graph
from rdflib.namespace import SKOS

from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _corpus(tmp_path: Path) -> Path:
    root = tmp_path / "corpus"
    for unit, table in (("alpha", "employee"), ("beta", "staff")):
        folder = root / "systems" / unit / "departments" / "hr"
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            f"-- An HR record.\nCREATE TABLE {table} (id INTEGER PRIMARY KEY);\n",
            encoding="utf-8")
    return root


def test_domain_bundle_is_written_and_parses(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    manifest = run_export(store, tmp_path / "dist", formats=["skos"])

    folder = tmp_path / "dist" / "domains" / "hr"
    assert (folder / "concepts.json").is_file()
    assert (folder / "concepts.ttl").is_file()
    assert (folder / "README.md").is_file()
    assert manifest["counts"].get("domain_bundles") == 1

    graph = Graph()
    graph.parse(folder / "concepts.ttl", format="turtle")
    labels = {str(label).lower() for label in graph.objects(None, SKOS.prefLabel)}
    assert {"employee", "staff"} <= labels
    store.close()


def test_inferred_domain_layout_also_exports(tmp_path):
    root = tmp_path / "corpus"
    crm = root / "domains" / "crm"
    crm.mkdir(parents=True)
    (crm / "schema.sql").write_text(
        "-- A customer is the party that buys.\nCREATE TABLE customer (id INTEGER);\n",
        encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    run_export(store, tmp_path / "dist", formats=["skos"])
    folders = [p.name for p in (tmp_path / "dist" / "domains").iterdir()]
    assert "crm" in folders
    text = (tmp_path / "dist" / "domains" / "crm" / "concepts.ttl").read_text(
        encoding="utf-8")
    assert "Customer" in text
    store.close()


def test_bundle_marks_provisional_table_matches(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    store.conn.execute(
        """INSERT INTO table_match
           (match_id, a_key, b_key, a_table, b_table, a_unit, b_unit, department,
            score, coverage, relationship, confidence, rationale, conditions,
            differences, purpose, status, provisional, policy_decision,
            decision_policy, method, created_at)
           VALUES ('m1','a','b','employee','staff','alpha','beta','hr',0.9,0.9,
                   'same_entity',0.99,'why','[]','[]','headcount','provisional',
                   1,'accepted','policy:gated-v1','test','2026-11-12')""")
    store.conn.commit()
    run_export(store, tmp_path / "dist", formats=["skos"])
    text = (tmp_path / "dist" / "domains" / "hr" / "concepts.ttl").read_text(
        encoding="utf-8")
    assert "provisional" in text
    assert "policy:gated-v1" in text
    store.close()
