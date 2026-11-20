"""Hostile but realistic inputs: vendor DDL, other languages, procedures."""
from __future__ import annotations

from pathlib import Path

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

SQL_SERVER = """\
CREATE TABLE [dbo].[InvoiceHeader] (
    [InvoiceID] INT IDENTITY(1,1) PRIMARY KEY,
    [CustomerName] NVARCHAR(200)
);
GO
CREATE TABLE [dbo].[InvoiceLine] (
    [LineID] INT IDENTITY(1,1) PRIMARY KEY,
    [InvoiceID] INT NOT NULL
);
GO
"""

PROCEDURE = """\
CREATE OR REPLACE PROCEDURE close_it (p_id IN NUMBER) AS
BEGIN
  UPDATE work_order SET status = 'CLOSED' WHERE id = p_id;
END;
/
"""


def _run(tmp_path, files):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    for name, text in files.items():
        path = corpus / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_sql_server_go_batches_are_all_parsed(tmp_path):
    store = _run(tmp_path, {"sqlserver.sql": SQL_SERVER})
    names = {r[0] for r in store.conn.execute(
        "SELECT table_name FROM source_table")}
    assert {"InvoiceHeader", "InvoiceLine"} <= names
    store.close()


def test_non_python_code_is_parsed_generically(tmp_path):
    store = _run(tmp_path, {
        "InvoiceService.java": "public class InvoiceService {}\n",
        "InvoiceService.cs": "public sealed class InvoiceService {}\n",
    })
    extractors = {r[0] for r in store.conn.execute(
        "SELECT DISTINCT extractor FROM type_candidate WHERE extractor LIKE 'code:%'")}
    assert extractors & {"code:java", "code:csharp"}, extractors
    statuses = {r[0] for r in store.conn.execute(
        "SELECT status FROM source WHERE display_name LIKE '%InvoiceService%'")}
    assert statuses == {"parsed"}, statuses
    reasons = [r[0] for r in store.conn.execute(
        "SELECT reason FROM gap_item WHERE subject LIKE '%InvoiceService%'")]
    assert not any("no code extractor" in r for r in reasons)
    store.close()


def test_stored_procedure_is_named_not_generic_parse_failure(tmp_path):
    store = _run(tmp_path, {"close_it.sql": PROCEDURE})
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE subject='close_it.sql'").fetchone()
    assert gap and "stored procedure" in gap["reason"]
    store.close()


def test_markdown_glossary_table_is_a_known_gap(tmp_path):
    table = """\
# Glossary

| Term | Definition | Owner |
|---|---|---|
| Active project | A project with contract value greater than zero. | Finance |
"""
    store = _run(tmp_path, {"glossary_table.md": table})
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE subject='glossary_table.md'").fetchone()
    assert gap and "no definitional statements" in gap["reason"]
    store.close()
