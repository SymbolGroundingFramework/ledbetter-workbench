"""Entity-centric KG architecture projection from the ontology register.

This is a schema/architecture generator. It does not load instances and does
not guess entity identity. Every mapping is marked proposed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml
from rdflib import Graph, Literal, Namespace, RDF, RDFS, OWL, XSD
from rdflib.namespace import SKOS, SH

from .exporters import _relation_parts
from .iris import class_iri, rel_iri
from .store import Store, now

BASE = "https://ledbetter.local/kg/"
EX = Namespace(BASE)
LB = Namespace("https://ledbetter.local/ns/")


def _slug(text: str) -> str:
    value = re.sub(r"[^A-Za-z0-9]+", "_", text or "").strip("_")
    if not value:
        value = "unnamed"
    if value[0].isdigit():
        value = "n_" + value
    return value


def _label(text: str) -> str:
    return _slug(text).upper()


def _match(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def _classes(store: Store) -> list[dict]:
    return [dict(r) for r in store.candidates() if r["kind"] == "class"]


def _relations(store: Store) -> list[dict]:
    return [dict(r) for r in store.candidates() if r["kind"] == "relation"]


def _tables(store: Store) -> list[dict]:
    return [dict(r) for r in store.conn.execute(
        "SELECT table_name, system, department, pk_json FROM source_table "
        "ORDER BY table_name")]


def generate(store: Store, out_dir: str | Path) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    classes = _classes(store)
    relations = _relations(store)
    tables = _tables(store)
    class_by_norm = {_match(c["label"]): c for c in classes}

    # OWL/RDFS schema
    g = Graph()
    g.bind("ex", EX)
    g.bind("lb", LB)
    g.bind("owl", OWL)
    g.bind("rdfs", RDFS)
    g.bind("skos", SKOS)
    for c in classes:
        iri = class_iri(c["label"])
        g.add((iri, RDF.type, OWL.Class))
        g.add((iri, RDFS.label, Literal(c["label"])))
        if c["definition"]:
            g.add((iri, SKOS.definition, Literal(c["definition"])))
    for r in relations:
        parts = _relation_parts(r["label"])
        if not parts:
            continue
        subject, predicate, obj = parts
        prop = rel_iri(predicate)
        g.add((prop, RDF.type, OWL.ObjectProperty))
        g.add((prop, RDFS.label, Literal(predicate)))
        if _match(subject) in class_by_norm:
            g.add((prop, RDFS.domain, class_iri(subject)))
        if _match(obj) in class_by_norm:
            g.add((prop, RDFS.range, class_iri(obj)))
    g.serialize(destination=str(out / "schema.ttl"), format="turtle")

    # SHACL: every class instance must have an id; label if known.
    sh = Graph()
    sh.bind("sh", SH)
    sh.bind("ex", EX)
    sh.bind("xsd", XSD)
    for c in classes:
        shape = EX["shape_" + _slug(c["label"])]
        sh.add((shape, RDF.type, SH.NodeShape))
        sh.add((shape, SH.targetClass, class_iri(c["label"])))
        prop = EX["shape_" + _slug(c["label"]) + "_id"]
        sh.add((shape, SH.property, prop))
        sh.add((prop, SH.path, EX.id))
        sh.add((prop, SH.minCount, Literal(1, datatype=XSD.integer)))
        sh.add((prop, SH.maxCount, Literal(1, datatype=XSD.integer)))
        label_prop = EX["shape_" + _slug(c["label"]) + "_label"]
        sh.add((shape, SH.property, label_prop))
        sh.add((label_prop, SH.path, RDFS.label))
    sh.serialize(destination=str(out / "shapes.ttl"), format="turtle")

    # Neo4j schema and indexes.
    cypher = ["// Ledbetter KG architecture - entity-centric proposal.",
              "// Schema only: no instances are created by this file."]
    indexes = ["// Lookup indexes. Create after constraints."]
    for c in classes:
        label = _label(c["label"])
        key = _slug(c["label"])
        cypher.append(
            f"CREATE CONSTRAINT lb_{key}_id IF NOT EXISTS "
            f"FOR (n:`{label}`) REQUIRE n.id IS UNIQUE;")
        indexes.append(
            f"CREATE INDEX lb_{key}_name IF NOT EXISTS "
            f"FOR (n:`{label}`) ON (n.name);")
    for r in relations:
        parts = _relation_parts(r["label"])
        if parts:
            subject, predicate, obj = parts
            cypher.append(
                f"// (: {subject}) -[:{_label(predicate)}]-> (: {obj})")
    (out / "neo4j-schema.cypher").write_text("\n".join(cypher) + "\n", encoding="utf-8")
    (out / "neo4j-indexes.cypher").write_text("\n".join(indexes) + "\n", encoding="utf-8")

    # Mapping proposal. This is deliberately not an executable loader.
    entities = []
    for t in tables:
        cls = class_by_norm.get(_match(t["table_name"]))
        if not cls:
            continue
        pk = json.loads(t["pk_json"]) if t["pk_json"] else []
        entities.append({
            "class": cls["label"],
            "table": t["table_name"],
            "scope": f"{t['system']}/{t['department']}" if t["department"] else t["system"],
            "id": (pk[0] if pk else "TODO"),
            "status": "proposed",
        })
    rels = []
    for r in relations:
        parts = _relation_parts(r["label"])
        if parts:
            subject, predicate, obj = parts
            rels.append({"type": _label(predicate), "from": subject,
                         "to": obj, "status": "proposed"})
    mapping = {
        "pattern": "entity_centric",
        "targets": ["neo4j", "stardog"],
        "id_pattern": "{scope}:{table}:{pk}",
        "entities": entities,
        "relationships": rels,
        "unmapped": [t["table_name"] for t in tables
                     if _match(t["table_name"]) not in class_by_norm],
    }
    (out / "mapping.yaml").write_text(
        yaml.safe_dump(mapping, sort_keys=False, allow_unicode=True), encoding="utf-8")

    (out / "verify.rq").write_text(
        """# Class population and orphan checks.
SELECT ?class (COUNT(?s) AS ?instances)
WHERE { ?s a ?class }
GROUP BY ?class
ORDER BY DESC(?instances)
""", encoding="utf-8")

    (out / "README.md").write_text(
        f"""# KG architecture

Generated: {now()}
Pattern: **entity-centric** (baseline)

This directory defines a proposed graph schema, constraints, indexes, SHACL
shapes, a mapping template, and verification queries. It does **not** contain
instance data and does not create a graph.

## Files

- `schema.ttl` — OWL/RDFS classes and object properties
- `shapes.ttl` — SHACL node shapes (id required)
- `neo4j-schema.cypher` — uniqueness constraints and relationship comments
- `neo4j-indexes.cypher` — lookup indexes
- `mapping.yaml` — table → class / key proposals
- `verify.rq` — class population check
- `loss-report.md` — what this projection does not know

## Before loading

1. Review `mapping.yaml`; replace every `TODO`.
2. Confirm keys and relationship direction.
3. Resolve identity across systems.
4. Apply schema/constraints before loading data.
5. Load batch-wise; never use blind `CREATE`.
""", encoding="utf-8")

    (out / "loss-report.md").write_text(
        """# KG projection loss report

- This is a schema projection, not an instance graph.
- Table→class matches are proposed by normalized name; unmatched tables are listed in `mapping.yaml`.
- Relationship direction comes from parsed relation labels and may be incomplete.
- No entity resolution or cross-system identity is performed.
- No PII, access, cardinality, or null policy is inferred.
- `id` is a required generic property in SHACL; the source-specific key is only a proposal.
""", encoding="utf-8")

    files = sorted(p.name for p in out.iterdir() if p.is_file())
    manifest = {"generated_at": now(), "pattern": "entity_centric",
                "classes": len(classes), "relations": len(relations),
                "tables": len(tables), "files": files}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
