"""An SSIS package is a graph, not prose: say so instead of misreading it."""
from __future__ import annotations

from pathlib import Path

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

DTSX = """<?xml version="1.0"?>
<DTS:Executable xmlns:DTS="www.microsoft.com/SqlServer/Dts">
  <DTS:Property DTS:Name="ObjectName">LoadCustomer</DTS:Property>
</DTS:Executable>"""


def test_dtsx_is_unsupported_not_silently_prose(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "LoadCustomer.dtsx").write_text(DTSX, encoding="utf-8")
    (corpus / "notes.md").write_text(
        "## Active customer\n\nActive customer means a customer with a purchase this year.\n", encoding="utf-8")

    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))

    row = store.conn.execute(
        "SELECT status FROM source WHERE display_name='LoadCustomer.dtsx'").fetchone()
    assert row["status"] == "failed"

    gap = store.conn.execute(
        """SELECT reason FROM gap_item WHERE subject='LoadCustomer.dtsx'""").fetchone()
    assert gap is not None
    assert "SSIS package" in gap["reason"]
    assert "no definitional statements" not in gap["reason"]

    # Ordinary documents still parse.
    assert store.definition_claims()
    store.close()
