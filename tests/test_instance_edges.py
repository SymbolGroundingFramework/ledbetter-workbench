"""Instance edges: observed links between individuals via shared references."""
from __future__ import annotations

from ledbetter import instances as inst
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    (tmp_path / "customer_sample.csv").write_text(
        "customer_id,customer_name\n1,Acme Corp\n2,Beta LLC\n", encoding="utf-8")
    (tmp_path / "order_sample.csv").write_text(
        "order_id,customer_id,status\n10,1,shipped\n11,2,new\n12,99,cancelled\n",
        encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    for name in ("customer_sample.csv", "order_sample.csv"):
        store.conn.execute(
            """INSERT INTO source (source_id,kind,uri,display_name,sha256,
                                  byte_size,captured_at,status)
               VALUES (?,?,?,?,?,?,?,?)""",
            (f"src-{name}", "other", str(tmp_path / name),
             f"samples/{name}", "x", 10, "t", "parsed"))
    store.conn.commit()
    return store


def test_link_creates_observed_edges(tmp_path):
    store = _store(tmp_path)
    inst.populate(store)
    result = inst.link_instances(store)
    assert result["edges"] == 2  # order 99 has no matching customer
    edges = inst.edges(store)
    pairs = {(e["subject_concept"], e["object_concept"]) for e in edges}
    assert ("order", "customer") in pairs
    labels = {(e["subject_label"], e["object_label"]) for e in edges}
    assert any("Acme" in obj for (_s, obj) in labels)
    # edges are derived data: a rebuild yields the same edges, not more rows
    again = inst.link_instances(store)
    assert again["edges"] == 2
    assert inst.edge_count(store) == 2
    store.close()
