"""P2 export tests: projections, loss report, loadability."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from rdflib import Graph, Namespace, OWL, RDF, RDFS, SKOS

from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"
LB = Namespace("https://ledbetter.local/ontology#")
LBV = Namespace("https://ledbetter.local/vocab#")


@pytest.fixture()
def dist(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    manifest = run_export(store, str(tmp_path / "dist"))
    yield store, tmp_path / "dist", manifest
    store.close()


def test_all_projections_are_written(dist):
    _, out, manifest = dist
    for name in ("skos.ttl", "ontology-candidate.ttl", "ontology-accepted.ttl",
                 "rdfs.ttl", "ontology-candidate.rdf", "graph.nt",
                 "shapes.ttl", "graph.cypher", "ontology.db", "jsonld.json",
                 "review.csv", "loss-report.md", "export-manifest.json"):
        assert (out / name).exists(), name
    assert manifest["counts"]["skos"] == 6


def test_turtle_files_parse_and_carry_provenance(dist):
    _, out, _ = dist
    g = Graph()
    g.parse(out / "skos.ttl", format="turtle")
    assert (LB.Customer, RDF.type, SKOS.Concept) in g
    quotes = list(g.objects(LB.Customer, LBV.evidenceQuote))
    assert quotes and "CREATE TABLE customer" in str(quotes[0])

    for name in ("ontology-candidate.ttl", "ontology-accepted.ttl", "shapes.ttl"):
        g = Graph()
        g.parse(out / name, format="turtle")
        assert len(g) > 0

    g = Graph()
    g.parse(out / "rdfs.ttl", format="turtle")
    assert (LB.Customer, RDF.type, RDFS.Class) in g

    g = Graph()
    g.parse(out / "ontology-candidate.rdf", format="xml")
    assert (LB.Customer, RDF.type, OWL.Class) in g

    g = Graph()
    g.parse(out / "graph.nt", format="nt")
    assert len(g) > 0


def test_sqlite_export_is_queryable(dist):
    _, out, _ = dist
    conn = sqlite3.connect(out / "ontology.db")
    assert conn.execute("SELECT COUNT(*) FROM class").fetchone()[0] == 6
    assert conn.execute("SELECT COUNT(*) FROM relation").fetchone()[0] == 8
    assert conn.execute("SELECT COUNT(*) FROM definition").fetchone()[0] == 3
    assert conn.execute(
        "SELECT quote FROM class WHERE name='Customer'").fetchone()[0]
    conn.close()


def test_loss_report_is_non_empty_and_specific(dist):
    _, out, _ = dist
    text = (out / "loss-report.md").read_text(encoding="utf-8")
    assert len(text) > 500
    for phrase in ("Confidence", "Bitemporal time", "Conflict status",
                   "Open definition conflicts"):
        assert phrase in text


def test_xlsx_review_pack(dist):
    from openpyxl import load_workbook

    _, out, _ = dist
    wb = load_workbook(out / "review.xlsx")
    assert {"Candidates", "Conflicts", "Definitions", "Gaps"} <= set(wb.sheetnames)
    assert wb["Candidates"].max_row > 1


def test_cypher_has_constraints_and_edges(dist):
    _, out, _ = dist
    text = (out / "graph.cypher").read_text(encoding="utf-8")
    assert "CREATE CONSTRAINT" in text
    assert "MERGE (:OntologyClass" in text
    assert "-[:RELATED" in text


def test_unknown_format_is_rejected(dist):
    store, _, _ = dist
    with pytest.raises(ValueError):
        run_export(store, "unused", ["parquet"])
