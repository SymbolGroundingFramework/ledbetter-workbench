"""Tabular profiling: keys, nulls, distincts, value sets, candidates."""
from __future__ import annotations

import sqlite3

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.profile import add_profile_candidates, profile_database
from ledbetter.store import Store


def _db(tmp_path):
    path = tmp_path / "data.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE customer (cust_id INTEGER PRIMARY KEY, cust_nm TEXT, status TEXT)")
    con.executemany("INSERT INTO customer VALUES (?,?,?)",
                    [(i, f"Customer {i}", "active" if i % 2 else "churned") for i in range(1, 101)])
    con.commit()
    con.close()
    return path


def test_profile_derives_key_and_value_set(tmp_path):
    store = Store(tmp_path / "studio.db")
    result = profile_database(store, _db(tmp_path), tmp_path / "out")
    assert result["tables"] == 1
    assert result["columns"] == 3
    rows = {r["column_name"]: r for r in store.profiles()}
    assert rows["cust_id"]["distinct_count"] == 100
    assert rows["cust_id"]["candidate_key"] == 1
    assert rows["status"]["candidate_key"] == 0
    assert "active" in rows["status"]["value_set"]

    added = add_profile_candidates(store, result["source_id"])
    assert added["keys"] >= 1
    assert added["value_sets"] >= 1
    labels = {r["label"] for r in store.candidates()}
    assert "Customer data key (cust_id)" in labels
    assert "Customer.status values" in labels
    store.close()


def test_profile_source_is_skipped_by_discover(tmp_path):
    path = _db(tmp_path)
    store = Store(tmp_path / "studio.db")
    profile_database(store, path, tmp_path / "out")
    run_discover(store, str(tmp_path / "out"))
    status = store.conn.execute(
        "SELECT status FROM source WHERE kind='database'").fetchone()[0]
    assert status == "parsed"
    store.close()
