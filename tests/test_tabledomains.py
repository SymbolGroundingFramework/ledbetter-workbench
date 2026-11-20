"""Table domain is inferred from the schema, and it gates matching."""
from __future__ import annotations

from pathlib import Path

from ledbetter import scale
from ledbetter.llm_extract import LLMOptions
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store
from ledbetter.tabledomains import infer

CANNED = ('<answer>{"domains":[{"name":"Customer","confidence":0.9,'
          '"reason":"columns describe a buyer"}]}</answer>')


def _corpus(tmp_path: Path) -> Path:
    root = tmp_path / "corpus"
    (root / "schemas").mkdir(parents=True)
    (root / "schemas" / "crm.sql").write_text(
        "CREATE TABLE customer (email_address TEXT, postal_code TEXT);\n",
        encoding="utf-8")
    (root / "schemas" / "hr.sql").write_text(
        "CREATE TABLE employee (email_address TEXT, postal_code TEXT);\n",
        encoding="utf-8")
    return root


def test_inferred_domains_gate_matching(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    ids = {row["display_name"].replace("\\", "/"): row["source_id"]
           for row in store.conn.execute("SELECT display_name, source_id FROM source")}
    store.set_table_domains(ids["schemas/crm.sql"], "customer",
                            [{"name": "Customer", "confidence": 0.9}], "test")
    store.set_table_domains(ids["schemas/hr.sql"], "employee",
                            [{"name": "Employee", "confidence": 0.9}], "test")

    terms = scale.build_index(store)
    by_domain = {term.name: term.domain for term in terms if term.name == "email_address"}
    assert by_domain == {"email_address": "Employee"} or         set(term.domain for term in terms if term.name == "email_address") == {
            "Customer", "Employee"}

    pairs, _ = scale.blocks(terms)
    assert not any({p.a.name, p.b.name} == {"email_address"} for p in pairs)
    store.close()


def test_infer_writes_table_domains(tmp_path, monkeypatch):
    monkeypatch.setattr("ledbetter.tabledomains.run_resilient",
                        lambda *args, **kwargs: (CANNED, None, False))
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    stats = infer(store, LLMOptions(enabled=True, model="stub"), tmp_path / "out")
    assert stats["inferred"] >= 1
    domains = {row["domain"] for row in store.table_domains()}
    assert "Customer" in domains
    store.close()


def test_discovery_runs_table_domain_inference(tmp_path, monkeypatch):
    monkeypatch.setattr("ledbetter.llm_extract.run_wrapper",
                        lambda *args, **kwargs: ("<answer>{}</answer>", None))
    monkeypatch.setattr("ledbetter.tabledomains.run_resilient",
                        lambda *args, **kwargs: (CANNED, None, False))
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    options = LLMOptions(enabled=True, model="stub", max_calls=0,
                         table_domain_calls=4)
    run_discover(store, str(tmp_path / "out"), llm=options)
    assert store.table_domains(), "discovery should classify table domains"
    store.close()
