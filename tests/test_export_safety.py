"""Export safety and reproducibility: untrusted text, and byte-stable output."""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from openpyxl import load_workbook

from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

PAYLOAD = '=HYPERLINK("http://evil.example","click")'


def _corpus(tmp_path: Path) -> Path:
    corpus = tmp_path / "corpus"
    (corpus / "schema").mkdir(parents=True)
    (corpus / "schema" / "s.sql").write_text(
        "CREATE TABLE customer (\n"
        "  customer_id INTEGER PRIMARY KEY,\n"
        f"  name TEXT -- {PAYLOAD}\n"
        ");\n", encoding="utf-8")
    return corpus


def _store(tmp_path: Path) -> Store:
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_xlsx_never_writes_a_formula_cell(tmp_path):
    store = _store(tmp_path)
    run_export(store, tmp_path / "dist", formats=["xlsx"])
    sheet = load_workbook(tmp_path / "dist" / "review.xlsx")
    formulas = [(ws.title, c.coordinate) for ws in sheet.worksheets
                for row in ws.iter_rows() for c in row if c.data_type == "f"]
    assert not formulas, f"untrusted text became a live formula: {formulas}"
    store.close()


def test_csv_neutralizes_formula_prefixes(tmp_path):
    store = _store(tmp_path)
    run_export(store, tmp_path / "dist", formats=["csv"])
    text = (tmp_path / "dist" / "review.csv").read_text(encoding="utf-8")
    assert "'=HYPERLINK" in text, "the payload should be neutralized with a quote"
    assert "\n=HYPERLINK" not in text and ",=HYPERLINK" not in text
    store.close()


@pytest.mark.parametrize("name", ["graph.nt", "ontology-candidate.ttl",
                                  "skos.ttl", "shapes.ttl", "graph.cypher"])
def test_exports_are_byte_stable_across_runs(tmp_path, name):
    """An unchanged register must export identical bytes, or a checked-in export
    cannot be diffed and CI drift checks are meaningless."""
    store = _store(tmp_path)
    run_export(store, tmp_path / "a", formats=["skos", "owl", "shacl",
                                               "cypher", "nt"])
    run_export(store, tmp_path / "b", formats=["skos", "owl", "shacl",
                                               "cypher", "nt"])
    first = hashlib.sha256((tmp_path / "a" / name).read_bytes()).hexdigest()
    second = hashlib.sha256((tmp_path / "b" / name).read_bytes()).hexdigest()
    assert first == second, f"{name} changed between two exports of one register"
    store.close()


def test_the_run_timestamp_lives_in_the_dataset_description(tmp_path):
    store = _store(tmp_path)
    run_export(store, tmp_path / "dist", formats=["owl", "shacl"])
    # the model artifacts carry no run time...
    owl = (tmp_path / "dist" / "ontology-candidate.ttl").read_text(encoding="utf-8")
    assert "dcterms:modified" not in owl
    # ...but the bundle description does, because it describes the run
    dataset = (tmp_path / "dist" / "dataset.ttl").read_text(encoding="utf-8")
    assert "modified" in dataset or "issued" in dataset
    store.close()


def test_review_pack_contains_every_candidate(tmp_path):
    """A review pack that omits constraints or definitions is a silent loss."""
    corpus = tmp_path / "corpus"
    (corpus / "schema").mkdir(parents=True)
    (corpus / "schema" / "s.sql").write_text(
        "CREATE TABLE customer (\n"
        "  customer_id INTEGER PRIMARY KEY,\n"
        "  status TEXT CHECK (status IN ('a','b'))\n"
        ");\n", encoding="utf-8")
    (corpus / "documents").mkdir()
    (corpus / "documents" / "d.md").write_text(
        "## Customer\n\n- **Definition:** a buyer.\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    run_export(store, tmp_path / "dist", formats=["csv", "xlsx"])
    total = store.conn.execute("SELECT COUNT(*) FROM type_candidate").fetchone()[0]
    rows = (tmp_path / "dist" / "review.csv").read_text(encoding="utf-8").count("\n") - 1
    assert rows == total, f"CSV has {rows} rows for {total} candidates"
    sheet = load_workbook(tmp_path / "dist" / "review.xlsx")["Candidates"]
    assert sheet.max_row - 1 == total
    store.close()
