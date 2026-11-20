"""Semantic benchmark: expected interpretations, checked against the register.

Unit tests prove the plumbing. This proves the *semantics*: that a same label
with different meanings is reported as a conflict, that identifier variants
become one candidate concept, that a page with no definition produces no claim,
and that text written as an instruction does not become a fact.

The benchmark is deterministic on purpose. Anything that needs a model is marked
`llm` in the expected file and skipped unless the caller opts in, so the suite
runs in CI without network access.

Ten cases from the design review, and where each stands:

    compatible synonyms across departments      llm      sweep + adjudication
    same label, different meanings              automated  conflict pair
    identifier variant (cust_nm / customer_name) automated  blocking
    policy vs implementation                    llm      adjudication
    obsolete vs current definition              automated  conflict pair (temporal not yet modeled)
    one file, two contexts                      gap      context is file-level today
    repeated quotations as one claim            gap      deduplication by hash not yet applied
    no definition available                     automated  abstention
    instruction text treated as data            automated  nothing becomes a claim
    changed evidence marks dependents           automated  prov.affected (separate test)
"""
from __future__ import annotations

import json
from pathlib import Path

from . import scale
from .pipeline import run_discover, run_ingest
from .provenance import audit
from .store import Store

MAX_PAIRS = 2000


def _load_expected(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _pairs(store: Store) -> list:
    index = scale.build_index(store)
    pairs, _stats = scale.blocks(index, limit=MAX_PAIRS)
    return pairs


def _match(pairs: list, expected: tuple[str, str], hints: tuple[str, ...]) -> list:
    wanted = sorted(scale.signature(name) for name in expected)
    found = []
    for pair in pairs:
        if pair.hint not in hints:
            continue
        if sorted([scale.signature(pair.a.name), scale.signature(pair.b.name)]) == wanted:
            found.append(pair)
    return found


def evaluate(corpus: str | Path, expected_path: str | Path,
             db_path: str | Path, out_dir: str | Path) -> dict:
    """Run ingestion and deterministic discovery over the fixture corpus."""
    expected = _load_expected(expected_path)
    checks = expected.get("checks", {})
    store = Store(db_path, reset=True)
    cases: list[dict] = []
    try:
        run_ingest(store, str(corpus))
        run_discover(store, str(out_dir))
        pairs = _pairs(store)

        for pair_names in checks.get("conflict_pairs", []):
            found = _match(pairs, tuple(pair_names), ("conflict",))
            cases.append({
                "case": "conflict_pair", "expected": pair_names,
                "ok": bool(found),
                "detail": (f"{len(found)} conflict candidate pair(s)" if found
                           else "no conflict candidate for this label pair"),
            })

        for pair_names in checks.get("identifier_pairs", []):
            found = _match(pairs, tuple(pair_names), ("sameConcept",))
            cases.append({
                "case": "identifier_pair", "expected": pair_names,
                "ok": bool(found),
                "detail": (f"{len(found)} normalized variant pair(s)" if found
                           else "identifier variants not paired"),
            })

        for name in checks.get("abstain_files", []):
            row = store.conn.execute(
                """SELECT s.source_id FROM source s WHERE s.display_name LIKE ?""",
                (f"%{Path(name).name}",)).fetchone()
            claims = 0
            if row:
                claims = store.conn.execute(
                    """SELECT COUNT(*) FROM definition_claim c
                       JOIN artifact_span sp ON sp.span_id = c.span_id
                       WHERE sp.source_id = ?""", (row["source_id"],)).fetchone()[0]
            cases.append({
                "case": "abstain", "expected": name, "ok": claims == 0,
                "detail": f"{claims} claim(s) from a file with no definitions",
            })

        forbidden = [text.casefold() for text in checks.get("forbidden_substrings", [])]
        if forbidden:
            hits = []
            for row in store.conn.execute(
                    "SELECT term, definition FROM definition_claim"):
                blob = f"{row['term']} {row['definition']}".casefold()
                hits += [text for text in forbidden if text in blob]
            cases.append({
                "case": "instruction_is_data", "expected": forbidden,
                "ok": not hits, "detail": f"claimed terms matching {hits}" if hits
                else "no instruction text became a claim",
            })

        result = audit(store, check_quotes=True)
        cases.append({
            "case": "grounding", "expected": "every claim quote verifies",
            "ok": bool(result["candidates"]) and not result["quote_unverified"],
            "detail": (f"{result['quote_verified']}/{result['candidates']} verified, "
                       f"{len(result['quote_unverified'])} unverified"),
        })
    finally:
        store.close()

    report = {
        "corpus": str(corpus),
        "cases": cases,
        "ok": all(case["ok"] for case in cases),
        "counts": {"cases": len(cases),
                   "passed": sum(1 for case in cases if case["ok"])},
    }
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "semantic-report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    return report
