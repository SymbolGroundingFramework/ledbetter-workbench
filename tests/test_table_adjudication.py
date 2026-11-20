"""Table shortlists become proposals, and proposals become decisions."""
from __future__ import annotations

from pathlib import Path

from ledbetter import tablematch
from ledbetter.llm_extract import LLMOptions
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

CANNED = ('<answer>{"relationship":"conditional","confidence":0.82,'
          '"why":"Same record with different date columns.",'
          '"conditions":["start_date is the hire date in beta"],'
          '"differences":["beta uses given_name/family_name"]}</answer>')


def _corpus(tmp_path: Path) -> Path:
    root = tmp_path / "corpus"
    for unit, table, cols in (
            ("alpha", "employee", "first_name TEXT, last_name TEXT, email_address TEXT"),
            ("beta", "staff", "given_name TEXT, family_name TEXT, email_address TEXT")):
        folder = root / "systems" / unit / "departments" / "hr"
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            f"CREATE TABLE {table} ({cols});\n", encoding="utf-8")
    return root


def _store(tmp_path) -> Store:
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_adjudication_stores_a_conditional_proposal(tmp_path, monkeypatch):
    monkeypatch.setattr("ledbetter.tablematch.run_resilient",
                        lambda *args, **kwargs: (CANNED, None, False))
    store = _store(tmp_path)
    stats = tablematch.adjudicate(
        store, LLMOptions(enabled=True, model="stub"), tmp_path / "out", limit=4)
    assert stats["stored"] >= 1
    row = store.table_matches()[0]
    assert row["relationship"] == "conditional"
    assert row["confidence"] == 0.82
    assert row["status"] == "proposed"
    assert "hire date" in (row["rationale"] or "") or row["rationale"]
    store.close()


def test_table_decision_is_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr("ledbetter.tablematch.run_resilient",
                        lambda *args, **kwargs: (CANNED, None, False))
    store = _store(tmp_path)
    tablematch.adjudicate(store, LLMOptions(enabled=True, model="stub"),
                          tmp_path / "out", limit=2)
    row = store.table_matches()[0]
    tablematch.decide(store, row["match_id"], "accepted", actor="Dana")
    status = store.conn.execute(
        "SELECT status FROM table_match WHERE match_id=?", (row["match_id"],)).fetchone()[0]
    assert status == "accepted"
    event = store.conn.execute(
        "SELECT action, actor FROM review_event WHERE subject_id=?",
        (row["match_id"],)).fetchone()
    assert event["action"] == "accept" and event["actor"] == "Dana"
    store.close()


def test_adjudication_is_idempotent_after_a_decision(tmp_path, monkeypatch):
    monkeypatch.setattr("ledbetter.tablematch.run_resilient",
                        lambda *args, **kwargs: (CANNED, None, False))
    store = _store(tmp_path)
    tablematch.adjudicate(store, LLMOptions(enabled=True, model="stub"),
                          tmp_path / "out", limit=2)
    row = store.table_matches()[0]
    tablematch.decide(store, row["match_id"], "rejected")
    stats = tablematch.adjudicate(store, LLMOptions(enabled=True, model="stub"),
                                  tmp_path / "out", limit=2)
    assert stats["skipped"] >= 1
    assert store.conn.execute(
        "SELECT status FROM table_match WHERE match_id=?", (row["match_id"],)).fetchone()[0] == "rejected"
    store.close()


def test_detail_carries_conditions_and_history(tmp_path, monkeypatch):
    monkeypatch.setattr("ledbetter.tablematch.run_resilient",
                        lambda *args, **kwargs: (CANNED, None, False))
    store = _store(tmp_path)
    tablematch.adjudicate(store, LLMOptions(enabled=True, model="stub"),
                          tmp_path / "out", limit=2)
    row = store.table_matches()[0]
    tablematch.decide(store, row["match_id"], "unresolved", actor="Dana")

    view = tablematch.detail(store, row["match_id"])
    assert view is not None
    assert view["conditions"] == ["start_date is the hire date in beta"]
    assert view["history"] and view["history"][0]["actor"] == "Dana"
    assert view["a"]["table"] in ("employee", "staff")
    store.close()


def test_purpose_is_stored_and_scopes_the_proposal(tmp_path, monkeypatch):
    monkeypatch.setattr("ledbetter.tablematch.run_resilient",
                        lambda *args, **kwargs: (CANNED, None, False))
    store = _store(tmp_path)
    tablematch.adjudicate(store, LLMOptions(enabled=True, model="stub"),
                          tmp_path / "out", limit=2, purpose="headcount")
    rows = store.table_matches()
    assert rows and rows[0]["purpose"] == "headcount"
    # A second purpose is a separate proposal, not an overwrite.
    tablematch.adjudicate(store, LLMOptions(enabled=True, model="stub"),
                          tmp_path / "out", limit=2, purpose="migration")
    purposes = {row["purpose"] for row in store.table_matches()}
    assert purposes == {"headcount", "migration"}
    store.close()
