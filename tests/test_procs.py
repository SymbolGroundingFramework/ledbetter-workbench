"""Stored procedures: reads, writes, guards as evidence-backed candidates."""
from __future__ import annotations

from ledbetter import procs
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

TSQL = """CREATE PROCEDURE usp_SettleInvoice @invoice_id INT, @amount MONEY AS
BEGIN
  IF @amount <= 0 THROW 50001, 'amount must be positive', 1;
  UPDATE invoice SET status = 'paid' WHERE invoice_id = @invoice_id;
  INSERT INTO payment (invoice_id, amount, paid_dt)
    SELECT @invoice_id, @amount, GETDATE() FROM invoice WHERE invoice_id = @invoice_id;
END
"""

PLSQL = """CREATE OR REPLACE PROCEDURE assign_manager (p_e IN NUMBER, p_m IN NUMBER) AS
BEGIN
  IF p_e = p_m THEN
    RAISE_APPLICATION_ERROR(-20001, 'no self management');
  END IF;
  UPDATE employee SET manager_id = p_m WHERE employee_id = p_e;
END;
"""


def test_split_and_parse_tsql():
    blocks = procs.split_procedures(TSQL)
    assert len(blocks) == 1
    parsed = procs.parse_procedure(blocks[0]["name"], blocks[0]["body"])
    assert parsed["name"] == "usp_SettleInvoice"
    assert "invoice" in parsed["reads"]
    assert "invoice" in parsed["writes"] and "payment" in parsed["writes"]
    assert parsed["guards"]


def test_parse_plsql():
    blocks = procs.split_procedures(PLSQL)
    assert blocks and blocks[0]["name"] == "assign_manager"
    parsed = procs.parse_procedure(blocks[0]["name"], blocks[0]["body"])
    assert "employee" in parsed["writes"]
    assert any("p_e = p_m" in g for g in parsed["guards"])


def test_pipeline_stores_lineage_and_rules(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "proc.sql").write_text(TSQL, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    lineage = [dict(r) for r in store.conn.execute(
        "SELECT * FROM data_lineage WHERE kind LIKE 'proc:%'")]
    assert lineage
    assert any("payment" in r["target_table"] for r in lineage)
    rules = [dict(r) for r in store.conn.execute(
        "SELECT * FROM rule WHERE source LIKE 'proc:%'")]
    assert rules
    assert any("amount must be positive" in (r["evidence"] or "")
               or "positive" in r["statement"] for r in rules)
    store.close()
