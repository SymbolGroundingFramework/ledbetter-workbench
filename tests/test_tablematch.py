"""Table summaries, hybrid retrieval, and column-set comparison."""
from __future__ import annotations

from pathlib import Path

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store
from ledbetter.tablematch import compare_columns, load_tables, retrieve, suggest


def _corpus(tmp_path: Path) -> Path:
    root = tmp_path / "corpus"
    alpha = root / "systems" / "alpha" / "departments" / "hr"
    beta = root / "systems" / "beta" / "departments" / "hr"
    finance = root / "systems" / "beta" / "departments" / "finance"
    for folder in (alpha, beta, finance):
        folder.mkdir(parents=True)
    (alpha / "schema.sql").write_text(
        "-- Employee record.\nCREATE TABLE employee (\n"
        "  employee_id INTEGER PRIMARY KEY,\n  first_name TEXT,\n"
        "  last_name TEXT,\n  email_address TEXT,\n  hire_date TEXT\n);\n",
        encoding="utf-8")
    (beta / "schema.sql").write_text(
        "-- Staff record.\nCREATE TABLE staff (\n"
        "  staff_id INTEGER PRIMARY KEY,\n  given_name TEXT,\n"
        "  family_name TEXT,\n  email_address TEXT,\n  start_date TEXT\n);\n",
        encoding="utf-8")
    (finance / "schema.sql").write_text(
        "-- Invoice record.\nCREATE TABLE invoice (\n"
        "  invoice_id INTEGER PRIMARY KEY,\n  amount REAL,\n  due_date TEXT\n);\n",
        encoding="utf-8")
    return root


def _tables(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    tables = load_tables(store)
    store.close()
    return tables


def test_summaries_carry_unit_domain_and_columns(tmp_path):
    tables = _tables(tmp_path)
    employee = next(t for t in tables if t.name == "employee")
    assert employee.unit == "alpha"
    assert employee.department == "hr"
    assert "email_address" in employee.columns
    assert employee.primary_key == ("employee_id",)


def test_retrieval_finds_same_domain_table_with_different_name(tmp_path):
    tables = _tables(tmp_path)
    employee = next(t for t in tables if t.name == "employee")
    ranked = retrieve(tables, employee, limit=3)
    assert ranked, "expected a same-domain candidate"
    assert ranked[0]["table"]["table"] == "staff"
    assert ranked[0]["table"]["unit"] == "beta"


def test_retrieval_never_crosses_domains(tmp_path):
    tables = _tables(tmp_path)
    employee = next(t for t in tables if t.name == "employee")
    names = {row["table"]["table"] for row in retrieve(tables, employee, limit=10)}
    assert "invoice" not in names


def test_column_comparison_reports_matches_and_gaps(tmp_path):
    tables = _tables(tmp_path)
    employee = next(t for t in tables if t.name == "employee")
    staff = next(t for t in tables if t.name == "staff")
    result = compare_columns(employee, staff)
    pairs = {(m["source_column"], m["target_column"]) for m in result["matched"]}
    assert ("email_address", "email_address") in pairs
    assert result["coverage"] > 0
    assert "first_name" in result["unmatched_source"]
    assert result["relationship"] in ("partial", "overlapping", "same_entity")


def test_suggestions_pair_same_domain_tables(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    pairs = suggest(store)
    assert pairs
    names = {(p["a"]["table"], p["b"]["table"]) for p in pairs}
    assert ("employee", "staff") in names or ("staff", "employee") in names
    store.close()


def test_rollup_table_matches_through_domain_intersection(tmp_path):
    root = tmp_path / "corpus"
    layout = {
        ("group", "reporting", "order_summary",
         "customer_email TEXT, supplier_email TEXT"),
        ("alpha", "sales", "customer", "customer_id INTEGER, customer_email TEXT"),
        ("beta", "hr", "employee", "employee_id INTEGER, email_address TEXT"),
    }
    for unit, dept, table, cols in layout:
        folder = root / "systems" / unit / "departments" / dept
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            f"CREATE TABLE {table} ({cols});\n", encoding="utf-8")

    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    ids = {(r["system"], r["display_name"].split("\\")[-1]): r["source_id"]
           for r in store.conn.execute("SELECT source_id, display_name, system FROM source")}
    store.set_table_domains(ids[("group", "schema.sql")], "order_summary",
                            [{"name": "Customer", "confidence": 0.8},
                             {"name": "Supplier", "confidence": 0.7}], "test")
    store.set_table_domains(ids[("alpha", "schema.sql")], "customer",
                            [{"name": "Customer", "confidence": 0.9}], "test")
    store.set_table_domains(ids[("beta", "schema.sql")], "employee",
                            [{"name": "Employee", "confidence": 0.9}], "test")

    tables = load_tables(store)
    rollup = next(t for t in tables if t.name == "order_summary")
    ranked = retrieve(tables, rollup, limit=5)
    names = {row["table"]["table"] for row in ranked}
    assert "customer" in names
    assert "employee" not in names
    store.close()


def test_suggestions_carry_org_relationship(tmp_path):
    from ledbetter import org

    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    org.ensure_units(store)
    store.conn.execute(
        """INSERT OR IGNORE INTO org_unit (unit_id, name, kind, created_at)
           VALUES ('group','group','group','2026-11-12')""")
    store.conn.commit()
    org.set_parent(store, "alpha", "group")
    org.set_parent(store, "beta", "group")
    pair = suggest(store)[0]
    assert pair["relationship"] == "sibling"
    store.close()


def test_prompt_states_the_org_relationship():
    from ledbetter.tablematch import _judge_prompt

    pair = {"a": {"unit": "alpha", "department": "hr", "table": "employee",
                  "columns": ["id"], "comment": ""},
            "b": {"unit": "beta", "department": "hr", "table": "staff",
                  "columns": ["id"], "comment": ""},
            "columns": {"matched": [], "unmatched_source": [], "unmatched_target": []},
            "relationship": "sibling"}
    prompt = _judge_prompt(pair, "headcount")
    assert "<org_relationship>sibling</org_relationship>" in prompt
