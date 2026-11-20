"""Guardrail validation: the 'constraint disposes' half.

Accepted business rules compile to SHACL shapes. pyshacl validates the ontology
instance graph against them and records pass/fail per rule with the offending
nodes. This is what makes the ontology enforceable, not just descriptive.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, SH, XSD

from .ontology import rules as accepted_rules
from .iris import class_iri, prop_iri, rel_iri
from .rdfutil import rdf_list
from .store import Store, uid

EX = Namespace("https://ledbetter.local/onto/")
ONTO_URI = "https://ledbetter.local/ontology#"


def _onto_iri(label: str) -> URIRef:
    """The same IRI the ontology export builds (underscores, no spaces)."""
    value = re.sub(r"[^A-Za-z0-9]+", "_", label or "").strip("_") or "unnamed"
    return URIRef(ONTO_URI + value)
SHACL_EX = Namespace("https://ledbetter.local/shacl/")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-") or "x"


def _enum_values(statement: str) -> list[str]:
    m = re.search(r"one of:?\s*(.+?)\.?$", statement, re.I)
    if not m:
        return []
    return [v.strip().strip("'\"") for v in re.split(r",| or ", m.group(1))
            if v.strip()]


def _subject_of(statement: str) -> str:
    m = re.match(r"\s*(?:An?|Every)?\s*([A-Z][A-Za-z0-9_]*)", statement)
    return m.group(1) if m else ""


_TEMPORAL = re.compile(
    r"([A-Za-z_ ]+?)\s+(?:must be|is|should be|must occur)?\s*"
    r"(later than|after|greater than|before)\s+"
    r"(?:the\s+)?([A-Za-z_ ]+?)(?:\.|$)", re.I)


def _field(text: str) -> str:
    words = [w for w in re.split(r"[\s_]+", (text or "").strip()) if w]
    return " ".join(words[-2:])


def _temporal_pair(statement: str) -> tuple[str, str] | None:
    """(earlier field, later field) from a temporal rule, or None."""
    match = _TEMPORAL.search(statement)
    if not match:
        return None
    left, right = _field(match.group(1)), _field(match.group(3))
    if not left or not right or left.lower() == right.lower():
        return None
    if re.search(r"\bbefore\b", statement, re.I):
        return left, right          # X before Y: X is earlier
    return right, left              # X later than Y: Y is earlier


def _class_resolver(store: Store):
    """Resolve a rule's subject to the class IRI the ontology export declares."""
    from .ontology import concepts as _concepts

    known = {row["label"].lower(): _onto_iri(row["label"])
             for row in store.conn.execute(
                 "SELECT label FROM type_candidate WHERE kind='class'")}
    for concept in _concepts(store):
        known.setdefault(concept["label"].lower(), _onto_iri(concept["label"]))

    def resolve(name: str):
        low = (name or "").strip().lower()
        if low in known:
            return known[low]
        key = "".join(ch for ch in low if ch.isalnum())
        for label, node in known.items():
            if "".join(ch for ch in label if ch.isalnum()) == key:
                return node
        variants = ((key[:-1],) if key.endswith("s") else ()) + (key + "s",)
        for variant in variants:
            for label, node in known.items():
                if "".join(ch for ch in label if ch.isalnum()) == variant:
                    return node
        return None

    return resolve


def _property_resolver(store: Store):
    """Resolve a rule to a property the ontology export actually declares.

    A shape whose path is a made-up IRI validates nothing real, so a rule that
    cannot be tied to a column or a governed predicate is not compiled.
    """
    columns = [row["label"] for row in store.conn.execute(
        "SELECT label FROM type_candidate WHERE kind='property'")]
    relations = [dict(row) for row in store.conn.execute(
        "SELECT label, subject FROM predicate WHERE status <> 'deprecated'")]

    def norm(text: str) -> str:
        return re.sub(r"[^a-z0-9]+", "", (text or "").lower())

    def resolve_path(subject: str, statement: str):
        low, subj = norm(statement), norm(subject)
        for label in columns:
            table, _, column = label.partition(".")
            if norm(table) != subj:
                continue
            if norm(column) and norm(column) in low:
                return prop_iri(label)
            stem = (column.split("_")[0] or "").lower()
            if len(stem) >= 3 and stem in low:
                return prop_iri(label)
        own = [label for label in columns
               if norm(label.partition(".")[0]) == subj]
        if len(own) == 1:
            return prop_iri(own[0])
        candidates = [r for r in relations if norm(r["subject"]) == subj]
        if len(candidates) == 1:
            return rel_iri(candidates[0]["label"])
        for r in candidates:
            if norm(r["label"]) in low:
                return rel_iri(r["label"])
        return None

    return resolve_path


def compile_shape(rule: dict, resolve_class=None, resolve_path=None) -> Graph:
    """Compile one accepted rule to a SHACL shape.

    The target is always a class the ontology declares, or the rule is not
    compiled. A shape aimed at an IRI nobody else uses validates nothing.
    """
    g = Graph()
    g.bind("sh", SH)
    g.bind("ex", EX)
    statement = rule["statement"]
    subject = rule.get("subject") or _subject_of(statement)
    if not subject:
        return g
    target = resolve_class(subject) if resolve_class is not None else _onto_iri(subject)
    if target is None:
        return g

    shape = SHACL_EX[f"shape_{_slug(subject)}_{_slug(rule['rule_id'])[:8]}"]
    values = _enum_values(statement)
    low = statement.lower()
    # Cardinality: "exactly one", "at least one".
    if rule["kind"] == "cardinality":
        g.add((shape, RDF.type, SH.NodeShape))
        g.add((shape, SH.severity, SH.Violation))
        g.add((shape, SH.message, Literal(statement)))
        g.add((shape, SH.targetClass, target))
        path = resolve_path(subject, statement) if resolve_path else None
        if path is None:
            return Graph()
        prop = SHACL_EX[f"p_{_slug(rule['rule_id'])[:8]}"]
        g.add((shape, SH.property, prop))
        g.add((prop, SH.path, path))
        if "exactly one" in low:
            g.add((prop, SH.minCount, Literal(1, datatype=XSD.integer)))
            g.add((prop, SH.maxCount, Literal(1, datatype=XSD.integer)))
        elif "at least one" in low:
            g.add((prop, SH.minCount, Literal(1, datatype=XSD.integer)))
        else:
            return g
        return g
    # Temporal: "end date later than start date" is SHACL core: sh:lessThan.
    if rule["kind"] == "temporal":
        pair = _temporal_pair(statement)
        if pair is None:
            return Graph()
        earlier, later = pair
        g.add((shape, RDF.type, SH.NodeShape))
        g.add((shape, SH.severity, SH.Violation))
        g.add((shape, SH.message, Literal(statement)))
        g.add((shape, SH.targetClass, target))
        late_path = resolve_path(subject, later) if resolve_path else None
        early_path = resolve_path(subject, earlier) if resolve_path else None
        if late_path is None or early_path is None:
            return Graph()
        prop = SHACL_EX[f"p_{_slug(rule['rule_id'])[:8]}"]
        g.add((shape, SH.property, prop))
        # sh:lessThan is "value of path < value of the compared property", so the
        # path is the earlier field and the comparison is the later one.
        g.add((prop, SH.path, early_path))
        g.add((prop, SH.lessThan, late_path))
        return g
    if rule["kind"] in ("allowed values", "invariant") and values:
        g.add((shape, RDF.type, SH.NodeShape))
        g.add((shape, SH.severity, SH.Violation))
        g.add((shape, SH.message, Literal(statement)))
        g.add((shape, SH.targetClass, target))
        path = resolve_path(subject, statement) if resolve_path else None
        if path is None:
            return Graph()
        prop = SHACL_EX[f"p_{_slug(rule['rule_id'])[:8]}"]
        g.add((shape, SH.property, prop))
        g.add((prop, SH.path, path))
        head = rdf_list(g, [Literal(v) for v in values])
        if head is not None:
            g.add((prop, SH["in"], head))
    elif rule["kind"] == "required" or "must have a" in statement.lower():
        g.add((shape, RDF.type, SH.NodeShape))
        g.add((shape, SH.severity, SH.Violation))
        g.add((shape, SH.message, Literal(statement)))
        g.add((shape, SH.targetClass, target))
        path = resolve_path(subject, statement) if resolve_path else None
        if path is None:
            return Graph()
        prop = SHACL_EX[f"p_{_slug(rule['rule_id'])[:8]}"]
        g.add((shape, SH.property, prop))
        g.add((prop, SH.path, path))
        g.add((prop, SH.minCount, Literal(1, datatype=XSD.integer)))
    return g


def compile_all(store: Store) -> tuple[Graph, list[dict]]:
    """Compile every accepted rule. Returns (shapes graph, per-rule metadata)."""
    shapes = Graph()
    shapes.bind("sh", SH)
    shapes.bind("ex", EX)
    meta = []
    resolve_class = _class_resolver(store)
    resolve_path = _property_resolver(store)
    for rule in accepted_rules(store, "accepted"):
        g = compile_shape(rule, resolve_class=resolve_class,
                          resolve_path=resolve_path)
        expressible = len(g) > 0
        shapes += g
        meta.append({"rule_id": rule["rule_id"], "statement": rule["statement"],
                     "kind": rule["kind"], "expressible": expressible})
    return shapes, meta


def _instance_graph(store: Store) -> Graph:
    """The data to validate: observed values, one node per table row.

    Values for one table belong to the *same* node. A node per column would give
    every rule a focus node that holds only one value, so a cross-field rule such
    as "end date after start date" would pass vacuously."""
    g = Graph()
    g.bind("ex", EX)
    resolve_class = _class_resolver(store)
    nodes: dict[str, object] = {}
    for row in store.conn.execute(
            """SELECT table_name, column_name, purpose FROM column_purpose
               WHERE purpose IS NOT NULL"""):
        table = row["table_name"]
        node = nodes.get(table)
        if node is None:
            node = EX[f"inst_{_slug(table)}"]
            nodes[table] = node
            target = resolve_class(table)
            if target is not None:
                g.add((node, RDF.type, target))
        g.add((node, prop_iri(f"{table}.{row['column_name']}"),
               Literal(str(row["purpose"]))))
    return g
    return g


def validate(store: Store) -> dict:
    """Validate the ontology instance graph against compiled rule shapes."""
    import pyshacl
    shapes, meta = compile_all(store)
    data = _instance_graph(store)
    results = []
    if len(shapes) == 0:
        return {"rules": meta, "results": results, "validated": 0,
                "note": "no machine-expressible accepted rules"}
    conforms, report, _ = pyshacl.validate(
        data_graph=data, shacl_graph=shapes, inference="rdfs",
        abort_on_first=False, meta_shacl=False, advanced=True)
    report_text = report.serialize(format="turtle") if hasattr(report, "serialize") else str(report)
    # a second-resolution timestamp collides when a reviewer validates twice quickly
    run_id = uid("guardrail-run", _now(), uuid.uuid4().hex)
    store.conn.execute(
        """INSERT OR IGNORE INTO projection_run
           (run_id, profile_id, formats, started_at, finished_at, stats_json,
            loss_report, status)
           VALUES (?,?,?,?,?,?,?,?)""",
        (run_id, None, "shacl", _now(), _now(), "{}",
         "guardrail validation; not an export", "ok"))
    for m in meta:
        if not m["expressible"]:
            status = "not expressible"
            conforms_rule = None
        else:
            # A rule is judged violated if its shape id appears in the report.
            conforms_rule = _slug(m["rule_id"])[:8] not in report_text if not conforms else True
            status = "conforms" if conforms_rule else "violated"
        results.append({"rule_id": m["rule_id"], "statement": m["statement"],
                        "status": status, "conforms": conforms_rule})
        store.conn.execute(
            """INSERT INTO conformance_result
               (result_id, run_id, shape_iri, conforms, violations_json)
               VALUES (?,?,?,?,?)""",
            (uid("conf", m["rule_id"], run_id), run_id,
             str(SHACL_EX[f"shape_{_slug(m['rule_id'])[:8]}"]),
             1 if conforms_rule else 0 if conforms_rule is not None else 0,
             report_text[:4000] if status == "violated" else ""))
    store.conn.commit()
    return {"rules": meta, "results": results, "validated": len(results),
            "run_id": run_id,
            "conforms": sum(1 for r in results if r["conforms"]),
            "violated": sum(1 for r in results if r["status"] == "violated"),
            "not_expressible": sum(1 for r in results
                                   if r["status"] == "not expressible")}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
