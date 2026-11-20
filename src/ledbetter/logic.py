"""Logical checks over the exported ontology.

The other checks in this product are heuristics: patterns, counts, naming. These
are not. Two concrete contradiction classes are detected over the OWL the
workbench actually exports:

1. **Class-level**: a class that is a subclass of another class it is declared
   disjoint with. `A ⊑ B` and `disjoint(A,B)` entail `A ⊑ owl:Nothing`.
2. **Individual-level**: an individual forced into two disjoint classes, which
   OWL-RL materializes as `rdf:type owl:Nothing`.

This is a targeted consistency check, not a complete description-logic reasoner.
Saying which it is matters more than how it sounds.
"""
from __future__ import annotations

from collections import defaultdict

from .store import Store


def _closure(graph, namespace) -> dict:
    parents: dict = defaultdict(set)
    for child, parent in graph.subject_objects(namespace):
        parents[child].add(parent)
    # transitive closure, cycle-safe
    result: dict = {}
    for start in parents:
        seen, stack = set(), list(parents[start])
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            stack.extend(parents.get(node, ()))
        result[start] = seen
    return result


def inconsistencies(store: Store, limit: int = 25) -> list[dict]:
    """Contradictions in the exported axioms, found by structure and closure."""
    try:
        import rdflib

        from .exporters import _owl_graph
    except Exception:  # noqa: BLE001 - reasoning is optional at runtime
        return []

    try:
        graph, _count = _owl_graph(store, accepted=False)
    except Exception as exc:  # noqa: BLE001
        return [{"kind": "reasoner_unavailable", "severity": "low",
                 "subject": "OWL export", "detail": str(exc)[:160],
                 "evidence": ""}]
    if len(graph) == 0:
        return []

    findings: list[dict] = []
    ancestors = _closure(graph, rdflib.RDFS.subClassOf)

    def short(node) -> str:
        return str(node).rsplit("#", 1)[-1]

    # 1. A subclass of a class it is disjoint with.
    seen_pairs = set()
    for left, right in graph.subject_objects(rdflib.OWL.disjointWith):
        for child, parent in ((left, right), (right, left)):
            if parent in ancestors.get(child, set()):
                key = (short(child), short(parent))
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                findings.append({
                    "kind": "unsatisfiable", "severity": "high",
                    "subject": short(child),
                    "detail": (f"{short(child)} is a subclass of {short(parent)}, "
                               "and the two are declared disjoint. Together those "
                               "axioms make it unsatisfiable (owl:Nothing)."),
                    "evidence": "subclass closure over the exported axioms",
                })

    # 2. Individuals forced into two disjoint classes (OWL-RL materializes this).
    try:
        from owlrl import DeductiveClosure, OWLRL_Semantics
        DeductiveClosure(OWLRL_Semantics).expand(graph)
        for node in list(graph.subjects(rdflib.RDF.type, rdflib.OWL.Nothing)):
            findings.append({
                "kind": "unsatisfiable", "severity": "high",
                "subject": short(node),
                "detail": ("an individual is typed into two disjoint classes; "
                           "the data contradicts the model."),
                "evidence": "OWL-RL closure over the exported candidate module",
            })
    except Exception:  # noqa: BLE001 - the structural check above still stands
        pass

    unique, seen = [], set()
    for finding in findings:
        key = (finding["kind"], finding["subject"])
        if key not in seen:
            seen.add(key)
            unique.append(finding)
    return unique[:limit]
