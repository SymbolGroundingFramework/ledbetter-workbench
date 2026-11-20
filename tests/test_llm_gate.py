"""The LLM gate: disabled means no call, never a hang."""
from __future__ import annotations

import time

from ledbetter.llm_extract import LLMOptions, run_resilient
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def test_disabled_options_never_call_the_model(tmp_path):
    started = time.monotonic()
    raw, error, cached = run_resilient(
        "prompt", LLMOptions(enabled=False), tmp_path)
    assert raw is None
    assert error == "llm disabled"
    assert time.monotonic() - started < 2


def test_discover_with_disabled_llm_completes(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "schema.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY, name TEXT);\n",
        encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    started = time.monotonic()
    manifest = run_discover(store, str(tmp_path / "out"),
                            llm=LLMOptions(enabled=False))
    assert manifest["counts"]["tables"] == 1
    assert time.monotonic() - started < 10
    store.close()
