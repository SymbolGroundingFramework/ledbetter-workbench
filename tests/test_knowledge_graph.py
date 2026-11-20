"""Knowledge-graph behaviour: real edges, coherent fixtures, graph exports."""
from __future__ import annotations

import csv
from pathlib import Path

import rdflib

from ledbetter import instances as inst
from ledbetter import reasoning
from ledbetter.exporters import run_export
from ledbetter.pipeline import run_ingest
from ledbetter.store import Store


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _graph_corpus(tmp_path: Path) -> Path:
    corpus = tmp_path / "corpus"
    _write_csv(corpus / "samples" / "customer_sample.csv",
               ["cust_id", "cust_nm"],
               [{"cust_id": str(i), "cust_nm": f"Customer {i}"} for i in range(1, 11)])
    _write_csv(corpus / "samples" / "order_sample.csv",
               ["order_id", "customer_id", "amount"],
               [{"order_id": str(i), "customer_id": str((i % 10) + 1),
                 "amount": "10.00"} for i in range(1, 21)])
    return corpus


def test_edges_never_dangle(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_graph_corpus(tmp_path)))
    inst.populate(store, max_sources=8)
    stats = inst.link_instances(store)
    assert stats["edges"] > 0, "coherent samples must produce edges"
    dangling = store.conn.execute(
        """SELECT COUNT(*) FROM instance_edge e
           WHERE e.subject_id NOT IN (SELECT instance_id FROM instance)
              OR e.object_id  NOT IN (SELECT instance_id FROM instance)"""
    ).fetchone()[0]
    assert dangling == 0, "an edge must never point at a missing instance"
    store.close()


def test_relinking_is_idempotent(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_graph_corpus(tmp_path)))
    inst.populate(store, max_sources=8)
    first = inst.link_instances(store)["edges"]
    second = inst.link_instances(store)["edges"]
    assert first == second, "edges are derived data: rebuilding must not accumulate"
    store.close()


def test_graph_exports_carry_individual_edges(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_graph_corpus(tmp_path)))
    inst.populate(store, max_sources=8)
    inst.link_instances(store)
    run_export(store, tmp_path / "dist", formats=["owl", "cypher"])

    graph = rdflib.Graph()
    graph.parse(str(tmp_path / "dist" / "ontology-candidate.ttl"), format="turtle")
    individuals = set(graph.subjects(rdflib.RDF.type, rdflib.OWL.NamedIndividual))
    assert individuals
    edges = [(s, p, o) for s, p, o in graph.triples((None, None, None))
             if s in individuals and o in individuals]
    assert edges, "the OWL export must assert relationships between individuals"

    cypher = (tmp_path / "dist" / "graph.cypher").read_text(encoding="utf-8")
    assert "MERGE (n:Individual" in cypher
    assert "MERGE (a)-[:" in cypher
    store.close()


def test_reasoning_graph_can_traverse_instances(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_graph_corpus(tmp_path)))
    inst.populate(store, max_sources=8)
    inst.link_instances(store)
    graph = reasoning.build_graph(store)
    instance_edges = [1 for _, p, _ in graph.triples((None, None, None))
                      if "pred/" in str(p)]
    assert instance_edges, "queries must be able to follow instance relationships"
    store.close()


def test_demo_sample_fixtures_are_coherent():
    """The shipped samples must reference each other's keys, or the demo graph
    is seven accidental edges."""
    base = Path("demo_corpus/complex/samples")
    if not base.is_dir():
        import pytest
        pytest.skip("demo corpus not present")

    def ids(name: str, column: str) -> set[str]:
        with (base / name).open(newline="", encoding="utf-8") as fh:
            return {row[column] for row in csv.DictReader(fh)}

    checks = [
        ("order_sample.csv", "customer_id", "customer_sample.csv", "cust_id"),
        ("inventory_sample.csv", "product_id", "product_sample.csv", "product_id"),
        ("inventory_sample.csv", "warehouse_id", "warehouse_sample.csv",
         "warehouse_id"),
    ]
    for child, column, parent, parent_column in checks:
        missing = ids(child, column) - ids(parent, parent_column)
        assert not missing, f"{child}.{column} references {missing} unknown rows"
