"""SHACL conformance: passes on the export, fails on a missing label."""
from __future__ import annotations

from pathlib import Path

from rdflib import Graph, OWL, RDF, URIRef

from ledbetter.cli import main
from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store
from ledbetter.validate import run_validate

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"
BASE = "https://ledbetter.local/ontology#"


def _export(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    run_export(store, str(tmp_path / "dist"))
    store.close()
    return tmp_path / "dist"


def test_export_conforms(tmp_path):
    dist = _export(tmp_path)
    result = run_validate(dist / "shapes.ttl", dist / "ontology-candidate.ttl",
                          dist)
    assert result["conforms"] is True
    assert (dist / "conformance-report.md").exists()
    assert "Conforms:** yes" in (dist / "conformance-report.md").read_text(encoding="utf-8")


def test_missing_label_fails_and_cli_exits_3(tmp_path):
    dist = _export(tmp_path)
    bad = Graph()
    bad.add((URIRef(BASE + "Unlabelled"), RDF.type, OWL.Class))
    bad.serialize(destination=str(dist / "bad.ttl"), format="turtle")

    result = run_validate(dist / "shapes.ttl", dist / "bad.ttl", dist)
    assert result["conforms"] is False

    code = main(["validate", "--shapes", str(dist / "shapes.ttl"),
                 "--data", str(dist / "bad.ttl"), "--out", str(dist)])
    assert code == 3
