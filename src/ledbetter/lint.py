"""Ontology lint: the automated anti-pattern QA the field calls mandatory.

Reasoning tools are not a luxury; they are required quality assurance. This
checks the governed ontology for the modeling anti-patterns that derail
enterprise projects, and reports each with its evidence. It never auto-fixes;
it names the problem so a reviewer can decide.
"""
from __future__ import annotations

import re

from .ontology import concepts, predicates
from . import taxonomy
from .store import Store


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def lint(store: Store) -> list[dict]:
    findings: list[dict] = []
    all_concepts = concepts(store)
    accepted = [c for c in all_concepts if c["status"] == "accepted"]
    labels = {c["label"]: c for c in all_concepts}

    # 1. Tautological / circular definition: the term appears in its own definition.
    for c in all_concepts:
        definition = (c["definition"] or "").lower()
        label = (c["label"] or "").lower()
        if label and definition and label in definition:
            findings.append({
                "kind": "tautology", "severity": "high",
                "subject": c["label"],
                "detail": f"'{c['label']}' is defined using itself; "
                          "a definition must say something new.",
                "evidence": c["definition"][:160],
            })

    # 2. Undefined accepted concept: accepted with no definition.
    for c in accepted:
        if not (c["definition"] or "").strip():
            findings.append({
                "kind": "undefined", "severity": "medium",
                "subject": c["label"],
                "detail": "accepted concept has no definition; "
                          "a governed concept needs a written definition.",
                "evidence": "",
            })

    # 3. Univocity: two accepted labels that normalize to the same form.
    seen: dict[str, list[str]] = {}
    for c in accepted:
        seen.setdefault(_norm(c["label"]), []).append(c["label"])
    for _key, names in seen.items():
        if len(names) > 1:
            findings.append({
                "kind": "univocity", "severity": "medium",
                "subject": " / ".join(names),
                "detail": "multiple accepted terms normalize to the same form; "
                          "declare one preferred term and link the rest as synonyms.",
                "evidence": ", ".join(names),
            })

    # 4. Class vs. instance: a concept that looks like a specific named thing
    #    (a proper instance) sitting in the class hierarchy.
    for c in accepted:
        label = c["label"] or ""
        # heuristic: a specific named entity (has a number or is a known instance)
        if re.search(r"\d", label) and not label.lower().endswith(("id", "no")):
            findings.append({
                "kind": "class_vs_instance", "severity": "medium",
                "subject": label,
                "detail": "looks like a specific instance, not a class; "
                          "instances belong in the instance layer, not the hierarchy.",
                "evidence": label,
            })

    # 5. Is-a overloading: a predicate labeled 'isA'/'subclass' that is vague.
    for p in predicates(store):
        if p["label"].lower() in ("isa", "is-a", "subclass", "is"):
            findings.append({
                "kind": "isa_overload", "severity": "low",
                "subject": f"{p['subject']} {p['label']} {p['object']}",
                "detail": "an is-a relation must be precise: subclass or instance-of, "
                          "never a vague catch-all.",
                "evidence": p["evidence"] or "",
            })

    # 6. Orphan concept: accepted but in no predicate (no relationships).
    related = set()
    for p in predicates(store):
        related.add(p["subject"].lower())
        related.add(p["object"].lower())
    for c in accepted:
        if c["label"].lower() not in related:
            findings.append({
                "kind": "orphan", "severity": "low",
                "subject": c["label"],
                "detail": "accepted concept has no relationships; "
                          "either connect it or question whether it belongs.",
                "evidence": "",
            })

    # 7. is-a cycle: A isA B isA A breaks reasoning silently.
    for cycle in taxonomy.cycles(taxonomy.build(store)["links"]):
        findings.append({
            "kind": "isa_cycle", "severity": "high",
            "subject": " -> ".join(cycle),
            "detail": "an is-a cycle breaks transitivity and reasoning; "
                      "the hierarchy must be acyclic.",
            "evidence": " -> ".join(cycle),
        })

    # 8. Logical consistency: axioms that contradict each other, found by
    #    OWL-RL closure rather than by pattern matching.
    from . import logic
    findings.extend(logic.inconsistencies(store))

    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(findings, key=lambda f: (order[f["severity"]], f["subject"]))


def summary(findings: list[dict]) -> dict:
    out = {"high": 0, "medium": 0, "low": 0, "total": len(findings)}
    for f in findings:
        out[f["severity"]] += 1
    return out
