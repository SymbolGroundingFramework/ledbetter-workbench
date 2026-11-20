"""Sister systems and departments are namespaced, never merged."""
from __future__ import annotations

from pathlib import Path

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store
from ledbetter.systems import (decide, links, matrix, overview, propose_links,
                              write_report)


def test_sister_systems_are_not_merged(tmp_path):
    corpus = tmp_path / "group"
    for name, cols in (("acme", "cust_id INTEGER PRIMARY KEY, cust_nm VARCHAR(80)"),
                       ("beta", "customer_id INTEGER PRIMARY KEY, customer_name VARCHAR(80)")):
        folder = corpus / "systems" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "schema.sql").write_text(
            f"CREATE TABLE customer ({cols});\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))

    systems = overview(store)
    assert {"acme", "beta"} <= set(systems)
    classes = {r["system"]: r for r in store.conn.execute(
        "SELECT system, label FROM type_candidate WHERE kind='class'")}
    assert set(classes) == {"acme", "beta"}
    assert classes["acme"]["label"] == classes["beta"]["label"] == "Customer"

    proposed = propose_links(store, threshold=0.65)
    assert proposed >= 1
    rows = links(store)
    assert any(r["method"] == "exact_label" and r["relation"] == "closeMatch"
               for r in rows)
    path = write_report(store, tmp_path / "out")
    assert path.is_file() and "acme" in path.read_text(encoding="utf-8")
    store.close()


def test_scope_manifest_overrides_folder_name(tmp_path):
    unit = tmp_path / "group" / "systems" / "bw"
    unit.mkdir(parents=True)
    (unit / "scope.yaml").write_text(
        "kind: business_unit\nname: Boreworks\nsystem: boreworks\n", encoding="utf-8")
    (unit / "schema.sql").write_text(
        "CREATE TABLE project (project_id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    dept = unit / "departments" / "est"
    dept.mkdir(parents=True)
    (dept / "scope.yaml").write_text(
        "kind: department\nname: Estimating\nsystem: boreworks\ndepartment: estimating\n",
        encoding="utf-8")
    (dept / "schema.sql").write_text(
        "CREATE TABLE estimate (estimate_id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(tmp_path / "group"))
    rows = {r["display_name"]: (r["system"], r["department"])
            for r in store.conn.execute("SELECT display_name, system, department FROM source")}
    assert rows["systems\\bw\\schema.sql"] == ("boreworks", "")
    assert rows["systems\\bw\\departments\\est\\schema.sql"] == ("boreworks", "estimating")
    store.close()


def test_departments_are_separate_scopes(tmp_path):
    corpus = tmp_path / "group"
    for dept in ("finance", "operations"):
        folder = corpus / "systems" / "acme" / "departments" / dept
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "schema.sql").write_text(
            "CREATE TABLE customer (cust_id INTEGER PRIMARY KEY, cust_nm VARCHAR(80));\n",
            encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    scopes = overview(store)
    assert {"acme/finance", "acme/operations"} <= set(scopes)
    rows = store.conn.execute(
        "SELECT system, department, label FROM type_candidate WHERE kind='class'").fetchall()
    assert {(r["system"], r["department"]) for r in rows} == {
        ("acme", "finance"), ("acme", "operations")}
    # Same string in two domains is a name collision, not a match.
    assert propose_links(store) == 0
    assert links(store) == []
    store.close()


def test_same_domain_across_units_still_links(tmp_path):
    corpus = tmp_path / "group"
    for unit in ("acme", "beta"):
        hr = corpus / "systems" / unit / "departments" / "hr"
        hr.mkdir(parents=True)
        (hr / "schema.sql").write_text(
            "CREATE TABLE employee (id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    assert propose_links(store) >= 1
    assert all(r["department_a"].lower() == "hr"
               and r["department_b"].lower() == "hr" for r in links(store))
    store.close()


def test_alignment_decision_is_recorded(tmp_path):
    corpus = tmp_path / "group"
    for unit in ("acme", "beta"):
        hr = corpus / "systems" / unit / "departments" / "hr"
        hr.mkdir(parents=True)
        (hr / "schema.sql").write_text(
            "CREATE TABLE employee (id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    link = links(store)[0]

    decide(store, link["link_id"], "accepted", actor="Dana Reviewer")
    row = store.conn.execute(
        "SELECT status FROM system_link WHERE link_id=?", (link["link_id"],)).fetchone()
    assert row["status"] == "accepted"
    event = store.conn.execute(
        "SELECT action, actor FROM review_event WHERE subject_id=?",
        (link["link_id"],)).fetchone()
    assert event["action"] == "accept" and event["actor"] == "Dana Reviewer"
    store.close()


def test_matrix_counts_classes_per_domain_and_unit(tmp_path):
    corpus = tmp_path / "group"
    for unit in ("acme", "beta"):
        hr = corpus / "systems" / unit / "departments" / "hr"
        hr.mkdir(parents=True)
        (hr / "schema.sql").write_text(
            "CREATE TABLE employee (id INTEGER);\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    grid = matrix(store)
    assert set(grid["units"]) == {"acme", "beta"}
    assert "hr" in grid["domains"]
    assert grid["cells"]["hr"]["acme"] == 1
    assert grid["links"].get("hr", 0) >= 1
    store.close()
