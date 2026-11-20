"""Per-domain ontology bundles: one package per business domain.

A domain page is a view. This writes the deliverable: the classes, definitions,
same-domain alignments, and table mappings for one domain, as a portable
SKOS/OWL Turtle graph plus JSON and a short README.

Published content stays separated by status: proposals are labelled as
proposals, never silently asserted as accepted equivalences.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import OWL, RDF, RDFS, SKOS

from .store import Store

EX = Namespace("https://ledbetter.local/domain/")
RELATION_TO_SKOS = {
    "sameConcept": SKOS.exactMatch,
    "closeMatch": SKOS.closeMatch,
    "broader": SKOS.broadMatch,
    "narrower": SKOS.narrowMatch,
    "overlapping": SKOS.relatedMatch,
    "definitionConflict": SKOS.relatedMatch,
    "conditional": SKOS.relatedMatch,
}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-") or "domain"


def domain_sets(store: Store) -> dict[str, set[str]]:
    """Domain display name -> candidate ids explicitly assigned to it."""
    out: dict[str, set[str]] = {}
    for row in store.conn.execute(
            """SELECT DISTINCT department FROM type_candidate
               WHERE kind='class' AND TRIM(department) <> ''"""):
        out.setdefault(row[0], set())
    names = {row["domain_id"]: row["name"] for row in store.conn.execute(
        "SELECT domain_id, name FROM domain")}
    for row in store.conn.execute(
            """SELECT domain_id, member_ref FROM domain_membership
               WHERE member_kind='candidate'"""):
        name = names.get(row["domain_id"])
        if name:
            out.setdefault(name, set()).add(row["member_ref"])
    return out


def _classes(store: Store, domain: str, member_ids: set[str] | None = None,
             ) -> list[dict]:
    rows = [row for row in store.conn.execute(
        """SELECT candidate_id, system, department, label, definition
           FROM type_candidate WHERE kind='class'
           ORDER BY system, label""")
        if (row["department"] or "").strip().lower() == domain.strip().lower()
        or (member_ids and row["candidate_id"] in member_ids)]
    definitions = {row["term"].lower(): row["definition"] for row in store.conn.execute(
        """SELECT term, definition FROM definition_claim""")}
    out = []
    for row in rows:
        definition = (row["definition"] or "").strip() or \
            definitions.get((row["label"] or "").lower(), "")
        out.append({"unit": row["system"], "domain": row["department"],
                    "label": row["label"], "definition": definition})
    return out


def _links(store: Store, domain: str) -> list[dict]:
    rows = store.conn.execute(
        """SELECT system_a, system_b, label_a, label_b, relation, confidence,
                  status
           FROM system_link
           WHERE LOWER(TRIM(department_a)) = LOWER(?)
             AND LOWER(TRIM(department_b)) = LOWER(?)
           ORDER BY label_a""", (domain, domain))
    return [dict(row) for row in rows]


def _table_matches(store: Store, domain: str) -> list[dict]:
    rows = store.conn.execute(
        """SELECT a_table, b_table, a_unit, b_unit, relationship, confidence,
                  coverage, status, purpose, conditions, provisional,
                  policy_decision, decision_policy
           FROM table_match
           WHERE LOWER(TRIM(department)) = LOWER(?)
           ORDER BY a_table""", (domain,))
    return [dict(row) for row in rows]


def write_domain_bundles(store: Store, out_dir: str | Path) -> int:
    """Write one directory per domain; return how many were written."""
    base = Path(out_dir)
    base.mkdir(parents=True, exist_ok=True)
    written = 0
    seen_slugs: set[str] = set()
    for domain, member_ids in sorted(domain_sets(store).items()):
        slug = _slug(domain)
        if slug in seen_slugs:
            continue
        seen_slugs.add(slug)
        classes = _classes(store, domain, member_ids)
        if not classes:
            continue
        links = _links(store, domain)
        matches = _table_matches(store, domain)
        folder = base / slug
        folder.mkdir(parents=True, exist_ok=True)

        payload = {"domain": domain, "classes": classes, "links": links,
                   "table_matches": matches}
        (folder / "concepts.json").write_text(
            json.dumps(payload, indent=2), encoding="utf-8")

        graph = Graph()
        graph.bind("skos", SKOS)
        graph.bind("owl", OWL)
        graph.bind("ex", EX)
        scheme = EX[f"scheme/{_slug(domain)}"]
        graph.add((scheme, RDF.type, SKOS.ConceptScheme))
        graph.add((scheme, SKOS.prefLabel, Literal(domain)))
        nodes = {}
        for entry in classes:
            node = EX[f"concept/{_slug(domain)}/{_slug(entry['unit'])}/"
                      f"{_slug(entry['label'])}"]
            nodes[(entry["unit"], entry["label"])] = node
            graph.add((node, RDF.type, SKOS.Concept))
            graph.add((node, RDFS.label, Literal(entry["label"])))
            graph.add((node, SKOS.prefLabel, Literal(entry["label"])))
            graph.add((node, SKOS.inScheme, scheme))
            graph.add((node, EX["unit"], Literal(entry["unit"])))
            if entry["definition"]:
                graph.add((node, SKOS.definition, Literal(entry["definition"])))
        for match in matches:
            node = EX[f"tableMapping/{_slug(match['a_table'])}/"
                      f"{_slug(match['b_table'])}"]
            graph.add((node, RDF.type, EX["TableMapping"]))
            graph.add((node, EX["aTable"], Literal(match["a_table"])))
            graph.add((node, EX["bTable"], Literal(match["b_table"])))
            graph.add((node, EX["relationship"],
                       Literal(match["relationship"] or "")))
            graph.add((node, EX["reviewStatus"], Literal(match["status"] or "")))
            graph.add((node, EX["provisional"],
                       Literal(bool(match["provisional"]))))
            if match["decision_policy"]:
                graph.add((node, EX["policy"], Literal(match["decision_policy"])))
            if match["policy_decision"]:
                graph.add((node, EX["policyDecision"],
                           Literal(match["policy_decision"])))
        for link in links:
            left = nodes.get((link["system_a"], link["label_a"]))
            right = nodes.get((link["system_b"], link["label_b"]))
            if left is None or right is None:
                continue
            predicate = RELATION_TO_SKOS.get(link["relation"], SKOS.relatedMatch)
            graph.add((left, predicate, right))
            graph.add((left, EX["reviewStatus"], Literal(link["status"])))
        (folder / "concepts.ttl").write_text(
            graph.serialize(format="turtle"), encoding="utf-8")

        lines = [f"# Domain: {domain}", "",
                 f"{len(classes)} class(es) across "
                 f"{len({entry['unit'] for entry in classes})} unit(s).",
                 "", "| Unit | Class | Definition |", "|---|---|---|"]
        for entry in classes:
            lines.append(f"| {entry['unit']} | {entry['label']} | "
                         f"{(entry['definition'] or '')[:120]} |")
        lines += ["", f"{len(links)} alignment proposal(s); "
                      f"{len(matches)} table correspondence(s).", "",
                  "Published as proposals unless reviewed; no equivalence is "
                  "asserted as accepted here."]
        (folder / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        written += 1
    return written
