"""The one IRI scheme for the register.

Every projection — OWL, SKOS, SHACL, Cypher, the knowledge graph, and SPARQL
queries — must address the same term with the same IRI, or a join across artifacts
silently returns nothing. This module is that single definition.
"""
from __future__ import annotations

import re

from rdflib import URIRef

BASE = "https://ledbetter.local/ontology#"


def slug(text: str) -> str:
    value = re.sub(r"[^A-Za-z0-9]+", "_", text or "").strip("_")
    return value or "unnamed"


def class_iri(label: str) -> URIRef:
    return URIRef(BASE + slug(label))


def rel_iri(label: str) -> URIRef:
    return URIRef(BASE + "rel_" + slug(label))


def prop_iri(label: str) -> URIRef:
    return URIRef(BASE + "prop_" + slug(label))


def inst_iri(concept: str, label: str) -> URIRef:
    return URIRef(BASE + "inst_" + slug(concept) + "_" + slug(label))
