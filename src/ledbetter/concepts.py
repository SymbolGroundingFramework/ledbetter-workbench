"""Canonical concepts: what the register says denotes one thing, and why.

A concept is a **view**, never a merge. Terms joined by a `sameConcept`
proposal, or by an identifier-normalization match, form one group with a
preferred label, its aliases, the evidence behind each alias, and the
proposals that justify the grouping. Rejected proposals contribute nothing.

Relations that are not equivalence — broader, narrower, overlapping, conflict —
stay as links between concepts, because collapsing them would destroy the
distinction the reviewer is being asked to rule on.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import scale

# A file name or glob is not a business term, and one word is not a concept name.
_NOT_A_TERM = re.compile(
    r"[\\/]|\.(db|sql|py|java|cs|json|md|txt|csv|pdf|xlsx|docx|zip|yaml|yml)$",
    re.IGNORECASE)


def _usable_name(name: str) -> bool:
    text = (name or "").strip()
    return len(text) >= 3 and not _NOT_A_TERM.search(text)
from .store import Store

EQUIVALENT = "sameConcept"
LINKS = ("broader", "narrower", "overlapping", "conditional", "conflict",
         "distinct", "unresolved")


@dataclass
class Alias:
    name: str
    file: str
    quote: str
    definition: str = ""
    kind: str = "term"


@dataclass
class Concept:
    key: str
    label: str
    aliases: list[Alias] = field(default_factory=list)
    confidence: float = 0.5
    why: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "key": self.key, "label": self.label, "confidence": round(self.confidence, 3),
            "aliases": [alias.__dict__ for alias in self.aliases],
            "files": self.files, "why": self.why,
        }


class _Union:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, item: str) -> str:
        self.parent.setdefault(item, item)
        root = item
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[item] != root:
            self.parent[item], item = root, self.parent[item]
        return root

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def _definitions(store: Store) -> dict[str, Alias]:
    """One representative alias per term name, preferring a stated definition.

    DDL puts the business definition in the table comment, not in a definition
    claim, so both sources have to feed the alias set or a schema-only corpus
    would produce concepts with no names attached.
    """
    found: dict[str, Alias] = {}

    def add(alias: Alias, key: str) -> None:
        if not key or not _usable_name(alias.name):
            return
        current = found.get(key)
        if current is None or len(alias.definition) > len(current.definition):
            found[key] = alias

    for row in store.conn.execute(
            """SELECT d.term, d.definition, s.display_name AS file, sp.quoted_text AS quote
               FROM definition_claim d
               JOIN artifact_span sp ON sp.span_id = d.span_id
               JOIN source s ON s.source_id = sp.source_id
               WHERE d.standing IS NULL OR d.standing != 'rejected'"""):
        add(Alias(name=row["term"], file=row["file"], quote=row["quote"] or "",
                  definition=row["definition"] or ""),
            scale.signature(row["term"]))

    # Column candidates are aliases too. Without this, a sameConcept pair like
    # cust_nm / customer_name has no alias to join and silently disappears.
    for row in store.conn.execute(
            """SELECT c.label, c.definition, s.display_name AS file,
                      sp.quoted_text AS quote
               FROM type_candidate c
               JOIN candidate_evidence e ON e.candidate_id = c.candidate_id
               JOIN artifact_span sp ON sp.span_id = e.span_id
               JOIN source s ON s.source_id = sp.source_id
               WHERE c.kind = 'property'"""):
        label = row["label"] or ""
        if "." not in label:
            continue
        add(Alias(name=label.split(".")[-1], file=row["file"],
                  quote=row["quote"] or "", definition=row["definition"] or "",
                  kind="column"),
            scale.signature(label.split(".")[-1]))

    lines: dict[str, list[str]] = {}
    for row in store.conn.execute(
            """SELECT t.table_name, t.comment, t.line, s.display_name AS file,
                      s.uri AS uri
               FROM source_table t JOIN source s USING (source_id)"""):
        uri = row["uri"]
        if uri not in lines:
            lines[uri] = scale.read_text(uri).splitlines()
        content = lines[uri]
        line = row["line"] or 0
        quote = content[line - 1].strip() if 0 < line <= len(content) else row["table_name"]
        add(Alias(name=row["table_name"], file=row["file"], quote=quote,
                  definition=row["comment"] or "", kind="table"),
            scale.signature(row["table_name"]))
    return found


def build_concepts(store: Store) -> dict:
    """Group equivalent terms into concepts, and list the non-equivalence links."""
    aliases = _definitions(store)
    union = _Union()
    edges: list[dict] = []
    for key in aliases:
        union.find(key)

    for row in store.conn.execute(
            """SELECT term_a, term_b, relation, status, confidence, why, quote_a, quote_b
               FROM reconcile_proposal WHERE status != 'rejected'"""):
        a, b = scale.signature(row["term_a"]), scale.signature(row["term_b"])
        if not a or not b or a == b:
            continue
        union.find(a)
        union.find(b)
        # A decided equivalence that is not equivalence reads as its decision.
        display = row["relation"]
        if row["relation"] == EQUIVALENT and row["status"] in ("distinct", "unresolved"):
            display = row["status"]
        edges.append({"a": a, "b": b, "relation": display,
                      "confidence": row["confidence"], "why": row["why"] or "",
                      "status": row["status"]})
        # Only an equivalence a reviewer has not overturned can join terms.
        # "distinct" and "unresolved" are decisions, not missing ones.
        if row["relation"] == EQUIVALENT and row["status"] not in (
                "rejected", "distinct", "unresolved"):
            union.union(a, b)

    # Identifier variants (cust_nm / customer name) normalize to one signature, so
    # they are already one node; distinct nodes stay distinct until adjudicated.
    groups: dict[str, list[str]] = {}
    for key in union.parent:
        groups.setdefault(union.find(key), []).append(key)

    confidence_for: dict[str, list[float]] = {}
    why_for: dict[str, list[str]] = {}
    for edge in edges:
        if edge["relation"] != EQUIVALENT or not edge["confidence"]:
            continue
        if edge["status"] in ("rejected", "distinct", "unresolved"):
            continue
        root = union.find(edge["a"])
        confidence_for.setdefault(root, []).append(float(edge["confidence"]))
        if edge["why"]:
            why_for.setdefault(root, []).append(edge["why"])

    concepts: list[Concept] = []
    singles = 0
    for root, members in groups.items():
        members = [m for m in members if aliases.get(m)] or members
        if len([m for m in members if m in aliases]) < 2:
            singles += 1
        label = _preferred(members, aliases)
        concept_aliases = [aliases[m] for m in members if m in aliases]
        scores = confidence_for.get(root, [])
        concepts.append(Concept(
            key=root,
            label=label,
            aliases=concept_aliases,
            confidence=sum(scores) / len(scores) if scores else 0.5,
            why=sorted(set(why_for.get(root, [])))[:5],
            files=sorted({alias.file for alias in concept_aliases}),
        ))
    concepts = [c for c in concepts if len(c.aliases) >= 2]
    concepts.sort(key=lambda c: (-len(c.aliases), c.label.lower()))

    links = [{**edge, "a_label": _label_for(union, aliases, edge["a"]),
              "b_label": _label_for(union, aliases, edge["b"])}
             for edge in edges if edge["relation"] in LINKS]
    return {"concepts": [concept.as_dict() for concept in concepts],
            "links": links,
            "counts": {"concepts": len(concepts),
                       "aliases": sum(len(c.aliases) for c in concepts),
                       "unjoined": singles, "links": len(links)}}


def _label_for(union: _Union, aliases: dict[str, Alias], key: str) -> str:
    root = union.find(key)
    members = [m for m in union.parent if union.find(m) == root]
    return _preferred(members, aliases)


def _preferred(members: list[str], aliases: dict[str, Alias]) -> str:
    """A human-facing label: business words, defined, and shared by more files."""
    def rank(key: str):
        alias = aliases.get(key)
        if not alias:
            return (3, 0, 0, key)
        words = key.split()
        technical = 1 if any("_" in (alias.name or "") for _ in [0]) else 0
        return (technical, -len(alias.definition), -len(alias.file), -len(words))
    ordered = sorted(members, key=rank)
    best = ordered[0]
    return aliases[best].name if best in aliases else best.replace(" ", " ").title()
