"""Small RDF helpers shared by the exporters and the guardrails compiler."""
from __future__ import annotations

from rdflib import BNode, Graph, Literal, RDF


def rdf_list(graph: Graph, items: list[Literal]) -> BNode | None:
    """Build an RDF collection (rdf:first / rdf:rest / rdf:nil) and return its
    head node. `sh:in` requires exactly this shape; emitting one triple per
    value produces an invalid shape that a conforming validator rejects."""
    if not items:
        return None
    nodes = [BNode() for _ in items]
    for index, node in enumerate(nodes):
        graph.add((node, RDF.first, items[index]))
        following = nodes[index + 1] if index + 1 < len(nodes) else RDF.nil
        graph.add((node, RDF.rest, following))
    return nodes[0]
