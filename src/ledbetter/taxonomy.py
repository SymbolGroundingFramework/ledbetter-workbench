"""Taxonomy: the is-a hierarchy, kept distinct from other relationships.

A taxonomy captures only "is a kind of" — parent/child. It is not the whole
ontology; it is one relationship, made explicit. Sources: code inheritance
(class B(A)) and prose ("X is a kind of Y", "X is a type of Y"). Negated is-a
("X is not a Y") is a finding, not a link.
"""
from __future__ import annotations

import re

from .store import Store, uid

# The parent is greedy up to the end of the phrase; a non-greedy group stops at
# the first word boundary and turns "business unit" into "business".
# Strong forms state a taxonomy explicitly and may take a multiword parent.
_KIND_OF_STRONG = re.compile(
    r"\b([A-Z][A-Za-z0-9 ]{1,40}?)\s+"
    r"(?:is a kind of|is a type of|is a subclass of|is a class of)\s+"
    r"([A-Za-z][A-Za-z0-9 _\-]{1,40})", re.I)
# Plain "is a" is also a definition sentence ("a business unit is a company owned
# by ..."). Only accept it when the parent is a short noun phrase.
_KIND_OF_WEAK = re.compile(
    r"\b([A-Z][A-Za-z0-9 ]{1,40}?)\s+is an?\s+"
    r"([A-Za-z][A-Za-z0-9 _\-]{1,40})", re.I)
_WEAK_STOP = {"owned", "used", "employed", "by", "in", "for", "of", "with",
              "that", "which", "any", "the", "and", "or", "to", "from",
              # adjectives: "Northwind is a fictional company" is a definition
              "fictional", "real", "same", "different", "important",
              "possible", "likely", "required", "optional", "new", "old"}
_NEGATED = re.compile(
    r"\b([A-Z][A-Za-z0-9 ]{1,40}?)\s+is not an?\s+([A-Z][A-Za-z0-9 ]{1,40}?)\b", re.I)
# Python: class Child(Base) — parentheses only; a colon opens the body and the
# next token is a field, not a parent. Java: extends. C#/C++: colon + a
# capitalized type name.
_INHERIT_PY = re.compile(r"\bclass\s+(\w+)\s*\(\s*([A-Za-z_]\w*)")
_INHERIT_EXTENDS = re.compile(
    r"\bclass\s+(\w+)\s+extends\s+([A-Za-z_]\w*)")
_INHERIT_COLON = re.compile(
    r"\bclass\s+(\w+)\s*:\s*(?:public\s+|private\s+|protected\s+)?"
    r"([A-Z][A-Za-z0-9_]*)")
_NOT_A_TYPE = {"int", "str", "float", "bool", "object", "void", "None"}


_NOT_A_PARENT = {"a", "an", "the", "also", "not", "part", "kind", "type",
                 "fictional", "real", "same", "different", "important",
                 "possible", "likely", "required", "optional"}
_IDENTIFIER = re.compile(r"_(id|no|num|cd|key|flag)$", re.I)


def _plausible_parent(term: str) -> bool:
    """A parent must look like a class, not an identifier or an adjective."""
    if not term or len(term) < 2:
        return False
    if term.lower() in _NOT_A_PARENT:
        return False
    if _IDENTIFIER.search(term):
        return False
    if re.fullmatch(r"[a-z_]+", term) and "_" in term:
        return False  # snake_case identifier, not a class name
    return True


def _clean(term: str) -> str:
    for article in ("a ", "an ", "the "):
        if term.lower().startswith(article):
            return term[len(article):].strip()
    return term.strip()


def from_prose(text: str) -> tuple[list[dict], list[dict]]:
    """(is-a links, negated is-a findings) from narrative text."""
    links, negated = [], []
    for m in _NEGATED.finditer(text):
        negated.append({"child": _clean(m.group(1)), "parent": _clean(m.group(2)),
                        "kind": "negated_is_a"})
    def usable(child: str, parent: str) -> bool:
        if not child or not parent or child.lower() == parent.lower():
            return False
        return _plausible_parent(child) and _plausible_parent(parent)

    for m in _KIND_OF_STRONG.finditer(text):
        child, parent = _clean(m.group(1)), _clean(m.group(2).rstrip(" .,;:"))
        if usable(child, parent):
            links.append({"child": child, "parent": parent, "kind": "is_a"})

    for m in _KIND_OF_WEAK.finditer(text):
        child, parent = _clean(m.group(1)), _clean(m.group(2).rstrip(" .,;:"))
        words = parent.split()
        if len(words) > 3 or any(w.lower() in _WEAK_STOP for w in words):
            continue        # a definition phrase, not a parent class
        if not usable(child, parent):
            continue
        # "Mount Everest is a mountain": Everest is an individual, not a
        # subclass of Mountain. Plain "is a" only states subsumption when the
        # subject is a common noun ("a feline is a mammal").
        kind = "instance_of" if _is_named_individual(child) else "is_a"
        links.append({"child": child, "parent": parent, "kind": kind})
    return links, negated


def _is_named_individual(text: str) -> bool:
    """True when every word is capitalized, e.g. Mount Everest, Acme Corp."""
    words = [w for w in (text or "").split() if w]
    if len(words) < 2:
        return False
    return all(w[:1].isupper() for w in words)


def from_code(text: str) -> list[dict]:
    """is-a links from real class inheritance, in the three common forms."""
    out, seen = [], set()
    for pattern in (_INHERIT_PY, _INHERIT_EXTENDS, _INHERIT_COLON):
        for match in pattern.finditer(text):
            child, parent = match.group(1), match.group(2)
            if parent in _NOT_A_TYPE or child == parent:
                continue
            key = (child.lower(), parent.lower())
            if key in seen:
                continue
            seen.add(key)
            out.append({"child": child, "parent": parent, "kind": "is_a"})
    return out


def build(store: Store) -> dict:
    """Assemble the taxonomy from prose and code sources."""
    links, negated = [], []
    for row in store.conn.execute(
            "SELECT display_name, uri, kind FROM source WHERE kind IN ('document','code','email')"):
        try:
            from pathlib import Path
            text = Path(row["uri"]).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if row["kind"] == "code":
            links.extend(from_code(text))
        else:
            p_links, p_neg = from_prose(text)
            links.extend(p_links)
            negated.extend(p_neg)
    # dedupe
    seen, unique = set(), []
    for link in links:
        key = (link["child"].lower(), link["parent"].lower())
        if key not in seen:
            seen.add(key)
            unique.append(link)

    # A link is asserted only when both endpoints are kinds the register knows.
    # Otherwise it is reported as unresolved rather than invented.
    from .ontology import concepts as _concepts
    vocabulary = {c["label"].lower()
                  for c in _concepts(store, include_deprecated=True)}
    for row in store.conn.execute("SELECT DISTINCT table_name FROM source_table"):
        vocabulary.add((row["table_name"] or "").lower())
    for row in store.conn.execute(
            "SELECT DISTINCT label FROM type_candidate WHERE kind='class'"):
        vocabulary.add((row["label"] or "").lower())

    def known(term: str) -> bool:
        low = (term or "").lower()
        return low in vocabulary or (low.endswith("s") and low[:-1] in vocabulary)

    # A single proper noun ("Everest is a mountain") is recognised at build time
    # by matching an existing instance label.
    instance_labels = {(row["label"] or "").lower()
                       for row in store.conn.execute("SELECT label FROM instance")}
    hierarchy, individual_links = [], []
    for link in unique:
        if link["kind"] == "instance_of" or (
                link["child"].lower() in instance_labels):
            individual_links.append(link)
        else:
            hierarchy.append(link)

    asserted = [l for l in hierarchy if known(l["child"]) and known(l["parent"])]
    unresolved = [l for l in hierarchy if not (known(l["child"]) and known(l["parent"]))]

    # An instance sentence becomes an ABox assertion: the named thing is typed by
    # its class. It never becomes rdfs:subClassOf.
    canonical = {c["label"].lower(): c["label"]
                 for c in _concepts(store, include_deprecated=True)}
    typed = []
    for link in individual_links:
        parent_label = canonical.get(link["parent"].lower())
        if parent_label is None:
            continue
        label = link["child"]
        exists = store.conn.execute(
            "SELECT 1 FROM instance WHERE lower(label)=?", (label.lower(),)).fetchone()
        if exists is None:
            store.conn.execute(
                """INSERT OR IGNORE INTO instance
                   (instance_id, concept, label, source, row_ref, created_at)
                   VALUES (?,?,?,?,?,datetime('now'))""",
                (uid("instance", "prose", parent_label, label.lower()),
                 parent_label, label, "inferred:prose", ""))
        typed.append({"name": label, "type": parent_label})
    store.conn.commit()
    return {"links": asserted, "unresolved": unresolved, "negated": negated,
            "instance_of": typed}


def descendants(links: list[dict], parent: str) -> list[str]:
    """Transitive closure: everything under `parent` in the is-a hierarchy."""
    children: dict[str, list[str]] = {}
    for link in links:
        children.setdefault(link["parent"].lower(), []).append(link["child"])
    out, stack, seen = [], [parent.lower()], set()
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        for child in children.get(current, []):
            out.append(child)
            stack.append(child.lower())
    return out


def ancestors(links: list[dict], child: str) -> list[str]:
    """Transitive closure upward: everything `child` is a kind of."""
    parents: dict[str, list[str]] = {}
    for link in links:
        parents.setdefault(link["child"].lower(), []).append(link["parent"])
    out, stack, seen = [], [child.lower()], set()
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        for parent in parents.get(current, []):
            out.append(parent)
            stack.append(parent.lower())
    return out


def cycles(links: list[dict]) -> list[list[str]]:
    """Is-a cycles: A isA B isA A breaks reasoning silently. Find them."""
    graph: dict[str, list[str]] = {}
    for link in links:
        graph.setdefault(link["child"].lower(), []).append(link["parent"].lower())
    found, stack, state = [], [], {}

    def visit(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for parent in graph.get(node, []):
            if state.get(parent) == 1:
                cycle = stack[stack.index(parent):] + [parent]
                found.append(cycle)
            elif state.get(parent) != 2:
                visit(parent)
        stack.pop()
        state[node] = 2

    for node in list(graph):
        if state.get(node) != 2:
            visit(node)
    return found
