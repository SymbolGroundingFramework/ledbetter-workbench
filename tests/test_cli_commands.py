"""The CLI is the primary interface, so it gets driven like one.

Each command runs in-process against a temporary store; exit codes and output
are asserted the way a script would see them.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from ledbetter import cli
from ledbetter import settings as app_settings
from ledbetter.store import Store


@pytest.fixture()
def workspace(tmp_path):
    corpus = tmp_path / "corpus"
    (corpus / "schema").mkdir(parents=True)
    (corpus / "schema" / "shop.sql").write_text(
        "CREATE TABLE customer (\n"
        "  customer_id INTEGER PRIMARY KEY,\n"
        "  customer_name TEXT NOT NULL,\n"
        "  status_cd TEXT CHECK (status_cd IN ('active', 'churned'))\n"
        ");\n"
        "CREATE TABLE sales_order (\n"
        "  order_id INTEGER PRIMARY KEY,\n"
        "  customer_id INTEGER NOT NULL REFERENCES customer(customer_id),\n"
        "  amount NUMERIC CHECK (amount > 0)\n"
        ");\n", encoding="utf-8")
    (corpus / "documents").mkdir()
    (corpus / "documents" / "glossary.md").write_text(
        "A customer is a party that buys goods or services.\n"
        "Customer: the party that buys goods.\n", encoding="utf-8")
    db = tmp_path / "studio.db"
    # deterministic runs only: no model calls from a test
    app_settings.save(db, {"llm_enabled": False})
    return {"db": db, "corpus": corpus, "out": tmp_path / "out",
            "dist": tmp_path / "dist", "tmp": tmp_path}


def run(capsys, *args):
    code = cli.main([str(a) for a in args])
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def test_cli_happy_path(workspace, capsys):
    w = workspace
    db = w["db"]
    assert run(capsys, "--db", db, "init")[0] == 0
    code, out = run(capsys, "--db", db, "ingest", w["corpus"])
    assert code == 0 and "registered" in out.lower()

    code, out = run(capsys, "--db", db, "discover", "--out", w["out"], "--no-llm")
    assert code == 0, out
    assert "tables" in out.lower()

    code, out = run(capsys, "--db", db, "promote")
    assert code == 0, out
    assert "concept" in out.lower()

    # promotion is what makes the ontology visible to the other commands
    store = Store(db)
    assert store.conn.execute("SELECT COUNT(*) FROM concept").fetchone()[0] >= 2
    assert store.conn.execute("SELECT COUNT(*) FROM predicate").fetchone()[0] >= 1
    store.close()

    assert run(capsys, "--db", db, "report", "--out", w["out"])[0] == 0
    assert run(capsys, "--db", db, "domains")[0] == 0
    assert run(capsys, "--db", db, "conflicts")[0] == 0
    assert run(capsys, "--db", db, "export", "--out", w["dist"])[0] == 0
    assert (w["dist"] / "skos.ttl").exists()
    assert (w["dist"] / "dataset.ttl").exists()

    code, _ = run(capsys, "--db", db, "validate", "--shapes",
                  w["dist"] / "shapes.ttl", "--data",
                  w["dist"] / "ontology-candidate.ttl")
    assert code in (0, 3), "validate reports 3 on a conformance failure, never a crash"


def test_cli_promote_is_idempotent(workspace, capsys):
    w = workspace
    db = w["db"]
    run(capsys, "--db", db, "init")
    run(capsys, "--db", db, "ingest", w["corpus"])
    run(capsys, "--db", db, "discover", "--out", w["out"], "--no-llm")
    first = json.loads(run(capsys, "--db", db, "promote", "--json")[1])
    second = json.loads(run(capsys, "--db", db, "promote", "--json")[1])
    assert second == {"concepts": 0, "predicates": 0, "rules": 0}, second
    assert first["concepts"] >= 1


def test_cli_model_status_reports_unconfigured(workspace, capsys, monkeypatch):
    w = workspace
    for name in ("OPENROUTER_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(app_settings, "_registry_env", lambda: None)
    monkeypatch.setattr(app_settings, "_mercury_registry", lambda: None)
    run(capsys, "--db", w["db"], "init")
    code, out = run(capsys, "--db", w["db"], "model", "status")
    assert code == 1, "unconfigured must be a non-zero status"
    assert "no" in out.lower()


def test_cli_user_add_requires_a_password(workspace, capsys):
    w = workspace
    run(capsys, "--db", w["db"], "init")
    code, out = run(capsys, "--db", w["db"], "user", "add", "Dana",
                    "--role", "reviewer")
    assert code != 0
    assert "password" in out.lower()
    code, out = run(capsys, "--db", w["db"], "user", "add", "Dana",
                    "--role", "reviewer", "--password", "correct-horse")
    assert code == 0, out
    assert run(capsys, "--db", w["db"], "user", "list")[0] == 0


def test_cli_read_only_commands_run_on_an_empty_store(workspace, capsys):
    w = workspace
    run(capsys, "--db", w["db"], "init")
    for command in ("systems", "similar", "domains", "conflicts"):
        code, out = run(capsys, "--db", w["db"], command)
        assert code == 0, f"{command}: {out}"


def test_cli_instances_builds_the_graph(tmp_path, capsys):
    """The ABox must be reachable from the CLI, not only the UI: the documentation
    tells a user to run this before exporting."""
    corpus = tmp_path / "corpus"
    (corpus / "samples").mkdir(parents=True)
    (corpus / "samples" / "customer_sample.csv").write_text(
        "cust_id,cust_nm\n1,Acme\n2,Beta\n", encoding="utf-8")
    (corpus / "samples" / "order_sample.csv").write_text(
        "order_id,customer_id,amount\n1,1,10\n2,2,20\n3,1,30\n", encoding="utf-8")
    db = tmp_path / "studio.db"
    run(capsys, "--db", db, "init")
    run(capsys, "--db", db, "ingest", corpus)
    code, out = run(capsys, "--db", db, "instances")
    assert code == 0, out
    assert "instance" in out.lower()
    from ledbetter import instances as inst
    store = Store(db)
    assert inst.count(store) >= 5
    assert inst.edge_count(store) >= 3
    store.close()
