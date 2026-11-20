"""Evaluation against a hand-curated gold ontology.

Precision and recall are the only honest answer to "how good is it?". This runs
deterministic discovery over a corpus, compares what it produced with a gold file
written by hand from the same files, and reports per-category metrics with the
misses and the extras named.

Matching is normalized: case, underscores, spaces, and trailing plurals do not
distinguish two names. A gold entry that a reviewer would regard as the same
concept should not count as a miss because of a capital letter.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import ontology as onto
from . import relrules, taxonomy
from .pipeline import run_discover, run_ingest
from .store import Store


def normalize(name: str) -> str:
    text = name or ""
    # SalesOrder and "sales order" are the same name
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)
    text = text.lower()
    text = re.sub(r"[_\-]+", " ", text)
    text = re.sub(r"[^a-z0-9 ]+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    # naive singularization is fine for plurals but must not mangle "business"
    if len(text) > 3 and text.endswith("s") and not text.endswith(("ss", "us", "is")):
        text = text[:-1]
    return text


def _metrics(expected: set, predicted: set) -> dict:
    if not expected and not predicted:
        return {"expected": 0, "predicted": 0, "matched": 0,
                "precision": None, "recall": None, "f1": None,
                "missing": [], "extra": []}
    hits = expected & predicted
    precision = len(hits) / len(predicted) if predicted else 0.0
    recall = len(hits) / len(expected) if expected else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {
        "expected": len(expected), "predicted": len(predicted), "matched": len(hits),
        "precision": round(precision, 3), "recall": round(recall, 3),
        "f1": round(f1, 3),
        "missing": sorted(expected - predicted),
        "extra": sorted(predicted - expected),
    }


def evaluate(corpus: str | Path, gold_path: str | Path,
             db_path: str | Path, out_dir: str | Path,
             llm=None) -> dict:
    gold = json.loads(Path(gold_path).read_text(encoding="utf-8-sig"))
    store = Store(db_path, reset=True)
    try:
        run_ingest(store, str(corpus))
        run_discover(store, str(out_dir), llm=llm)
        if llm is not None and getattr(llm, "enabled", False):
            # the deep semantic lane: definitions, taxonomy, mereology, rules
            from . import mine
            mine.mine_prose(store, llm, out_dir)

        # The proposal surface is what the app shows after analysis: class
        # candidates plus the concepts promotion creates from them and from
        # prose-defined terms.
        onto.promote_concepts(store)
        onto.promote_predicates(store)
        predicted_concepts = {
            normalize(row["label"]) for row in store.conn.execute(
                "SELECT label FROM type_candidate WHERE kind='class'")}
        predicted_concepts |= {
            normalize(row["label"]) for row in store.conn.execute(
                "SELECT label FROM concept WHERE status IN ('proposed','accepted')")}

        relations = relrules.infer_relationships(store)
        predicted_relations = {
            (normalize(r["subject"]), normalize(r["object"])) for r in relations}
        # relationships the model proposed are registry predicates too
        from .ontology import predicates as _registered
        predicted_relations |= {
            (normalize(p["subject"]), normalize(p["object"]))
            for p in _registered(store)
            if p["label"].lower() not in ("isa", "is-a", "subclass", "partof",
                                          "ispartof")}

        # an isA predicate is a taxonomy proposal, from either lane
        predicted_taxonomy_from_predicates = set()
        from .ontology import predicates as _predicates
        for predicate in _predicates(store):
            if predicate["label"].lower() in ("isa", "is-a", "subclass"):
                predicted_taxonomy_from_predicates.add(
                    (normalize(predicate["subject"]), normalize(predicate["object"])))
        built = taxonomy.build(store)
        predicted_taxonomy = {
            (normalize(l["child"]), normalize(l["parent"])) for l in built["links"]}
        predicted_taxonomy |= predicted_taxonomy_from_predicates
        # A link the extractor found but withheld because an endpoint is not a
        # known kind is a proposal, not an assertion. Report both.
        proposed_taxonomy = predicted_taxonomy | {
            (normalize(l["child"]), normalize(l["parent"]))
            for l in built.get("unresolved", [])}

        concept_report = _metrics(
            {normalize(c) for c in gold.get("concepts", [])}, predicted_concepts)
        relation_report = _metrics(
            {(normalize(a), normalize(b)) for a, b in gold.get("relations", [])},
            predicted_relations)
        taxonomy_report = _metrics(
            {(normalize(a), normalize(b)) for a, b in gold.get("taxonomy", [])},
            predicted_taxonomy)
        proposed_report = _metrics(
            {(normalize(a), normalize(b)) for a, b in gold.get("taxonomy", [])},
            proposed_taxonomy)
        return {"corpus": str(corpus), "gold": str(gold_path),
                "concepts": concept_report, "relations": relation_report,
                "taxonomy": taxonomy_report,
                "taxonomy_proposed": proposed_report}
    finally:
        store.close()
