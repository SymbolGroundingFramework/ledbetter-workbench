"""P2 projections: SKOS, OWL, SHACL, Cypher, SQLite, JSON-LD, CSV.

Every export is a projection of the claim register, not a new home.  The
declared-loss report is mandatory and non-empty; an export without it fails.
"""
from __future__ import annotations

import csv
import contextvars
import json
import re
import shutil
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS, OWL, SKOS, URIRef
from rdflib.namespace import XSD

from .rdfutil import rdf_list
from .store import Store

BASE = "https://ledbetter.local/ontology#"
LB = Namespace("https://ledbetter.local/vocab#")
SH = Namespace("http://www.w3.org/ns/shacl#")
DCTERMS = Namespace("http://purl.org/dc/terms/")
VOID = Namespace("http://rdfs.org/ns/void#")
DCAT = Namespace("http://www.w3.org/ns/dcat#")
FORMATS = ("skos", "owl", "rdfs", "shacl", "cypher", "sqlite", "jsonld",
           "rdfxml", "nt", "csv", "xlsx")

_IDENTITY = lambda value: value
_REDACTOR = contextvars.ContextVar("redactor", default=_IDENTITY)


def _t(value):
    """Redact exported text when the run asked for it."""
    if not isinstance(value, str) or not value:
        return value
    return _REDACTOR.get()(value)


def _stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slug(text: str) -> str:
    value = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")
    return value or "unnamed"


def iri(name: str) -> URIRef:
    return URIRef(BASE + slug(name))


def _xsd_for(sql_type: str | None):
    """Map a declared SQL type to an XSD range, or None when unknown."""
    if not sql_type:
        return None
    base = re.split(r"[\s(]", sql_type.upper().strip())[0]
    if base in {"INT", "INTEGER", "BIGINT", "SMALLINT", "TINYINT",
                "SERIAL", "BIGSERIAL", "INT2", "INT4", "INT8"}:
        return XSD.integer
    if base in {"DECIMAL", "NUMERIC", "NUMBER", "MONEY", "SMALLMONEY",
                "FLOAT", "DOUBLE", "REAL", "FLOAT4", "FLOAT8"}:
        return XSD.decimal
    if base in {"TIMESTAMP", "DATETIME", "DATETIME2", "TIMESTAMPTZ",
                "SMALLDATETIME"}:
        return XSD.dateTime
    if base == "DATE":
        return XSD.date
    if base in {"BOOLEAN", "BOOL", "BIT"}:
        return XSD.boolean
    if base in {"CHAR", "VARCHAR", "NVARCHAR", "NCHAR", "TEXT", "CLOB",
                "NCLOB", "UUID", "UNIQUEIDENTIFIER", "JSON", "JSONB"}:
        return XSD.string
    if base in {"BLOB", "BYTEA", "VARBINARY", "BINARY", "IMAGE"}:
        return XSD.hexBinary
    return None


def _relation_parts(label: str) -> tuple[str, str, str] | None:
    """Parse the two relation label shapes the extractors produce."""
    m = re.match(r"^(.+?)\.([^.]+)\s*->\s*(.+)$", label)
    if m:
        return m.group(1), m.group(2), m.group(3)
    m = re.match(r"^(.+?)\s+--(.+?)-->\s+(.+)$", label)
    if m:
        return m.group(1), m.group(2), m.group(3)
    return None


def _rows(store: Store) -> dict:
    candidates = store.candidates()
    classes = [c for c in candidates if c["kind"] == "class"]
    properties = [c for c in candidates if c["kind"] == "property"]
    relations = [c for c in candidates if c["kind"] == "relation"]
    # Constraints, definitions, and value sets are candidates too. Omitting them
    # from the review pack was a silent loss of a third of the register.
    named = {"class", "property", "relation"}
    others = [c for c in candidates if c["kind"] not in named]
    return {"classes": classes, "properties": properties, "relations": relations,
            "others": others}



def _equivalent_pairs(store: Store) -> list[tuple[str, str]]:
    """Accepted same-concept decisions: two labels denoting one thing."""
    out, seen = [], set()
    for row in store.conn.execute(
            """SELECT term_a, term_b FROM reconcile_proposal
               WHERE relation='sameConcept' AND status='accepted'"""):
        a, b = (row["term_a"] or "").strip(), (row["term_b"] or "").strip()
        if not a or not b or a.lower() == b.lower():
            continue
        key = tuple(sorted((a.lower(), b.lower())))
        if key not in seen:
            seen.add(key)
            out.append((a, b))
    return out


def _disjoint_pairs(store: Store) -> list[tuple[str, str]]:
    """Pairs that cannot both hold: negated is-a from prose, and exclusivity
    rules that name two classes."""
    from . import taxonomy
    pairs, seen = [], set()

    def add(a: str, b: str) -> None:
        a, b = (a or "").strip(), (b or "").strip()
        if not a or not b or a.lower() == b.lower():
            return
        key = tuple(sorted((a.lower(), b.lower())))
        if key not in seen:
            seen.add(key)
            pairs.append((a, b))

    for link in taxonomy.build(store)["negated"]:
        add(link["child"], link["parent"])

    labels = [c["label"] for c in _rows(store)["classes"]]
    from .ontology import concepts as _concepts_for_disjoint
    for concept in _concepts_for_disjoint(store, include_deprecated=True):
        if concept["label"] not in labels:
            labels.append(concept["label"])
    for rule in store.conn.execute(
            "SELECT statement, kind FROM rule WHERE status='accepted'"):
        text = (rule["statement"] or "").lower()
        if "mutually exclusive" not in text and "cannot be both" not in text \
                and "cannot both" not in text:
            continue
        named = [l for l in labels if l.lower() in text]
        if len(named) >= 2:
            add(named[0], named[1])
    return pairs


def _functional_predicates(store: Store) -> set[str]:
    """Predicate labels a rule declares single-valued."""
    import re as _re
    out: set[str] = set()
    pattern = _re.compile(r"\b(?:exactly one|at most one|only one|single)\b", _re.I)
    labels = {p["label"].lower() for p in _governed_predicates(store)}
    for rule in store.conn.execute(
            "SELECT statement FROM rule WHERE status='accepted'"):
        text = rule["statement"] or ""
        if not pattern.search(text):
            continue
        low = text.lower()
        for label in labels:
            if label in low:
                out.add(label)
    return out


def _governed_predicates(store: Store) -> list[dict]:
    from .ontology import predicates as _p
    return _p(store)


CONFORMS = {
    "owl": "http://www.w3.org/TR/owl2-overview/",
    "skos": "http://www.w3.org/TR/skos-reference/",
    "rdfs": "http://www.w3.org/TR/rdf-schema/",
    "shacl": "http://www.w3.org/TR/shacl/",
}


def _model_metadata(graph: Graph, subject, title: str, description: str,
                    standard: str) -> None:
    """Dublin Core metadata every published semantic model is expected to state,
    plus the standard it claims to conform to."""
    graph.bind("dcterms", DCTERMS)
    graph.add((subject, DCTERMS["title"], Literal(title)))
    graph.add((subject, DCTERMS["description"], Literal(description)))
    # No created/modified here: the model describes the register, and a run
    # timestamp would make every export differ. dataset.ttl records the run.
    graph.add((subject, DCTERMS["publisher"], Literal("Ledbetter Workbench")))
    graph.add((subject, DCTERMS["license"], Literal("Apache-2.0")))
    graph.add((subject, DCTERMS["conformsTo"], URIRef(CONFORMS[standard])))


_FORMULA_PREFIXES = ("=", "+", "@", "\t", "\r")


def _safe_cell(value):
    """Neutralize spreadsheet formula injection.

    Corpus text is untrusted. A definition, comment, or ticket body beginning
    with '=' becomes a live formula when opened in Excel; LibreOffice and Google
    Sheets behave the same way. Prefixing an apostrophe keeps the text visible
    and inert.
    """
    if isinstance(value, str) and value:
        if value.startswith(_FORMULA_PREFIXES):
            return "'" + value
        if value.startswith("-"):
            try:
                float(value)
            except ValueError:
                return "'" + value
    return value


def _prov(store: Store, candidate_id: str) -> dict:
    return store.provenance_for(candidate_id) or {}


# ---------------------------------------------------------------------
# SKOS
# ---------------------------------------------------------------------
def _aliases_for(store: Store, label: str) -> list[str]:
    """Synonyms/aliases for a concept label, from the lexicon and term links."""
    out = set()
    for row in store.conn.execute(
            """SELECT DISTINCT term_b FROM reconcile_proposal
               WHERE LOWER(term_a)=LOWER(?) AND relation='sameConcept'
                 AND status='accepted'""", (label,)):
        out.add(row["term_b"])
    for row in store.conn.execute(
            """SELECT DISTINCT term_a FROM reconcile_proposal
               WHERE LOWER(term_b)=LOWER(?) AND relation='sameConcept'
                 AND status='accepted'""", (label,)):
        out.add(row["term_a"])
    return sorted(out)


def _broader_for(store: Store, label: str) -> list[str]:
    """The is-a parents of a concept, from the taxonomy layer."""
    from . import taxonomy
    parents = []
    for link in taxonomy.build(store)["links"]:
        if link["child"].lower() == label.lower():
            parents.append(link["parent"])
    return parents


_SKOS_COLLISIONS: list[str] = []


def export_skos(store: Store, out: Path) -> int:
    """A SKOS concept scheme with correct semantics.

    Only genuine roots are top concepts; the hierarchy is stated as
    broader/narrower; accepted cross-vocabulary decisions become skos:exactMatch;
    domains become skos:Collection groups; superseded concepts carry a
    historyNote. Provenance travels as lb: annotations.
    """
    from .ontology import concepts as _concepts

    g = Graph()
    g.bind("skos", SKOS)
    g.bind("lb", LB)
    scheme = URIRef(BASE + "scheme")
    g.add((scheme, RDF.type, SKOS.ConceptScheme))
    g.add((scheme, SKOS.prefLabel, Literal(
        "Ledbetter candidate concept scheme", lang="en")))
    _model_metadata(
        g, scheme, "Ledbetter concept scheme",
        "Controlled vocabulary from the claim register: preferred labels, "
        "definitions, aliases, hierarchy, and cross-vocabulary mappings.",
        "skos")

    entries: dict[str, dict] = {}
    _SKOS_COLLISIONS.clear()
    for row in _rows(store)["classes"]:
        c = dict(row)
        key = c["label"].lower()
        if key in entries and entries[key]["label"] != c["label"]:
            # SKOS allows one preferred label per language; the register holds
            # two labels differing only by case. Keep the first, declare the loss.
            _SKOS_COLLISIONS.append(f"{entries[key]['label']} / {c['label']}")
        entries.setdefault(key, {
            "label": c["label"], "definition": c["definition"],
            "domain": c.get("domain") or "", "standing": c["standing"],
            "extractor": c.get("extractor") if "extractor" in c else None,
            "candidate_id": c.get("candidate_id") or "",
            "deprecated": False,
        })
    for concept in _concepts(store, include_deprecated=True):
        key = concept["label"].lower()
        entry = entries.setdefault(key, {
            "label": concept["label"], "definition": None, "domain": "",
            "standing": concept["status"], "extractor": concept.get("source"),
            "candidate_id": None, "deprecated": False,
        })
        entry["definition"] = concept.get("definition") or entry["definition"]
        entry["domain"] = concept.get("domain") or entry["domain"]
        entry["standing"] = concept["status"]
        entry["deprecated"] = concept["status"] == "deprecated"

    node_of = {key: iri(entry["label"]) for key, entry in entries.items()}

    # Hierarchy first, so top concepts can be the actual roots.
    broader: list[tuple[str, str]] = []
    from . import taxonomy as _taxonomy
    for link in _taxonomy.build(store)["links"]:
        child = link["child"].lower()
        parent = link["parent"].lower()
        if child in node_of and parent in node_of and child != parent:
            broader.append((child, parent))
    parents = {child for child, _ in broader}

    for key, entry in entries.items():
        concept = node_of[key]
        g.add((concept, RDF.type, SKOS.Concept))
        g.add((concept, SKOS.inScheme, scheme))
        g.add((concept, SKOS.prefLabel, Literal(entry["label"], lang="en")))
        if entry["definition"]:
            g.add((concept, SKOS.definition,
                   Literal(_t(entry["definition"]), lang="en")))
        for alias in _aliases_for(store, entry["label"]):
            g.add((concept, SKOS.altLabel, Literal(alias, lang="en")))
        if entry["standing"]:
            g.add((concept, LB.standing, Literal(entry["standing"])))
        if entry["extractor"]:
            g.add((concept, LB.extractor, Literal(entry["extractor"])))
        if entry["deprecated"]:
            g.add((concept, SKOS.historyNote, Literal(
                "Superseded by a later version; retained for history.",
                lang="en")))
        # Provenance travels with the concept.
        if entry.get("candidate_id"):
            prov = _prov(store, entry["candidate_id"])
            if prov.get("quote"):
                g.add((concept, LB.evidenceQuote, Literal(_t(prov["quote"]))))
                g.add((concept, LB.evidenceSelector,
                       Literal(str(prov.get("selector") or ""))))

    for child, parent in broader:
        g.add((node_of[child], SKOS.broader, node_of[parent]))
        g.add((node_of[parent], SKOS.narrower, node_of[child]))

    # Only roots are top concepts.
    roots = [key for key in entries
             if key not in parents and not entries[key]["deprecated"]]
    for key in roots:
        g.add((node_of[key], SKOS.topConceptOf, scheme))
        g.add((scheme, SKOS.hasTopConcept, node_of[key]))

    # Accepted equivalence across vocabularies is a mapping, not a rename.
    for left, right in _equivalent_pairs(store):
        a, b = left.lower(), right.lower()
        if a in node_of and b in node_of and a != b:
            g.add((node_of[a], SKOS.exactMatch, node_of[b]))
            g.add((node_of[b], SKOS.exactMatch, node_of[a]))

    # Domains become collections, so a consumer can take one domain at a time.
    domains: dict[str, list[str]] = {}
    for key, entry in entries.items():
        domain = (entry.get("domain") or "").strip()
        if domain and not entry["deprecated"]:
            domains.setdefault(domain, []).append(key)
    for domain, members in domains.items():
        collection = URIRef(BASE + "collection-" + slug(domain))
        g.add((collection, RDF.type, SKOS.Collection))
        g.add((collection, SKOS.prefLabel, Literal(domain, lang="en")))
        g.add((collection, SKOS.inScheme, scheme))
        for key in members:
            g.add((collection, SKOS.member, node_of[key]))

    g.serialize(destination=str(out / "skos.ttl"), format="turtle")
    return len(entries)

# ---------------------------------------------------------------------
# OWL (candidate and accepted modules kept separate)
# ---------------------------------------------------------------------
_RL_TYPES = {
    OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.Ontology,
    OWL.NamedIndividual, OWL.Restriction, OWL.TransitiveProperty,
    OWL.FunctionalProperty, OWL.InverseFunctionalProperty,
    OWL.AnnotationProperty, OWL.DeprecatedClass,
}
# Only RDF/RDFS/OWL constructs decide the DL profile. SKOS and Dublin Core are
# annotation vocabularies and are permitted alongside any profile.
_STANDARD_NAMESPACES = (
    "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "http://www.w3.org/2000/01/rdf-schema#",
    "http://www.w3.org/2002/07/owl#",
)
_ANNOTATION_NAMESPACES = (
    "http://www.w3.org/2004/02/skos/",
    "http://purl.org/dc/terms/",
)
_RL_PREDICATES = {
    RDF.type, RDF.first, RDF.rest, RDFS.subClassOf, RDFS.domain, RDFS.range,
    RDFS.label, RDFS.comment, RDFS.isDefinedBy, OWL.equivalentClass,
    OWL.disjointWith, OWL.inverseOf, OWL.hasKey, OWL.onProperty,
    OWL.maxCardinality, OWL.minCardinality, OWL.deprecated, OWL.versionInfo,
    OWL.versionIRI,
}
_RL_PREDICATES = {
    RDF.type, RDF.first, RDF.rest, RDFS.subClassOf, RDFS.domain, RDFS.range, RDFS.label,
    RDFS.comment, RDFS.isDefinedBy, OWL.equivalentClass, OWL.disjointWith,
    OWL.inverseOf, OWL.hasKey, OWL.onProperty, OWL.maxCardinality,
    OWL.minCardinality, OWL.deprecated, OWL.versionInfo, OWL.versionIRI,
}
_RL_NAMESPACES = ("http://www.w3.org/2004/02/skos/", "http://purl.org/dc/terms/",
                  "https://ledbetter.local/vocab#")


def _owl_profile(graph) -> str | None:
    """The strongest OWL 2 profile the module's constructs stay within.

    A construct-level check, not a full profile conformance proof: every rdf:type
    and every predicate used must be one the profile permits. Anything else means
    no claim, because claiming a profile we do not hold would be the kind of
    thing a domain expert catches immediately.
    """
    def standard(term) -> bool:
        return any(str(term).startswith(ns) for ns in _STANDARD_NAMESPACES)

    def application(term) -> bool:
        return any(str(term).startswith(ns) for ns in _RL_NAMESPACES) \
            or not standard(term)

    for subject, predicate, obj in graph:
        if predicate == RDF.type:
            # only a standard-vocabulary type constrains the profile; application
            # classes are what instances are supposed to be typed with
            if standard(obj) and obj not in _RL_TYPES:
                return None
            continue
        if any(str(predicate).startswith(ns) for ns in _ANNOTATION_NAMESPACES):
            continue
        if standard(predicate):
            if predicate not in _RL_PREDICATES:
                return None
            continue
        # application vocabulary (our classes, properties, annotations) is fine
    return "http://www.w3.org/TR/owl2-profiles/#OWL_2_RL"


def _norm_name(text: str) -> str:
    return "".join(ch for ch in (text or "").lower() if ch.isalnum())


def _resolve_in(known: dict[str, URIRef], name: str) -> URIRef | None:
    """The declared class for a name, tolerating case, underscores, and plural.

    Prose says "employee", the class is "Employee", a table is "order_line" while
    its candidate label is "OrderLine". Without this, domain/range and hasKey are
    emitted against IRIs that no reasoner can connect.
    """
    if not name:
        return None
    low = name.strip().lower()
    if low in known:
        return known[low]
    normal = {_norm_name(key): node for key, node in known.items()}
    key = _norm_name(name)
    if key in normal:
        return normal[key]
    # singular/plural in either direction: "customer" <-> "customers"
    for variant in ((key[:-1],) if key.endswith("s") else ()) + (key + "s",):
        if variant in normal:
            return normal[variant]
    return None


def _owl_graph(store: Store, accepted: bool) -> tuple[Graph, int]:
    g = Graph()
    g.bind("owl", OWL)
    g.bind("skos", SKOS)
    g.bind("lb", LB)
    ontology = URIRef(BASE + ("accepted" if accepted else "candidate"))
    g.add((ontology, RDF.type, OWL.Ontology))
    g.add((ontology, RDFS.label, Literal(
        "Ledbetter accepted module" if accepted else "Ledbetter candidate module")))
    _model_metadata(
        g, ontology,
        "Ledbetter ontology (%s module)" % ("accepted" if accepted else "candidate"),
        "Projection of the claim register; every term carries the evidence it "
        "was derived from. This module holds %s terms."
        % ("reviewer-accepted" if accepted else "proposed"),
        "owl")
    g.add((ontology, OWL.versionInfo, Literal("1" if accepted else "0")))
    g.add((ontology, OWL.versionIRI,
           URIRef(str(ontology) + "/1" if accepted else str(ontology) + "/0")))
    g.add((ontology, LB.standingLabel, Literal("accepted" if accepted else "candidate")))
    for term in (LB.standing, LB.extractor, LB.evidenceQuote, LB.evidenceSelector,
                 LB.predicate, LB.endpointUnresolved, LB.standingLabel):
        g.add((term, RDF.type, OWL.AnnotationProperty))
    state = "accepted" if accepted else "candidate"
    rows = _rows(store)
    declared: set = set()
    count = 0

    for c in rows["classes"]:
        if accepted and c["standing"] != "accepted":
            continue
        node = iri(c["label"])
        declared.add(node)
        g.add((node, RDF.type, OWL.Class))
        g.add((node, RDFS.label, Literal(c["label"])))
        if c["definition"]:
            g.add((node, SKOS.definition, Literal(_t(c["definition"]))))
            g.add((node, RDFS.comment, Literal(_t(c["definition"]))))
        # taxonomy is-a as rdfs:subClassOf
        for parent in _broader_for(store, c["label"]):
            g.add((node, RDFS.subClassOf, iri(parent)))
        g.add((node, LB.standing, Literal(c["standing"])))
        count += 1

    # --- OWL axioms the evidence supports --------------------------
    known = {c["label"].lower(): iri(c["label"]) for c in rows["classes"]}

    def resolve_class(name: str) -> URIRef | None:
        return _resolve_in(known, name)
    from .ontology import concepts as _concepts

    # The four foundational kinds are ontology, not metadata: declared classes,
    # pairwise disjoint, with the criteria in a comment. A concept is then a
    # subclass of its kind, and the disjointness has consequences a reasoner sees.
    kind_nodes = {
        "entity": URIRef(BASE + "Entity"),
        "event": URIRef(BASE + "Event"),
        "role": URIRef(BASE + "Role"),
        "value": URIRef(BASE + "Value"),
    }
    kind_criteria = {
        "entity": "persists through time and has identity",
        "event": "occurs at a time; has a beginning and an end",
        "role": "a thing considered under a relation or context",
        "value": "a measure, code, status, or date",
    }
    for kind, node in kind_nodes.items():
        g.add((node, RDF.type, OWL.Class))
        g.add((node, RDFS.label, Literal(kind.capitalize())))
        g.add((node, RDFS.comment, Literal(kind_criteria[kind])))
        g.add((node, RDFS.isDefinedBy, ontology))
    kinds = list(kind_nodes.values())
    for index, left in enumerate(kinds):
        for right in kinds[index + 1:]:
            g.add((left, OWL.disjointWith, right))
            g.add((right, OWL.disjointWith, left))

    # The registry is the ontology. Export governed concepts as classes with
    # their definitions and hierarchy, not only the raw candidate classes.
    for concept in _concepts(store, include_deprecated=True):
        known.setdefault(concept["label"].lower(), iri(concept["label"]))
        node = iri(concept["label"])
        if node not in declared:
            declared.add(node)
            g.add((node, RDF.type, OWL.Class))
            g.add((node, RDFS.label, Literal(concept["label"])))
        # Concept annotations apply whether or not a candidate declared the
        # class already: the registry enriches, it does not replace.
        if concept.get("definition"):
            definition = _t(concept["definition"])
            g.add((node, SKOS.definition, Literal(definition)))
            g.add((node, RDFS.comment, Literal(definition)))
        for alias in _aliases_for(store, concept["label"]):
            g.add((node, SKOS.altLabel, Literal(alias)))
        kind = (concept.get("kind") or "").strip().lower()
        if kind in kind_nodes:
            g.add((node, RDFS.subClassOf, kind_nodes[kind]))
        for parent in _broader_for(store, concept["label"]):
            # Resolve to the declared class: a sentence says "employee", the
            # concept is "Employee". Using iri(parent) emits a dangling subclass
            # axiom that no reasoner can connect.
            parent_node = known.get((parent or "").lower())
            if parent_node is not None and parent_node != node:
                g.add((node, RDFS.subClassOf, parent_node))

    # The governed relationships are object properties. Declared here, after the
    # class resolver exists, so domain and range never point at undeclared IRIs.
    for predicate in _governed_predicates(store):
        node = URIRef(BASE + "rel_" + slug(predicate["label"]))
        g.add((node, RDF.type, OWL.ObjectProperty))
        g.add((node, RDFS.label, Literal(predicate["label"])))
        g.add((node, RDFS.isDefinedBy, ontology))
        subject = resolve_class(predicate["subject"])
        obj = resolve_class(predicate["object"])
        if subject is not None and subject in declared:
            g.add((node, RDFS.domain, subject))
        if obj is not None and obj in declared:
            g.add((node, RDFS.range, obj))
        if _norm_name(predicate["label"]) in ("partof", "ispartof"):
            # parthood is transitive by definition; the label states it
            g.add((node, RDF.type, OWL.TransitiveProperty))

    # Inverse properties only where both directions are actually evidenced.
    governed_pairs = {}
    for predicate in _governed_predicates(store):
        subject = resolve_class(predicate["subject"])
        obj = resolve_class(predicate["object"])
        if subject is not None and obj is not None:
            governed_pairs[(subject, obj)] = URIRef(
                BASE + "rel_" + slug(predicate["label"]))
    for (subject, obj), node in governed_pairs.items():
        reverse = governed_pairs.get((obj, subject))
        if reverse is not None and reverse != node:
            g.add((node, OWL.inverseOf, reverse))

    # Identity criteria: a primary key is what makes two rows the same thing.
    # owl:hasKey states that formally, so a reasoner can use it.
    from .relrules import _tables as _table_map
    prop_nodes = {row["label"].lower(): URIRef(BASE + "prop_" + slug(row["label"]))
                  for row in rows["properties"]}
    key_labels = set()
    for _table_name, _table in _table_map(store).items():
        for _column in (_table.get("pk") or []):
            key_labels.add(f"{_table_name}.{_column}".lower())
    exported_props = {URIRef(BASE + "prop_" + slug(row["label"]))
                      for row in rows["properties"]
                      if (not accepted or row["standing"] == "accepted"
                          or row["label"].lower() in key_labels)}
    for table_name, table in _table_map(store).items():
        key_columns = table.get("pk") or []
        if not key_columns:
            continue
        class_node = resolve_class(table_name)
        if class_node is None or class_node not in declared:
            continue          # the class is not exported in this module
        key_props = []
        for column in key_columns:
            node = prop_nodes.get(f"{table_name}.{column}".lower())
            if node is not None and node in exported_props:
                key_props.append(node)
        if len(key_props) != len(key_columns):
            continue          # a partial key is not a key
        head = rdf_list(g, key_props)
        if head is not None:
            g.add((class_node, OWL.hasKey, head))
        for column in key_columns:
            node = prop_nodes.get(f"{table_name}.{column}".lower())
            if node is not None:
                g.add((node, RDF.type, OWL.InverseFunctionalProperty))
        # a declared UNIQUE column identifies its subject too
        for column in table.get("columns", []):
            if column.get("unique"):
                node = prop_nodes.get(f"{table_name}.{column['name']}".lower())
                if node is not None:
                    g.add((node, RDF.type, OWL.InverseFunctionalProperty))

    # Relationship cardinality the DDL itself states: a foreign key points at
    # one row (max 1), and NOT NULL means it must point at one (min 1).
    restrictions = 0
    governed = {p["label"].lower(): p for p in _governed_predicates(store)}
    for table_name, table in _table_map(store).items():
        subject_class = resolve_class(table_name)
        if subject_class is None or subject_class not in declared:
            continue
        for column in table["columns"]:
            target_table = column.get("fk_table")
            if not target_table:
                continue
            rel_label = None
            for pred in governed.values():
                # registry labels are resolved ("Customers"); tables are raw
                # ("customer"), so compare normalized forms, not strings
                if (_norm_name(pred["subject"]) == _norm_name(table_name)
                        and _norm_name(pred["object"]) == _norm_name(target_table)):
                    rel_label = pred["label"]
                    break
            if rel_label is None:
                continue     # no declared relationship: do not invent one
            restriction = URIRef(BASE + "card_" + slug(table_name) + "_"
                                 + slug(column["name"]))
            g.add((subject_class, RDFS.subClassOf, restriction))
            g.add((restriction, RDF.type, OWL.Restriction))
            g.add((restriction, OWL.onProperty,
                   URIRef(BASE + "rel_" + slug(rel_label))))
            target_class = resolve_class(target_table)
            if target_class is None:
                continue      # no declared target: do not hang a restriction on it
            # Domain/range already fix the target type, so unqualified
            # cardinality is equivalent here and keeps the module in OWL 2 RL.
            g.add((restriction, OWL.onProperty,
                   URIRef(BASE + "rel_" + slug(rel_label))))
            g.add((restriction, OWL.maxCardinality,
                   Literal(1, datatype=XSD.nonNegativeInteger)))
            if column.get("nullable") is False:
                g.add((restriction, OWL.minCardinality,
                       Literal(1, datatype=XSD.nonNegativeInteger)))
            restrictions += 1

    for a, b in _equivalent_pairs(store):
        left, right = known.get(a.lower()), known.get(b.lower())
        if left and right and left != right:
            g.add((left, OWL.equivalentClass, right))

    for a, b in _disjoint_pairs(store):
        left, right = known.get(a.lower()), known.get(b.lower())
        if left and right and left != right:
            g.add((left, OWL.disjointWith, right))

    functional = _functional_predicates(store)
    for pred in _governed_predicates(store):
        if pred["label"].lower() in functional:
            g.add((URIRef(BASE + "rel_" + slug(pred["label"])),
                   RDF.type, OWL.FunctionalProperty))

    # Deprecated terms are exported, but marked so a consumer knows.
    for concept in _concepts(store, include_deprecated=True):
        if concept["status"] != "deprecated":
            continue
        node = iri(concept["label"])
        g.add((node, RDF.type, OWL.DeprecatedClass))
        g.add((node, OWL.deprecated, Literal(True)))
    for row in store.conn.execute(
            "SELECT label FROM predicate WHERE status='deprecated'"):
        g.add((URIRef(BASE + "rel_" + slug(row["label"])), OWL.deprecated,
               Literal(True)))

    # Accepted axioms are the model's (and the reviewer's) assertions about the
    # domain. Only accepted ones are exported, and only when both endpoints are
    # terms this module declares.
    from . import axioms as _axioms
    for axiom in _axioms.axioms(store, status="accepted"):
        kind = (axiom["kind"] or "").strip()
        subject = resolve_class(axiom["subject"])
        obj = resolve_class(axiom["object"])
        if kind == "subsumption":
            if subject and obj and subject != obj \
                    and subject in declared and obj in declared:
                g.add((subject, RDFS.subClassOf, obj))
        elif kind == "disjointness":
            if subject and obj and subject != obj \
                    and subject in declared and obj in declared:
                g.add((subject, OWL.disjointWith, obj))
                g.add((obj, OWL.disjointWith, subject))
        elif kind == "cardinality":
            label = (axiom["expression"] or "").strip()
            prop = URIRef(BASE + "rel_" + slug(label)) if label else None
            if subject and prop is not None \
                    and (prop, RDF.type, OWL.ObjectProperty) in g:
                restriction = URIRef(BASE + "ax_" + slug(axiom["axiom_id"]))
                statement = (axiom["statement"] or "").lower()
                g.add((subject, RDFS.subClassOf, restriction))
                g.add((restriction, RDF.type, OWL.Restriction))
                g.add((restriction, OWL.onProperty, prop))
                if "exactly one" in statement:
                    g.add((restriction, OWL.minCardinality,
                           Literal(1, datatype=XSD.nonNegativeInteger)))
                    g.add((restriction, OWL.maxCardinality,
                           Literal(1, datatype=XSD.nonNegativeInteger)))
                elif "at most one" in statement:
                    g.add((restriction, OWL.maxCardinality,
                           Literal(1, datatype=XSD.nonNegativeInteger)))
                elif "at least one" in statement:
                    g.add((restriction, OWL.minCardinality,
                           Literal(1, datatype=XSD.nonNegativeInteger)))
        elif kind == "domainRange":
            label = (axiom["subject"] or "").strip()
            prop = URIRef(BASE + "rel_" + slug(label)) if label else None
            expression = (axiom["expression"] or "").strip().lower()
            if prop is not None and obj is not None and obj in declared \
                    and (prop, RDF.type, OWL.ObjectProperty) in g:
                if expression == "domain":
                    g.add((prop, RDFS.domain, obj))
                elif expression == "range":
                    g.add((prop, RDFS.range, obj))

    # instances as owl:NamedIndividual (the ABox / scoreboard)
    from . import instances as _inst
    instance_node: dict[str, URIRef] = {}
    for i in _inst.instances(store, limit=None):
        concept_class = resolve_class(i["concept"])
        if concept_class is None:
            # An observed instance still needs a declared type. A CSV-only corpus
            # has no DDL to declare one, so declare it from the observation.
            concept_class = iri(i["concept"])
            g.add((concept_class, RDF.type, OWL.Class))
            g.add((concept_class, RDFS.label, Literal(i["concept"])))
            g.add((concept_class, RDFS.isDefinedBy, ontology))
            known.setdefault(i["concept"].lower(), concept_class)
        if concept_class not in declared:
            declared.add(concept_class)
        node = URIRef(BASE + "inst_" + slug(i["concept"]) + "_" + slug(i["label"]))
        instance_node[i["instance_id"]] = node
        g.add((node, RDF.type, OWL.NamedIndividual))
        g.add((node, RDF.type, concept_class))
        g.add((node, RDFS.label, Literal(i["label"])))
        source = (i.get("source") or "").lower()
        standing = "inferred" if ("prose" in source or source.startswith("llm")) \
            else "observed"
        g.add((node, LB.standing, Literal(standing)))

    # The graph, not just the nodes: observed relationships between individuals.
    for edge in _inst.edges(store, limit=100000):
        subject = instance_node.get(edge["subject_id"])
        obj = instance_node.get(edge["object_id"])
        if subject is None or obj is None:
            continue
        predicate = URIRef(BASE + "rel_" + slug(edge["predicate"]))
        g.add((predicate, RDF.type, OWL.ObjectProperty))
        g.add((predicate, RDFS.label, Literal(edge["predicate"])))
        g.add((subject, predicate, obj))
        g.add((subject, LB.standing, Literal("observed")))
        g.add((obj, LB.standing, Literal("observed")))

    for p in rows["properties"]:
        if accepted and p["standing"] != "accepted" \
                and p["label"].lower() not in key_labels:
            continue
        node = URIRef(BASE + "prop_" + slug(p["label"]))
        g.add((node, RDF.type, OWL.DatatypeProperty))
        g.add((node, RDFS.label, Literal(p["label"])))
        xsd = _xsd_for(store.data_type_for(p["candidate_id"]))
        if xsd is not None:
            g.add((node, RDFS.range, xsd))
        if p["definition"]:
            g.add((node, SKOS.definition, Literal(_t(p["definition"]))))
        # A column holds at most one value per row: functional by construction.
        g.add((node, RDF.type, OWL.FunctionalProperty))
        count += 1

    for r in rows["relations"]:
        if accepted and r["standing"] != "accepted":
            continue
        parts = _relation_parts(r["label"])
        if not parts:
            continue
        subject, predicate, obj = parts
        node = URIRef(BASE + "rel_" + slug(r["label"]))
        g.add((node, RDF.type, OWL.ObjectProperty))
        g.add((node, RDFS.label, Literal(r["label"])))
        if iri(subject) in declared and iri(obj) in declared:
            g.add((node, RDFS.domain, iri(subject)))
            g.add((node, RDFS.range, iri(obj)))
        else:
            # A junction/unknown endpoint is not a declared class in this
            # module. Omit domain/range rather than emit a dangling axiom.
            g.add((node, LB.endpointUnresolved, Literal(f"{subject} -> {obj}")))
        g.add((node, LB.predicate, Literal(predicate)))
        count += 1
    return g, count


def export_owl(store: Store, out: Path) -> dict:
    counts = {}
    for accepted, name in ((False, "ontology-candidate.ttl"),
                           (True, "ontology-accepted.ttl")):
        g, n = _owl_graph(store, accepted)
        profile = _owl_profile(g)
        if profile:
            # claimed only when every construct used is permitted by the profile
            ontology = URIRef(BASE + ("accepted" if accepted else "candidate"))
            g.add((ontology, DCTERMS["conformsTo"], URIRef(profile)))
        g.serialize(destination=str(out / name), format="turtle")
        counts[name] = n
    return counts


def export_rdfs(store: Store, out: Path) -> int:
    """A pure RDFS projection: classes, the class hierarchy, typed properties
    with domain and range, labels, comments, and the model they are defined by.

    No OWL axioms and no SHACL constraints. Useful for consumers that speak only
    RDFS, and as a check on what survives without the OWL layer.
    """
    g = Graph()
    g.bind("rdfs", RDFS)
    g.bind("rdf", RDF)
    g.bind("lb", LB)

    model = URIRef(BASE + "rdfs-model")
    g.add((model, RDF.type, RDFS.Resource))
    g.add((model, RDFS.label, Literal("Ledbetter RDFS projection")))
    _model_metadata(
        g, model, "Ledbetter RDFS projection",
        "Classes, the class hierarchy, and typed properties as plain RDFS.",
        "rdfs")

    rows = _rows(store)
    declared: set = set()
    by_label: dict[str, URIRef] = {}
    count = 0

    def declare_class(label: str, definition: str | None) -> None:
        nonlocal count
        node = iri(label)
        by_label.setdefault((label or "").lower(), node)
        if node in declared:
            return
        declared.add(node)
        g.add((node, RDF.type, RDFS.Class))
        g.add((node, RDFS.label, Literal(label)))
        g.add((node, RDFS.isDefinedBy, model))
        if definition:
            g.add((node, RDFS.comment, Literal(_t(definition))))
        count += 1

    for c in rows["classes"]:
        declare_class(c["label"], c["definition"])

    # The registry is the ontology: include governed concepts even when no
    # candidate class of that name exists.
    from .ontology import concepts as _concepts, predicates as _predicates
    for concept in _concepts(store):
        declare_class(concept["label"], concept.get("definition"))

    # Class hierarchy: prose/code is-a, only between declared classes.
    from . import taxonomy as _taxonomy
    for link in _taxonomy.build(store)["links"]:
        child = by_label.get((link["child"] or "").lower())
        parent = by_label.get((link["parent"] or "").lower())
        if child and parent and child != parent:
            g.add((child, RDFS.subClassOf, parent))

    for p in rows["properties"]:
        node = URIRef(BASE + "prop_" + slug(p["label"]))
        g.add((node, RDF.type, RDF.Property))
        g.add((node, RDFS.label, Literal(p["label"])))
        g.add((node, RDFS.isDefinedBy, model))
        xsd = _xsd_for(store.data_type_for(p["candidate_id"]))
        if xsd is not None:
            g.add((node, RDFS.range, xsd))
        if p["definition"]:
            g.add((node, RDFS.comment, Literal(_t(p["definition"]))))
        count += 1

    def resolve_class(name: str) -> URIRef | None:
        return _resolve_in(by_label, name)

    # Governed predicates: object properties with domain and range.
    for predicate in _predicates(store):
        node = URIRef(BASE + "rel_" + slug(predicate["label"]))
        g.add((node, RDF.type, RDF.Property))
        g.add((node, RDFS.label, Literal(predicate["label"])))
        g.add((node, RDFS.isDefinedBy, model))
        subject = resolve_class(predicate["subject"])
        obj = resolve_class(predicate["object"])
        if subject is not None and subject in declared:
            g.add((node, RDFS.domain, subject))
        if obj is not None and obj in declared:
            g.add((node, RDFS.range, obj))
        count += 1

    for r in rows["relations"]:
        parts = _relation_parts(r["label"])
        if not parts:
            continue
        subject, predicate, obj = parts
        node = URIRef(BASE + "rel_" + slug(r["label"]))
        g.add((node, RDF.type, RDF.Property))
        g.add((node, RDFS.label, Literal(r["label"])))
        g.add((node, RDFS.isDefinedBy, model))
        subject_node = resolve_class(subject)
        object_node = resolve_class(obj)
        if subject_node is not None and subject_node in declared:
            g.add((node, RDFS.domain, subject_node))
        if object_node is not None and object_node in declared:
            g.add((node, RDFS.range, object_node))
        count += 1

    g.serialize(destination=str(out / "rdfs.ttl"), format="turtle")
    return count

def export_rdfxml(store: Store, out: Path) -> dict:
    """Serialize the OWL modules as RDF/XML for Protégé-style consumers."""
    counts = {}
    for accepted, name in ((False, "ontology-candidate.rdf"),
                           (True, "ontology-accepted.rdf")):
        g, n = _owl_graph(store, accepted)
        g.serialize(destination=str(out / name), format="xml")
        counts[name] = n
    return counts


def export_nt(store: Store, out: Path) -> int:
    """Line-based N-Triples of the candidate module.

    Blank nodes are canonicalized first: rdflib assigns random labels, which
    made two exports of an unchanged register differ byte for byte and broke
    any diff against a checked-in export.
    """
    from rdflib.compare import to_canonical_graph

    g, n = _owl_graph(store, False)
    canonical = to_canonical_graph(g)
    # N-Triples is order-insensitive. rdflib's serializer is not, so sort the
    # statements: two exports of one register must be byte-identical.
    text = canonical.serialize(format="nt")
    statements = sorted(line for line in text.splitlines() if line.strip())
    (out / "graph.nt").write_text(chr(10).join(statements) + chr(10),
                                  encoding="utf-8")
    return n


# ---------------------------------------------------------------------
# SHACL
# ---------------------------------------------------------------------
def export_shacl(store: Store, out: Path) -> int:
    """Shapes for two audiences, kept apart:

    * enforced shapes come from accepted rules (the same compiler validation
      uses, so the exported contract and the enforced contract cannot drift);
    * candidate shapes come from schema evidence (enums, CHECKs, column types,
      predicate ranges) and carry sh:severity sh:Warning plus a message saying
      they are not yet enforced.
    """
    EX = Namespace(BASE)
    g = Graph()
    g.bind("sh", SH)
    g.bind("skos", SKOS)
    g.bind("owl", OWL)
    g.bind("lb", LB)
    g.bind("ex", EX)

    # 1. Enforced: accepted rules, compiled once by guardrails.
    from . import guardrails as _gr
    enforced, meta = _gr.compile_all(store)
    for triple in enforced:
        g.add(triple)
    count = len(meta)

    shapes_graph = URIRef(BASE + "shapes")
    g.add((shapes_graph, RDF.type, OWL.Ontology))
    g.add((shapes_graph, RDFS.label, Literal("Ledbetter SHACL shapes")))
    _model_metadata(
        g, shapes_graph, "Ledbetter SHACL shapes",
        "Enforced constraints from accepted rules, plus candidate constraints "
        "from schema evidence marked as warnings.", "shacl")
    count += 1

    # 2. Ontology metadata: every exported class carries a label.
    meta_shape = URIRef(BASE + "OntologyClassShape")
    g.add((meta_shape, RDF.type, SH.NodeShape))
    g.add((meta_shape, SH.targetClass, OWL.Class))
    g.add((meta_shape, SH.severity, SH.Violation))
    g.add((meta_shape, SH.message, Literal(
        "An exported class must carry exactly one label.")))
    meta_prop = URIRef(str(meta_shape) + "_label")
    g.add((meta_shape, SH.property, meta_prop))
    g.add((meta_prop, SH.path, RDFS.label))
    g.add((meta_prop, SH.minCount, Literal(1, datatype=XSD.integer)))
    g.add((meta_prop, SH.maxCount, Literal(1, datatype=XSD.integer)))
    count += 1

    from .relrules import _tables as _table_map
    from .ontology import concepts as _concepts
    rows = _rows(store)
    tables = _table_map(store)
    known_classes = {c["label"].lower(): iri(c["label"]) for c in rows["classes"]}
    for concept in _concepts(store):
        known_classes.setdefault(concept["label"].lower(), iri(concept["label"]))

    def resolved_target(name: str):
        """The declared class a shape targets, or None. Never a dangling IRI."""
        return _resolve_in(known_classes, name)

    def candidate(shape, target, prop, message):
        g.add((shape, RDF.type, SH.NodeShape))
        g.add((shape, SH.targetClass, target))
        g.add((shape, SH.severity, SH.Warning))
        g.add((shape, SH.message, Literal(message)))
        g.add((shape, SH.property, prop))
        return prop

    # 3. Every table is a class whose instances need a label (enforced only for
    #    accepted concepts; candidates are warnings).
    declared_labels = set()
    for c in _rows(store)["classes"]:
        shape = URIRef(BASE + "shape_" + slug(c["label"]))
        prop = URIRef(str(shape) + "_label")
        g.add((shape, RDF.type, SH.NodeShape))
        g.add((shape, SH.targetClass, iri(c["label"])))
        g.add((shape, SH.severity, SH.Violation))
        g.add((shape, SH.message, Literal(
            "A " + c["label"] + " must carry exactly one label.")))
        g.add((shape, SH.property, prop))
        g.add((prop, SH.path, RDFS.label))
        g.add((prop, SH.minCount, Literal(1, datatype=XSD.integer)))
        g.add((prop, SH.maxCount, Literal(1, datatype=XSD.integer)))
        declared_labels.add(c["label"].lower())
        count += 1

    from .ontology import concepts as _concepts, predicates as _predicates
    for concept in _concepts(store):
        if concept["label"].lower() in declared_labels:
            continue
        shape = URIRef(BASE + "shape_" + slug(concept["label"]))
        prop = URIRef(str(shape) + "_label")
        g.add((shape, RDF.type, SH.NodeShape))
        g.add((shape, SH.targetClass, iri(concept["label"])))
        g.add((shape, SH.severity, SH.Violation))
        g.add((shape, SH.message, Literal(
            "A " + concept["label"] + " must carry exactly one label.")))
        g.add((shape, SH.property, prop))
        g.add((prop, SH.path, RDFS.label))
        g.add((prop, SH.minCount, Literal(1, datatype=XSD.integer)))
        g.add((prop, SH.maxCount, Literal(1, datatype=XSD.integer)))
        count += 1

    # 4. Candidate column constraints: datatype, numeric bounds, allowed values.
    from .relrules import rules as _relrules
    inventory = _relrules(store)
    # Each column has its own property; a shape must constrain that property,
    # not one shared path per table (two columns would contradict each other).
    column_props: dict[tuple[str, str], URIRef] = {}
    for row in rows["properties"]:
        label = row["label"] or ""
        if "." in label:
            table_part, column_part = label.split(".", 1)
            column_props[(slug(table_part).lower(),
                          slug(column_part).lower())] = URIRef(
                BASE + "prop_" + slug(label))

    def column_path(table_name: str, column: str) -> URIRef | None:
        return column_props.get((slug(table_name).lower(),
                                 slug(column).lower()))
    for table_name, table in tables.items():
        for column in table["columns"]:
            name = column["name"]
            xsd = _xsd_for(column.get("type"))
            if xsd is None:
                continue
            value_path = column_path(table_name, name)
            if value_path is None:
                continue
            target = resolved_target(table_name)
            if target is None:
                continue
            shape = URIRef(BASE + "sh_col_" + slug(table_name) + "_" + slug(name))
            prop = candidate(
                shape, target,
                URIRef(str(shape) + "_v"),
                f"Candidate constraint: {table_name}.{name} should be {column.get('type')}.")
            g.add((prop, SH.path, value_path))
            g.add((prop, SH.datatype, xsd))
            count += 1

    numeric = []
    for check in inventory.get("checks", []):
        expression = (check.get("expression") or "").strip()
        found = re.findall(
            r"(<=|>=|<|>|=)\s*(-?\d+(?:\.\d+)?)", expression)
        if not found:
            continue
        numeric.append((check, found))
    for check, found in numeric:
        check_path = column_path(check["table"], check["column"])
        if check_path is None:
            continue
        target = resolved_target(check["table"])
        if target is None:
            continue
        shape = URIRef(BASE + "sh_chk_" + slug(check["table"]) + "_"
                       + slug(check["column"]))
        prop = candidate(
            shape, target, URIRef(str(shape) + "_v"),
            f"Candidate constraint: {check['table']}.{check['column']} must "
            f"satisfy {check.get('expression')}.")
        g.add((prop, SH.path, check_path))
        for operator, number in found:
            literal = Literal(float(number) if "." in number else int(number))
            if operator in (">=", ">"):
                key = SH.minInclusive if operator == ">=" else SH.minExclusive
                g.add((prop, key, literal))
            elif operator in ("<=", "<"):
                key = SH.maxInclusive if operator == "<=" else SH.maxExclusive
                g.add((prop, key, literal))
            else:
                g.add((prop, SH.minInclusive, literal))
                g.add((prop, SH.maxInclusive, literal))
        count += 1

    for enum in inventory.get("enums", []):
        values = enum.get("values") or []
        if not values:
            continue
        enum_path = column_path(enum["table"], enum["column"])
        if enum_path is None:
            continue
        target = resolved_target(enum["table"])
        if target is None:
            continue
        shape = URIRef(BASE + "sh_enum_" + slug(enum["table"]) + "_"
                       + slug(enum["column"]))
        prop = candidate(
            shape, target, URIRef(str(shape) + "_v"),
            f"Candidate constraint: {enum['table']}.{enum['column']} should be "
            f"one of {', '.join(str(v) for v in values[:5])}.")
        g.add((prop, SH.path, enum_path))
        head = rdf_list(g, [Literal(str(value)) for value in values])
        if head is not None:
            g.add((prop, SH["in"], head))
        count += 1

    # 5. Candidate object-property ranges from the governed predicates.
    for pred in _predicates(store):
        shape = URIRef(BASE + "sh_rel_" + slug(pred["label"]) + "_"
                       + slug(pred["subject"]) + "_" + slug(pred["object"]))
        prop = candidate(
            shape, iri(pred["subject"]), URIRef(str(shape) + "_v"),
            f"Candidate constraint: {pred['subject']} {pred['label']} "
            f"{pred['object']} — the value must be a {pred['object']}.")
        g.add((prop, SH["class"], iri(pred["object"])))
        g.add((prop, SH.path, URIRef(BASE + "rel_" + slug(pred["label"]))))
        g.add((prop, SH.nodeKind, SH.IRI))
        count += 1

    g.serialize(destination=str(out / "shapes.ttl"), format="turtle")
    return count

def _cypher_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("'", "\\'")


def _cypher_label(text: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in (text or ""))
    cleaned = cleaned.strip("_") or "Node"
    return cleaned[:1].upper() + cleaned[1:]


def _cypher_type(text: str) -> str:
    return _cypher_label(text).upper()


def export_cypher(store: Store, out: Path) -> int:
    rows = _rows(store)
    lines = [
        "// Ledbetter projection — generated, not a source of truth.",
        "CREATE CONSTRAINT lb_class_name IF NOT EXISTS "
        "FOR (c:OntologyClass) REQUIRE c.name IS UNIQUE;",
        "CREATE CONSTRAINT lb_relation_name IF NOT EXISTS "
        "FOR (r:OntologyRelation) REQUIRE r.label IS UNIQUE;",
    ]
    n = 0
    for c in rows["classes"]:
        lines.append(
            "MERGE (:OntologyClass {name: '%s', standing: '%s', extractor: '%s'});"
            % (_cypher_escape(c["label"]), c["standing"], _cypher_escape(c["extractor"])))
        n += 1
    # the instance graph: nodes a person can actually query, and their links
    from . import instances as _inst
    lines.append("CREATE CONSTRAINT lb_individual_id IF NOT EXISTS "
                 "FOR (n:Individual) REQUIRE n.lb_id IS UNIQUE;")
    individual_ids = set()
    for i in _inst.instances(store, limit=None):
        lines.append(
            "MERGE (n:Individual:%s {lb_id: '%s'}) SET n.name = '%s';"
            % (_cypher_label(i["concept"]), _cypher_escape(i["instance_id"]),
               _cypher_escape(i["label"])))
        individual_ids.add(i["instance_id"])
        n += 1
    for edge in _inst.edges(store, limit=100000):
        if edge["subject_id"] not in individual_ids or \
                edge["object_id"] not in individual_ids:
            continue
        lines.append(
            "MATCH (a:Individual {lb_id: '%s'}), (b:Individual {lb_id: '%s'}) "
            "MERGE (a)-[:%s]->(b);"
            % (_cypher_escape(edge["subject_id"]),
               _cypher_escape(edge["object_id"]),
               _cypher_type(edge["predicate"])))
        n += 1

    for r in rows["relations"]:
        parts = _relation_parts(r["label"])
        if parts:
            subject, predicate, obj = parts
            lines.append(
                "MATCH (a:OntologyClass {name: '%s'}), (b:OntologyClass {name: '%s'}) "
                "MERGE (a)-[:RELATED {predicate: '%s'}]->(b);"
                % (_cypher_escape(subject), _cypher_escape(obj),
                   _cypher_escape(predicate)))
        else:
            lines.append(
                "MERGE (:OntologyRelation {label: '%s', standing: '%s'});"
                % (_cypher_escape(r["label"]), r["standing"]))
        n += 1
    (out / "graph.cypher").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return n


# ---------------------------------------------------------------------
# SQLite typed store
# ---------------------------------------------------------------------
def export_sqlite(store: Store, out: Path) -> int:
    path = out / "ontology.db"
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(path)
    conn.executescript(
        """CREATE TABLE class (
             class_id TEXT PRIMARY KEY, name TEXT NOT NULL, standing TEXT NOT NULL,
             definition TEXT, extractor TEXT, source TEXT, selector TEXT, quote TEXT);
           CREATE TABLE property (
             property_id TEXT PRIMARY KEY, class_name TEXT, name TEXT, data_type TEXT,
             definition TEXT, source TEXT, selector TEXT, quote TEXT);
           CREATE TABLE relation (
             relation_id TEXT PRIMARY KEY, subject TEXT, predicate TEXT, object TEXT,
             label TEXT, standing TEXT NOT NULL, source TEXT, selector TEXT, quote TEXT);
           CREATE TABLE definition (
             term TEXT, definition TEXT, holder TEXT, asserted_at TEXT,
             valid_from TEXT, valid_until TEXT, standing TEXT, scope TEXT);
           CREATE TABLE concept (
             concept_id TEXT PRIMARY KEY, label TEXT, kind TEXT, status TEXT,
             definition TEXT, domain TEXT, version INTEGER);
           CREATE TABLE predicate (
             predicate_id TEXT PRIMARY KEY, label TEXT, subject TEXT, object TEXT,
             status TEXT, evidence TEXT, source TEXT, version INTEGER);
           CREATE TABLE rule (
             rule_id TEXT PRIMARY KEY, statement TEXT, kind TEXT, subject TEXT,
             status TEXT, source TEXT, version INTEGER);
           CREATE TABLE instance (
             instance_id TEXT PRIMARY KEY, concept TEXT, label TEXT, source TEXT);
           CREATE TABLE instance_edge (
             edge_id TEXT PRIMARY KEY, subject_id TEXT, predicate TEXT,
             object_id TEXT);
           CREATE TABLE axiom (
             axiom_id TEXT PRIMARY KEY, kind TEXT, subject TEXT, object TEXT,
             statement TEXT, status TEXT, source TEXT);
           CREATE INDEX idx_class_name ON class(name);
           CREATE INDEX idx_relation_subject ON relation(subject);
           CREATE INDEX idx_definition_term ON definition(term);"""
    )
    rows = _rows(store)
    for c in rows["classes"]:
        p = _prov(store, c["candidate_id"])
        conn.execute("INSERT OR REPLACE INTO class VALUES (?,?,?,?,?,?,?,?)",
                     (slug(c["label"]), c["label"], c["standing"], _t(c["definition"]),
                      c["extractor"], p.get("source"), str(p.get("selector") or ""),
                      _t(p.get("quote"))))
    for p in rows["properties"]:
        prov = _prov(store, p["candidate_id"])
        cls, _, name = p["label"].partition(".")
        conn.execute("INSERT OR REPLACE INTO property VALUES (?,?,?,?,?,?,?,?)",
                     (slug(p["label"]), cls, name or p["label"],
                      store.data_type_for(p["candidate_id"]),
                      _t(p["definition"]), prov.get("source"),
                      str(prov.get("selector") or ""), _t(prov.get("quote"))))
    for r in rows["relations"]:
        prov = _prov(store, r["candidate_id"])
        parts = _relation_parts(r["label"])
        subject, predicate, obj = parts if parts else ("", "", "")
        conn.execute("INSERT OR REPLACE INTO relation VALUES (?,?,?,?,?,?,?,?,?)",
                     (slug(r["label"]), subject, predicate, obj, r["label"],
                      r["standing"], prov.get("source"),
                      str(prov.get("selector") or ""), _t(prov.get("quote"))))
    for d in store.definition_claims():
        conn.execute("INSERT INTO definition VALUES (?,?,?,?,?,?,?,?)",
                     (d["term"], _t(d["definition"]), d["holder"], d["asserted_at"],
                      d["valid_from"], d["valid_until"], d["standing"], d["scope"]))
    for row in store.conn.execute(
            """SELECT concept_id, label, kind, status, definition, domain, version
               FROM concept"""):
        conn.execute("INSERT OR REPLACE INTO concept VALUES (?,?,?,?,?,?,?)",
                     tuple(row))
    for row in store.conn.execute(
            """SELECT predicate_id, label, subject, object, status, evidence,
                      source, version FROM predicate"""):
        conn.execute("INSERT OR REPLACE INTO predicate VALUES (?,?,?,?,?,?,?,?)",
                     tuple(row))
    for row in store.conn.execute(
            """SELECT rule_id, statement, kind, subject, status, source, version
               FROM rule"""):
        conn.execute("INSERT OR REPLACE INTO rule VALUES (?,?,?,?,?,?,?)",
                     tuple(row))
    for row in store.conn.execute(
            "SELECT instance_id, concept, label, source FROM instance"):
        conn.execute("INSERT OR REPLACE INTO instance VALUES (?,?,?,?)", tuple(row))
    for row in store.conn.execute(
            "SELECT edge_id, subject_id, predicate, object_id FROM instance_edge"):
        conn.execute("INSERT OR REPLACE INTO instance_edge VALUES (?,?,?,?)",
                     tuple(row))
    from . import axioms as _axioms
    for row in _axioms.axioms(store, include_deprecated=True):
        conn.execute("INSERT OR REPLACE INTO axiom VALUES (?,?,?,?,?,?,?)",
                     (row["axiom_id"], row["kind"], row["subject"], row["object"],
                      row["statement"], row["status"], row["source"]))
    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM class").fetchone()[0]
    conn.close()
    return count


# ---------------------------------------------------------------------
# JSON-LD and CSV review pack
# ---------------------------------------------------------------------
def export_jsonld(store: Store, out: Path) -> int:
    rows = _rows(store)
    doc = {
        "@context": {
            "skos": "http://www.w3.org/2004/02/skos/core#",
            "owl": "http://www.w3.org/2002/07/owl#",
            "lb": "https://ledbetter.local/vocab#",
            "label": "skos:prefLabel",
            "definition": "skos:definition",
            "standing": "lb:standing",
        },
        "@graph": [],
    }
    for c in rows["classes"]:
        prov = _prov(store, c["candidate_id"])
        doc["@graph"].append({
            "@id": BASE + slug(c["label"]), "@type": "owl:Class",
            "label": c["label"], "definition": _t(c["definition"]),
            "standing": c["standing"], "lb:source": prov.get("source"),
            "lb:selector": str(prov.get("selector") or ""),
            "lb:quote": _t(prov.get("quote")),
        })
    (out / "jsonld.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return len(doc["@graph"])


def export_csv(store: Store, out: Path) -> int:
    rows = _rows(store)
    path = out / "review.csv"
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["kind", "label", "standing", "definition",
                         "source", "selector", "quote"])
        n = 0
        for group in ("classes", "properties", "relations", "others"):
            for c in rows[group]:
                p = _prov(store, c["candidate_id"])
                writer.writerow([_safe_cell(value) for value in (
                    c["kind"], c["label"], c["standing"], _t(c["definition"]),
                    p.get("source"), p.get("selector"), _t(p.get("quote")))])
                n += 1
    return n


def export_xlsx(store: Store, out: Path) -> int:
    from openpyxl import Workbook

    rows = _rows(store)
    wb = Workbook()
    ws = wb.active
    ws.title = "Candidates"
    ws.append(["kind", "label", "standing", "definition", "source", "selector", "quote"])
    for group in ("classes", "properties", "relations", "others"):
        for c in rows[group]:
            p = _prov(store, c["candidate_id"])
            ws.append([c["kind"], c["label"], c["standing"], _t(c["definition"]),
                       p.get("source"), str(p.get("selector") or ""), _t(p.get("quote"))])

    conflicts = wb.create_sheet("Conflicts")
    conflicts.append(["term", "holder_a", "at_a", "holder_b", "at_b", "status"])
    for d in store.disagreements():
        conflicts.append([d["term"], d["holder_a"], d["at_a"],
                          d["holder_b"], d["at_b"], d["status"]])

    definitions = wb.create_sheet("Definitions")
    definitions.append(["term", "definition", "holder", "asserted_at", "standing"])
    for d in store.definition_claims():
        definitions.append([d["term"], _t(d["definition"]), d["holder"],
                            d["asserted_at"], d["standing"]])

    gaps = wb.create_sheet("Gaps")
    gaps.append(["kind", "subject", "reason"])
    for g in store.gaps():
        gaps.append([g["kind"], g["subject"], g["reason"]])

    for sheet in wb.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str):
                    cell.value = _safe_cell(cell.value)
    path = out / "review.xlsx"
    wb.save(path)
    return ws.max_row - 1


# ---------------------------------------------------------------------
# Declared loss
# ---------------------------------------------------------------------
def loss_report(store: Store, out: Path, counts: dict,
                redacted: bool = False) -> Path:
    classes = _rows(store)["classes"]
    without_definition = sum(1 for c in classes if not c["definition"])
    open_conflicts = store.conn.execute(
        "SELECT COUNT(*) FROM disagreement WHERE status='open'").fetchone()[0]
    gaps = store.conn.execute("SELECT COUNT(*) FROM gap_item").fetchone()[0]
    lines = [
        "# Declared loss",
        "",
        f"Export {_stamp()} · every projection drops something. This is the list.",
        "",
        "## What every projection drops",
        "- **Confidence and model provenance detail** — a single extractor string survives; "
        "the prompt, model version, and per-item rejection record stay in `llm-run.json`.",
        "- **Bitemporal time** — `valid_from`/`valid_until` live in SQLite only; RDF exports "
        "do not encode temporal validity.",
        "- **Review events** — actor, rationale, and scope are not projected to RDF/Cypher.",
        "- **Conflict status** — an open disagreement is not represented; both definitions "
        "travel as separate claims.",
        "- **Evidence multiplicity** — each candidate exports one quote; additional spans stay "
        "in `studio.db`.",
    ]
    if redacted:
        lines.append(
            "- **PII redaction** — email addresses and phone numbers in exported text were "
            "replaced with `[EMAIL]`/`[PHONE]`; exported quotes are no longer verbatim. "
            "The unredacted text remains in `studio.db`.")
    lines += [
        "",
        "## Per format",
        f"- **SKOS** ({counts.get('skos', 0)} concepts) — drops properties, relations, "
        "constraints, and the standing ladder beyond an annotation.",
        f"- **OWL** ({counts.get('owl_candidate', 0)} candidate / {counts.get('owl_accepted', 0)} "
        "accepted axioms) — drops SHACL constraints and conflict state; candidate and accepted "
        "are separate modules by design. Relations whose endpoint is not a declared class omit "
        "rdfs:domain/range and are marked lb:endpointUnresolved.",
        f"- **RDFS** ({counts.get('rdfs', 0)} classes/properties) — class/property/domain/range "
        "only; drops OWL axioms, SHACL constraints, and conflict state.",
        f"- **RDF/XML** ({counts.get('rdfxml_candidate', 0)} candidate / "
        f"{counts.get('rdfxml_accepted', 0)} accepted axioms) — the same OWL graph in "
        "RDF/XML syntax for Protégé-style tools; no additional semantics.",
        f"- **N-Triples** ({counts.get('nt', 0)} axioms) — line-based candidate graph; "
        "no named graphs or compression.",
        f"- **SHACL** ({counts.get('shacl', 0)} shapes) — validates labels only; it does not "
        "prove definitions are true or current.",
        f"- **Cypher** ({counts.get('cypher', 0)} nodes/edges) — drops datatype properties and "
        "evidence quotes; relation endpoints are unresolved where the label could not be parsed.",
        f"- **SQLite** ({counts.get('sqlite', 0)} classes) — keeps provenance and definitions; "
        "drops RDF semantics and inference.",
        f"- **JSON-LD** ({counts.get('jsonld', 0)} nodes) — a web interchange view, not the store.",
        f"- **CSV review pack** ({counts.get('csv', 0)} rows) — flat triage only; no hierarchy.",
        f"- **XLSX review pack** ({counts.get('xlsx', 0)} rows) — same flat triage as CSV, "
        "with sheets for conflicts, definitions, and gaps.",
        "",
        "## Residual state",
        f"- Classes without a written definition: {without_definition}",
        f"- Open definition conflicts kept unresolved: {open_conflicts}",
        f"- Gap items in the register: {gaps}",
        "- Unresolved terms are gaps, not guesses.",
        "",
    ]

    # Axioms the register supports but the export could not state, because an
    # endpoint is not an exported class. Declared, never silent.
    from .ontology import concepts as _all_concepts
    known_labels = {c["label"].lower() for c in classes}
    known_labels |= {c["label"].lower()
                     for c in _all_concepts(store, include_deprecated=True)}
    dropped_equivalence = [
        (a, b) for a, b in _equivalent_pairs(store)
        if a.lower() not in known_labels and b.lower() not in known_labels]
    dropped_disjoint = [
        (a, b) for a, b in _disjoint_pairs(store)
        if a.lower() not in known_labels or b.lower() not in known_labels]
    if dropped_equivalence or dropped_disjoint:
        lines.append("## OWL axioms not emitted")
        lines.append("")
    if dropped_equivalence:
        lines.append(
            f"- **{len(dropped_equivalence)} accepted equivalence(s)** could not "
            "become `owl:equivalentClass`: an endpoint is not an exported class. "
            "Resolve them as concepts first.")
        for a, b in dropped_equivalence[:10]:
            lines.append(f"  - {a} = {b}")
        lines.append("")
    if dropped_disjoint:
        lines.append(
            f"- **{len(dropped_disjoint)} disjointness assertion(s)** could not "
            "become `owl:disjointWith`: an endpoint is not an exported class.")
        for a, b in dropped_disjoint[:10]:
            lines.append(f"  - {a} vs {b}")
        lines.append("")

    path = out / "loss-report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    if not path.read_text(encoding="utf-8").strip():
        raise RuntimeError("empty loss report; export refused")
    return path


# ---------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------
def export_dataset(store: Store, out: Path) -> int:
    """Describe the bundle as a dataset (DCAT) and a linked-data source (VoID),
    so a consumer can tell what it has before reading it."""
    g = Graph()
    g.bind("dcterms", DCTERMS)
    g.bind("void", VOID)
    g.bind("dcat", DCAT)
    dataset = URIRef(BASE + "dataset")
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    g.add((dataset, RDF.type, DCAT.Dataset))
    g.add((dataset, RDF.type, VOID.Dataset))
    g.add((dataset, DCTERMS["title"], Literal("Ledbetter register export")))
    g.add((dataset, DCTERMS["description"], Literal(
        "Projection of the claim register. Every term carries its evidence; "
        "nothing is asserted without a source, a locator, and a quote.")))
    g.add((dataset, DCTERMS["issued"], Literal(stamp, datatype=XSD.dateTime)))
    g.add((dataset, DCTERMS["modified"], Literal(stamp, datatype=XSD.dateTime)))
    g.add((dataset, DCTERMS["license"], Literal("Apache-2.0")))
    g.add((dataset, DCTERMS["publisher"], Literal("Ledbetter Workbench")))
    g.add((dataset, DCTERMS["conformsTo"], URIRef(CONFORMS["owl"])))
    g.add((dataset, DCTERMS["conformsTo"], URIRef(CONFORMS["skos"])))
    g.add((dataset, DCTERMS["conformsTo"], URIRef(CONFORMS["shacl"])))

    from .ontology import concepts as _concepts, predicates as _predicates
    classes = len(_concepts(store, include_deprecated=True))
    properties = len(_predicates(store, include_deprecated=True))
    triples = 0
    for path in sorted(out.glob("*.ttl")):
        if path.name == "dataset.ttl":
            continue
        try:
            parsed = Graph()
            parsed.parse(path, format="turtle")
            triples += len(parsed)
        except Exception:  # noqa: BLE001 - a broken file is reported elsewhere
            continue
    g.add((dataset, VOID.classes, Literal(classes, datatype=XSD.integer)))
    g.add((dataset, VOID.properties, Literal(properties, datatype=XSD.integer)))
    g.add((dataset, VOID.triples, Literal(triples, datatype=XSD.integer)))

    for name, media, standard in (("skos.ttl", "text/turtle", "skos"),
                                  ("ontology-candidate.ttl", "text/turtle", "owl"),
                                  ("ontology-accepted.ttl", "text/turtle", "owl"),
                                  ("rdfs.ttl", "text/turtle", "rdfs"),
                                  ("shapes.ttl", "text/turtle", "shacl"),
                                  ("provenance.ttl", "text/turtle", None),
                                  ("jsonld.json", "application/ld+json", None)):
        if not (out / name).exists():
            continue
        distribution = URIRef(str(dataset) + "#" + slug(name))
        g.add((distribution, RDF.type, DCAT.Distribution))
        g.add((distribution, DCTERMS["format"], Literal(media)))
        g.add((distribution, DCAT.downloadURL, URIRef(name)))
        if standard:
            g.add((distribution, DCTERMS["conformsTo"], URIRef(CONFORMS[standard])))
        g.add((dataset, DCAT.distribution, distribution))

    g.serialize(destination=str(out / "dataset.ttl"), format="turtle")
    return len(g)


def _run_export(store: Store, out_dir: str | Path = "dist",
               formats: list[str] | None = None,
               redact: bool = False) -> dict:
    selected = formats or list(FORMATS)
    unknown = [f for f in selected if f not in FORMATS]
    if unknown:
        raise ValueError(f"unknown format(s): {', '.join(unknown)}")
    final_out = Path(out_dir)
    # Export into a staging directory. A failure halfway leaves the previous
    # bundle intact instead of a half-new one that looks complete.
    out = final_out.parent / ("." + final_out.name + ".exporting")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    counts: dict = {}

    from .privacy import redact as redact_text
    token = _REDACTOR.set(redact_text if redact else _IDENTITY)
    try:
        if "skos" in selected:
            counts["skos"] = export_skos(store, out)
            if _SKOS_COLLISIONS:
                counts["skos_label_collisions"] = len(_SKOS_COLLISIONS)
        if "owl" in selected:
            owl = export_owl(store, out)
            counts["owl_candidate"] = owl["ontology-candidate.ttl"]
            counts["owl_accepted"] = owl["ontology-accepted.ttl"]
        if "rdfs" in selected:
            counts["rdfs"] = export_rdfs(store, out)
        if "rdfxml" in selected:
            rdfxml = export_rdfxml(store, out)
            counts["rdfxml_candidate"] = rdfxml["ontology-candidate.rdf"]
            counts["rdfxml_accepted"] = rdfxml["ontology-accepted.rdf"]
        if "nt" in selected:
            counts["nt"] = export_nt(store, out)
        if "shacl" in selected:
            counts["shacl"] = export_shacl(store, out)
        if "cypher" in selected:
            counts["cypher"] = export_cypher(store, out)
        if "sqlite" in selected:
            counts["sqlite"] = export_sqlite(store, out)
        if "jsonld" in selected:
            counts["jsonld"] = export_jsonld(store, out)
        if "csv" in selected:
            counts["csv"] = export_csv(store, out)
        if "xlsx" in selected:
            counts["xlsx"] = export_xlsx(store, out)
    finally:
        _REDACTOR.reset(token)

    loss = loss_report(store, out, counts, redacted=redact)
    from .domainexport import write_domain_bundles
    domain_bundles = write_domain_bundles(store, out / "domains")
    if domain_bundles:
        counts["domain_bundles"] = domain_bundles

    from .prov import write as write_provenance
    prov_path, prov_triples = write_provenance(store, out)
    counts["dataset"] = export_dataset(store, out)
    counts[f"{prov_path.name} (triples)"] = prov_triples

    manifest = {
        "exported_at": _stamp(),
        "formats": selected,
        "redacted": redact,
        "counts": counts,
        "loss_report": str(loss),
        "source_db": str(store.path),
        "note": "Projection of the claim register; not a new home.",
    }
    (out / "export-manifest.json").write_text(json.dumps(manifest, indent=2),
                                              encoding="utf-8")
    if not final_out.exists():
        os.replace(out, final_out)          # atomic on the same volume
    else:
        for item in out.iterdir():
            target = final_out / item.name
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
            shutil.move(str(item), str(target))
        out.rmdir()
    return manifest


def run_export(store: Store, out_dir: str | Path = "dist",
               formats: list[str] | None = None,
               redact: bool = False) -> dict:
    """Export, and leave no staging directory behind if it fails."""
    try:
        return _run_export(store, out_dir, formats, redact)
    except Exception:
        staging = Path(out_dir).parent / ("." + Path(out_dir).name + ".exporting")
        shutil.rmtree(staging, ignore_errors=True)
        raise
