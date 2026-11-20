"""ETL specifications across products become candidate lineage edges."""
from __future__ import annotations

from pathlib import Path

from ledbetter.etl import extract
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

ADF = """{"name": "CopyCustomer", "properties": {"type": "Copy",
  "source": {"table": "crm.customer"},
  "target": {"table": "billing.customer"}}}"""

MATILLION = """{"components": [
  {"name": "LoadDim", "source": "staging.customer", "target": "dim.customer"},
  {"name": "LoadFact", "source": "staging.orders", "target": "fact.orders"}]}"""

XML_MAP = """<mapping source="erp.supplier" target="dw.supplier"/>"""


def test_adf_style_json_yields_edges():
    edges = extract(ADF, ".json")
    assert {(e["source"], e["target"]) for e in edges} >= {
        ("crm.customer", "billing.customer")}
    assert all(e["kind"].startswith("etl:") for e in edges)


def test_matillion_components_yield_edges():
    edges = extract(MATILLION, ".json")
    found = {(e["source"], e["target"]) for e in edges}
    assert ("staging.customer", "dim.customer") in found
    assert ("staging.orders", "fact.orders") in found


def test_xml_mapping_yields_edges():
    edges = extract(XML_MAP, ".xml")
    assert [(e["source"], e["target"]) for e in edges] == [("erp.supplier", "dw.supplier")]


def test_unrelated_json_makes_no_claim():
    assert extract('{"name": "report", "columns": ["a", "b"]}', ".json") == []
    assert extract("not a spec", ".json") == []


def test_pipeline_stores_etl_edges_and_skips_prose_reading(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "Load.dtsx").write_text(
        '<DTS:Executable xmlns:DTS="www.microsoft.com/SqlServer/Dts" '
        'source="crm.customer" target="billing.customer"/>', encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    rows = list(store.conn.execute(
        "SELECT source_table, target_table, kind FROM data_lineage"))
    assert any(r["source_table"] == "crm.customer"
               and r["target_table"] == "billing.customer"
               and r["kind"].startswith("etl:") for r in rows)
    store.close()


def test_talend_is_labelled_talend_not_informatica():
    text = '<talendfile><mapping source="erp.supplier" target="dw.supplier"/></talendfile>'
    edges = extract(text, ".item")
    assert edges and all(e["kind"] == "etl:talend" for e in edges)
