"""LLM column-purpose semantics: one table, all columns, purpose as join key."""
from __future__ import annotations

from pathlib import Path

from ledbetter.cli import main
from ledbetter.llm_extract import LLMOptions
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.semantics import (annotate_all, build_prompt, propose_matches,
                                 table_columns, write_report)
from ledbetter.store import Store

DDL = """
CREATE TABLE customer (
    cust_id            INTEGER PRIMARY KEY,
    cust_nm            VARCHAR(80),
    customer_name      VARCHAR(80),
    customer_identifier INTEGER
);
"""

CANNED = """<answer>
{"columns": [
  {"name": "cust_id", "purpose": "customer identifier"},
  {"name": "cust_nm", "purpose": "customer name"},
  {"name": "customer_name", "purpose": "customer name"},
  {"name": "customer_identifier", "purpose": "customer identifier"},
  {"name": "ghost", "purpose": "invented column"}
]}
</answer>"""


def _store(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "customer.sql").write_text(DDL, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_prompt_contains_every_column(tmp_path):
    store = _store(tmp_path)
    cols = table_columns(store, "customer")
    prompt = build_prompt("customer", "entity", cols)
    for name in ("cust_id", "cust_nm", "customer_name", "customer_identifier"):
        assert f"- {name}" in prompt
    store.close()


def test_annotate_and_match_by_purpose(tmp_path, monkeypatch):
    calls = []

    def fake(prompt, options, out_dir):
        calls.append(prompt)
        return CANNED, None

    monkeypatch.setattr("ledbetter.semantics.run_wrapper", fake)
    store = _store(tmp_path)
    options = LLMOptions(enabled=True, model="stub", max_calls=1)
    stats = annotate_all(store, options, tmp_path / "out", max_tables=1)
    assert stats["accepted"] == 4
    assert stats["rejected"] == 1              # ghost invented
    assert stats["missing"] == 0
    assert stats["calls"] == 1
    assert "cust_nm" in calls[0] and "customer_name" in calls[0]

    matches = propose_matches(store)
    pairs = {(m["a"], m["b"]) for m in matches}
    assert ("Customer.cust_nm", "Customer.customer_name") in pairs
    assert ("Customer.cust_id", "Customer.customer_identifier") in pairs
    assert all(m["context"] == "same-table" for m in matches)

    path = write_report(matches, tmp_path / "out")
    assert "customer name" in path.read_text(encoding="utf-8")
    store.close()


def test_wrapper_failure_is_reported(tmp_path, monkeypatch):
    monkeypatch.setattr("ledbetter.semantics.run_wrapper",
                        lambda p, o, d: (None, "network down"))
    store = _store(tmp_path)
    stats = annotate_all(store, LLMOptions(enabled=True, model="stub"),
                         tmp_path / "out", max_tables=1)
    assert stats["accepted"] == 0
    assert stats["errors"]
    store.close()


def test_semantics_cli_lists_existing_purposes(tmp_path, monkeypatch):
    monkeypatch.setattr("ledbetter.semantics.run_wrapper",
                        lambda p, o, d: (CANNED, None))
    store = _store(tmp_path)
    annotate_all(store, LLMOptions(enabled=True, model="stub"),
                 tmp_path / "out", max_tables=1)
    store.close()
    code = main(["--db", str(tmp_path / "studio.db"), "semantics",
                 "--out", str(tmp_path / "out")])
    assert code == 0
    assert (tmp_path / "out" / "column-matches.md").exists()
