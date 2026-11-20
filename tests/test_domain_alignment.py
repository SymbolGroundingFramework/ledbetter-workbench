"""Same-domain cross-unit alignment for a conglomerate."""
from __future__ import annotations

from pathlib import Path

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store
from ledbetter.systems import domain_detail, domain_summary, same_domain_links


def _corpus(tmp_path: Path) -> Path:
    root = tmp_path / "corpus"
    for unit in ("alpha", "beta"):
        hr = root / "systems" / unit / "departments" / "hr"
        hr.mkdir(parents=True)
        (hr / "schema.sql").write_text(
            "-- A customer is the party that buys.\n"
            "CREATE TABLE customer (id INTEGER, name TEXT);\n",
            encoding="utf-8")
        sales = root / "systems" / unit / "departments" / "sales"
        sales.mkdir(parents=True)
        (sales / "schema.sql").write_text(
            "CREATE TABLE lead (id INTEGER);\n", encoding="utf-8")
    return root


def test_same_domain_links_cross_units_not_departments(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))

    links = same_domain_links(store)
    assert links, "customer in alpha/hr and beta/hr should link"
    assert any(link["department_a"].lower() == "hr" for link in links)
    for link in links:
        assert link["department_a"].lower() == link["department_b"].lower()
        assert link["system_a"] != link["system_b"]

    summary = {row["name"].lower(): row for row in domain_summary(store)}
    assert summary["hr"]["systems"] == 2
    assert summary["hr"]["cross_unit_links"] >= 1

    detail = domain_detail(store, "HR")
    assert set(detail["systems"]) == {"alpha", "beta"}
    assert detail["links"]
    store.close()


def test_per_domain_documents_are_written(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    docs = sorted((tmp_path / "out" / "domains").glob("*.md"))
    assert docs, "one document per domain"
    text = "".join(path.read_text(encoding="utf-8") for path in docs)
    assert "Same-domain matches across units" in text
    assert "alpha" in text and "beta" in text
    store.close()
