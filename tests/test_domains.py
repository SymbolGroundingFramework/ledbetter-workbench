"""Domain inference requires at least two independent signal classes."""
from __future__ import annotations

from pathlib import Path

from ledbetter.domains import infer_domains, list_domains
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

DECLARED = """# Support notes

Domain: Support

## Ticket

- **Definition:** A customer-reported issue tracked to resolution.  
  Holder: Support · 2025-01-01
"""

UNDECLARED = """# Support notes

## Ticket

- **Definition:** A customer-reported issue tracked to resolution.  
  Holder: Support · 2025-01-01
"""


def _run(tmp_path: Path, text: str):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    folder = corpus / "domains" / "support"
    folder.mkdir(parents=True)
    (folder / "notes.md").write_text(text, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_one_signal_is_not_a_domain(tmp_path):
    store = _run(tmp_path, UNDECLARED)
    assert list_domains(store) == []
    store.close()


def test_path_plus_declaration_creates_inferred_domain(tmp_path):
    store = _run(tmp_path, DECLARED)
    domains = list_domains(store)
    assert len(domains) == 1
    row = domains[0]
    assert row["name"] == "Support"
    assert row["status"] == "inferred"
    assert "declaration" in row["basis"] and "path" in row["basis"]
    assert row["sources"] == 1
    store.close()


def test_table_prefix_is_the_second_signal(tmp_path):
    corpus = tmp_path / "corpus"
    folder = corpus / "domains" / "finance"
    folder.mkdir(parents=True)
    (folder / "notes.md").write_text(
        "# Finance\n\nDomain: Finance\n", encoding="utf-8")
    (folder / "finance_schema.sql").write_text(
        "CREATE TABLE finance_invoice (invoice_id INTEGER PRIMARY KEY);\n",
        encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    row = list_domains(store)[0]
    assert row["name"] == "Finance"
    assert row["tables"] == 1
    assert "table" in row["basis"]
    store.close()
