"""Code systems: register, load values, anchor a column, look up."""
from __future__ import annotations

from ledbetter import codesystems
from ledbetter.store import Store


def test_register_load_anchor_lookup(tmp_path):
    store = Store(tmp_path / "studio.db")
    sid = codesystems.register_system(store, "CPT", "2024")
    csv = tmp_path / "cpt.csv"
    csv.write_text("code,label\n99213,Office outpatient visit\n71046,Chest X-ray\n",
                   encoding="utf-8")
    n = codesystems.load_values(store, sid, csv)
    assert n == 2
    codesystems.anchor_column(store, sid, "claim_line", "procedure_code")
    systems = codesystems.systems(store)
    assert systems[0]["name"] == "CPT"
    assert systems[0]["value_count"] == 2
    assert systems[0]["anchor_count"] == 1
    anchors = codesystems.anchors(store)
    assert anchors[0]["table_name"] == "claim_line"
    assert anchors[0]["system"] == "CPT"
    found = codesystems.lookup(store, sid, "99213")
    assert found["label"] == "Office outpatient visit"
    store.close()
