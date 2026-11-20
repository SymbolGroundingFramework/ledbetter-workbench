"""Query and reasoning surface over the ontology.

Builds an in-memory RDF graph from the governed registry (concepts, predicates,
rules, instances) plus reference vocabulary, then answers SPARQL queries and
competency questions against it. Read-only; derived facts are labeled as such.
"""
from __future__ import annotations

import re

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS, SKOS

from . import instances as inst
from .iris import BASE, class_iri, inst_iri, rel_iri
from .ontology import _resolve_concept, concepts, predicates
from .store import Store

EX = Namespace(BASE)
SCHEMA = Namespace("http://schema.org/")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-") or "x"


def build_graph(store: Store) -> Graph:
    g = Graph()
    g.bind("ex", EX)
    g.bind("skos", SKOS)
    g.bind("schema", SCHEMA)
    g.bind("rdfs", RDFS)

    for c in concepts(store):
        node = class_iri(c["label"])
        g.add((node, RDF.type, SKOS.Concept))
        g.add((node, RDFS.label, Literal(c["label"])))
        if c["definition"]:
            g.add((node, SKOS.definition, Literal(c["definition"])))
        if c["domain"]:
            g.add((node, EX["domain"], Literal(c["domain"])))
        g.add((node, EX["status"], Literal(c["status"])))

    for p in predicates(store):
        pred = rel_iri(p["label"])
        subj = class_iri(_resolve_concept(store, p["subject"]))
        obj = class_iri(_resolve_concept(store, p["object"]))
        g.add((subj, pred, obj))
        g.add((pred, RDFS.label, Literal(p["label"])))

    instance_node = {}
    for i in inst.instances(store, limit=None):
        concept_label = _resolve_concept(store, i["concept"])
        node = inst_iri(concept_label, i["label"])
        instance_node[i["instance_id"]] = node
        g.add((node, RDF.type, class_iri(concept_label)))
        g.add((node, RDFS.label, Literal(i["label"])))
    # relationships between observed individuals: the part that makes it a graph
    for edge in inst.edges(store, limit=100000):
        subject = instance_node.get(edge["subject_id"])
        obj = instance_node.get(edge["object_id"])
        if subject is None or obj is None:
            continue
        g.add((subject, EX[f"pred/{_slug(edge['predicate'])}"], obj))
    return g


def run_query(store: Store, sparql: str) -> dict:
    """Run a SPARQL SELECT over the ontology graph. Read-only."""
    sparql = (sparql or "").strip()
    if not sparql:
        return {"error": "empty query", "rows": [], "columns": []}
    if not re.match(r"(?is)^\s*(PREFIX|SELECT|ASK|CONSTRUCT|DESCRIBE)", sparql):
        return {"error": "read-only: only SPARQL queries (SELECT/ASK) are allowed",
                "rows": [], "columns": []}
    if re.search(r"(?is)\b(INSERT|DELETE|DROP|LOAD|CLEAR|CREATE)\b", sparql):
        return {"error": "read-only: update operations are not allowed",
                "rows": [], "columns": []}
    g = build_graph(store)
    prefixes = (
        "PREFIX ex: <https://ledbetter.local/onto/>\n"
        "PREFIX skos: <http://www.w3.org/2004/02/skos/core#>\n"
        "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
        "PREFIX schema: <http://schema.org/>\n"
        "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>\n")
    try:
        result = g.query(prefixes + sparql)
    except Exception as exc:  # noqa: BLE001
        return {"error": f"query failed: {exc}", "rows": [], "columns": []}
    columns = [str(v) for v in result.vars] if result.vars else []
    rows = [[str(cell) if cell is not None else "" for cell in row]
            for row in result]
    return {"columns": columns, "rows": rows[:200], "count": len(rows),
            "error": None}


SAMPLE_QUERIES = {
    "All concepts": "SELECT ?label WHERE { ?c a skos:Concept ; rdfs:label ?label . } ORDER BY ?label",
    "All predicates": "SELECT ?s ?p ?o WHERE { ?s ?p ?o . FILTER(STRSTARTS(STR(?p), 'https://ledbetter.local/ontology#rel_')) } LIMIT 50",
    "Customer instances": "SELECT ?label WHERE { ?i a <https://ledbetter.local/ontology#Customer> ; rdfs:label ?label . } LIMIT 50",
}


COMPETENCY = [
    {"question": "Which business concepts does the ontology define?",
     "sparql": "SELECT ?label WHERE { ?c a skos:Concept ; rdfs:label ?label . }",
       "expect": "one or more concept labels"},
    {"question": "Which relationships connect concepts?",
     "sparql": "SELECT ?p WHERE { ?s ?p ?o . FILTER(STRSTARTS(STR(?p), 'https://ledbetter.local/ontology#rel_')) }",
       "expect": "one or more predicates"},
    {"question": "Which customers are observed?",
     "sparql": "SELECT ?label WHERE { ?i a <https://ledbetter.local/ontology#Customer> ; rdfs:label ?label . }",
       "expect": "customer instance labels"},
]


def answer_competency(store: Store) -> list[dict]:
    out = []
    for item in COMPETENCY:
        result = run_query(store, item["sparql"])
        answered = bool(result["rows"]) and not result["error"]
        out.append({"question": item["question"], "expect": item["expect"],
                    "answered": answered, "count": result.get("count", 0),
                    "error": result["error"]})
    return out


def derived_facts(store: Store) -> list[dict]:
    """RDFS domain/range inferences, labeled as derived (not stored)."""
    g = build_graph(store)
    derived = []
    # If a predicate is used, its subject/object types are inferred onto instances.
    for p in predicates(store):
        subj = p["subject"]
        obj = p["object"]
        derived.append({
            "fact": f"{subj} {p['label']} {obj}",
            "kind": "declared predicate",
            "derived": False,
        })
        rows = [r for r in inst.instances(store)
                if r["concept"].lower() == subj.lower()]
        for row in rows:
            derived.append({
                "fact": f"{row['label']} is an instance of {subj} "
                        f"(so it can be the subject of '{p['label']}')",
                "kind": "RDFS domain inference",
                "derived": True,
            })
    return derived
