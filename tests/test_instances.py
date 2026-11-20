"""Instances: observed members of a concept from sample CSVs."""
from __future__ import annotations

from ledbetter import instances as inst
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    csv = tmp_path / "customer_sample.csv"
    csv.write_text(
        "cust_id,cust_nm,email\n"
        "1,Pinnacle Logistics,pinnacle@example.com\n"
        "2,Crescent Industries,crescent@example.com\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    store.conn.execute(
        """INSERT INTO source (source_id, kind, uri, display_name, sha256,
                              byte_size, captured_at, status)
           VALUES ('s1','other',?, 'samples/customer_sample.csv','x',10,'t','parsed')""",
        (str(csv),))
    store.conn.commit()
    return store


def test_populate_creates_instances(tmp_path):
    store = _store(tmp_path)
    result = inst.populate(store)
    assert result["instances"] == 2
    items = inst.instances(store, "customer")
    labels = {i["label"] for i in items}
    assert "Pinnacle Logistics" in labels
    assert all(i["concept"] == "customer" for i in items)
    assert all(i["source"] == "samples/customer_sample.csv" for i in items)
    # idempotent
    assert inst.populate(store)["instances"] == 0
    store.close()


def test_concepts_with_counts(tmp_path):
    store = _store(tmp_path)
    inst.populate(store)
    counts = {c["concept"]: c["n"] for c in inst.concepts_with_counts(store)}
    assert counts.get("customer") == 2
    store.close()
