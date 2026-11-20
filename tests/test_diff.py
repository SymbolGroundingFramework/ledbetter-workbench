"""Drift detection and the CI gate."""
from __future__ import annotations

import json
from pathlib import Path

from ledbetter.cli import main
from ledbetter.diff import compare, load_register, write_report
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"


def _reg(candidates, definitions=None):
    return {"candidates": candidates, "definitions": definitions or []}


def test_compare_classifies_changes():
    base = _reg([
        {"kind": "class", "label": "Customer", "role": "entity",
         "definition": "A buyer", "standing": "candidate",
         "source": "a.sql", "selector": "4"},
        {"kind": "property", "label": "Customer.id", "role": None,
         "definition": None, "standing": "candidate",
         "source": "a.sql", "selector": "5"},
        {"kind": "class", "label": "Legacy", "role": "entity",
         "definition": None, "standing": "candidate",
         "source": "a.sql", "selector": "9"},
    ], [{"term": "active", "holder": "A", "definition": "old"}])

    current = _reg([
        {"kind": "class", "label": "Customer", "role": "reference",
         "definition": "A buyer", "standing": "accepted",
         "source": "a.sql", "selector": "4"},
        {"kind": "property", "label": "Customer.customer_id", "role": None,
         "definition": None, "standing": "candidate",
         "source": "a.sql", "selector": "5"},
        {"kind": "class", "label": "Order", "role": "entity",
         "definition": None, "standing": "candidate",
         "source": "a.sql", "selector": "12"},
    ], [{"term": "active", "holder": "A", "definition": "new"}])

    result = compare(base, current, "run-1", "run-2")
    s = result["summary"]
    assert s["added"] == 1 and result["added"][0]["label"] == "Order"
    assert s["removed"] == 1 and result["removed"][0]["label"] == "Legacy"
    assert s["renamed"] == 1 and result["renamed"][0]["to"] == "Customer.customer_id"
    assert s["retyped"] == 1 and result["retyped"][0]["to"] == "reference"
    assert s["standing_changed"] == 1
    assert s["definitions_added"] == 1 and s["definitions_removed"] == 1
    assert result["drift"] and result["breaking"]


def test_report_files(tmp_path):
    base = _reg([])
    current = _reg([{"kind": "class", "label": "New", "role": "entity",
                     "definition": None, "standing": "candidate",
                     "source": "x.sql", "selector": "1"}])
    result = compare(base, current)
    md, js = write_report(result, tmp_path / "out")
    assert md.exists() and js.exists()
    assert "Added" in md.read_text(encoding="utf-8")
    assert json.loads(js.read_text(encoding="utf-8"))["summary"]["added"] == 1


def test_cli_exit_codes(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    (a / "register.json").write_text(json.dumps(_reg([])), encoding="utf-8")
    (b / "register.json").write_text(json.dumps(_reg([
        {"kind": "class", "label": "X", "role": "entity", "definition": None,
         "standing": "candidate", "source": "x", "selector": "1"}])),
        encoding="utf-8")
    assert main(["diff", str(a), str(b), "--out", str(tmp_path / "o"),
                 "--fail-on", "drift"]) == 2
    assert main(["ci", "--baseline", str(a), "--current", str(b),
                 "--out", str(tmp_path / "o")]) == 2
    assert main(["diff", str(a), str(b), "--out", str(tmp_path / "o"),
                 "--fail-on", "none"]) == 0


def test_each_run_is_kept(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    run_discover(store, str(tmp_path / "out"))
    store.close()
    runs = list((tmp_path / "out" / "runs").iterdir())
    dirs = [r for r in runs if r.is_dir()]
    assert len(dirs) == 2
    latest = json.loads((tmp_path / "out" / "runs" / "latest.json").read_text())
    assert (Path(latest["path"]) / "register.json").exists()


def test_load_register_accepts_directory(tmp_path):
    (tmp_path / "register.json").write_text(json.dumps(_reg([])), encoding="utf-8")
    assert load_register(tmp_path)["candidates"] == []


def test_reingest_supersedes_the_changed_file(tmp_path):
    corpus = tmp_path / "corpus"
    import shutil
    shutil.copytree(CORPUS, corpus)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    first = store.conn.execute("SELECT COUNT(*) FROM source_table").fetchone()[0]

    schema = corpus / "acme_schema.sql"
    schema.write_text(schema.read_text(encoding="utf-8") + """
CREATE TABLE warehouse (
    warehouse_id INTEGER PRIMARY KEY,
    warehouse_name VARCHAR(80) NOT NULL
);
""", encoding="utf-8")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    second = store.conn.execute("SELECT COUNT(*) FROM source_table").fetchone()[0]
    stale = store.conn.execute(
        "SELECT COUNT(*) FROM source WHERE status='stale'").fetchone()[0]
    assert second == first + 1              # one new table, not duplicates
    assert stale == 1
    store.close()
