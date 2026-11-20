"""Demo data catalog: what each corpus is, and what it is for.

Data-driven from the real folders so the page stays honest. Each corpus entry
describes its purpose, its shape, and what it demonstrates.
"""
from __future__ import annotations

import csv
from pathlib import Path

PURPOSES = {
    "easy": {
        "title": "Easy — the smoke test",
        "shape": "small company",
        "blurb": "A three-table demo (customer, order, product) with one email and "
                 "one code class. Use it to prove the pipeline runs end to end in "
                 "seconds.",
        "shows": ["first-run experience", "basic extraction", "one conflict"],
    },
    "complex": {
        "title": "Complex — the realistic single company",
        "shape": "medium company",
        "blurb": "The Atlas group: nine business domains with DDL, application code "
                 "(Python, C#, Java), documents, emails, tickets, a glossary, and "
                 "sample data. The workhorse for extraction and reconciliation.",
        "shows": ["domain inference", "multi-language code", "email & ticket "
                  "definitions", "glossary extraction"],
    },
    "conglomerate": {
        "title": "Conglomerate — the nested group",
        "shape": "multi-unit tree",
        "blurb": "The Helvica Group: a parent holding company, two subsidiaries, and "
                 "a grandchild. Same domains repeat across levels with divergent "
                 "vocabularies (ingredient vs part). The cross-unit alignment case.",
        "shows": ["parent/child/sibling/cousin", "cross-unit alignment",
                  "divergent vocabulary", "rollups"],
    },
    "multi_unit": {
        "title": "Multi-unit — flat siblings",
        "shape": "six sibling units",
        "blurb": "The Vantora group: six sibling business units, each with its own "
                 "departments, manifests, schemas, emails, and tickets. Earlier "
                 "multi-unit fixture; the conglomerate tree supersedes it for "
                 "hierarchy.",
        "shows": ["unit scoping", "manifests", "per-unit departments"],
    },
    "oltp": {
        "title": "OLTP — transactional systems at scale",
        "shape": "three systems, ~25k rows",
        "blurb": "Ordering, inventory, and cost-estimation systems with referential "
                 "integrity and matching DDL. Type-2 data: instances and events for "
                 "pipeline and guardrail proof, not ontology derivation. Includes "
                 "deliberate rule violations for guardrails to catch.",
        "shows": ["instances at scale", "referential integrity", "UMS handshake",
                  "guardrail violations"],
    },
    "prose_lane": {
        "title": "Prose lane — documents for meaning extraction",
        "shape": "four documents",
        "blurb": "Documents written to exercise the prose pipeline: definitions, "
                 "named relationships, cardinality rules, attribution and denial, "
                 "tense, quantities, and scopes.",
        "shows": ["prose rules", "named relationships", "attribution & tense",
                  "quantities & scopes"],
    },
}


def _count_rows(csv_path: Path) -> int:
    try:
        with csv_path.open(encoding="utf-8", errors="replace") as fh:
            return max(0, sum(1 for _ in csv.reader(fh)) - 1)
    except (OSError, csv.Error):
        return 0


def catalog(root: str | Path = "demo_corpus") -> list[dict]:
    root = Path(root)
    out = []
    for corpus in sorted(p for p in root.iterdir() if p.is_dir()):
        files = [f for f in corpus.rglob("*") if f.is_file()]
        exts: dict[str, int] = {}
        for f in files:
            ext = f.suffix.lower() or "(none)"
            exts[ext] = exts.get(ext, 0) + 1
        csv_rows = sum(_count_rows(c) for c in corpus.rglob("*.csv"))
        units = set()
        for f in files:
            parts = f.relative_to(corpus).parts
            if "systems" in parts:
                i = parts.index("systems")
                if i + 1 < len(parts):
                    units.add(parts[i + 1])
        meta = PURPOSES.get(corpus.name, {})
        out.append({
            "name": corpus.name,
            "title": meta.get("title", corpus.name),
            "shape": meta.get("shape", ""),
            "blurb": meta.get("blurb", ""),
            "shows": meta.get("shows", []),
            "files": len(files),
            "csv_rows": csv_rows,
            "units": len(units),
            "exts": exts,
        })
    return out
