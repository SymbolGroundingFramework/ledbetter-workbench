"""Candidate register and human reports (Markdown), generated from the store."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from .store import Store
from .extract import pascal
from .provenance import audit


def _register(store: Store) -> dict:
    counts = store.counts()
    by_kind: dict[str, int] = {}
    rows = []
    for c in store.candidates():
        by_kind[c["kind"]] = by_kind.get(c["kind"], 0) + 1
        prov = store.provenance_for(c["candidate_id"]) or {}
        rows.append({
            "id": c["candidate_id"],
            "kind": c["kind"],
            "label": c["label"],
            "standing": c["standing"],
            "role": c["role_code"],
            "definition": c["definition"],
            "extractor": c["extractor"],
            "confidence": c["confidence"],
            "evidence": c["evidence_count"],
            "source": prov.get("source"),
            "selector": prov.get("selector"),
            "quote": prov.get("quote"),
        })
    roles: dict[str, int] = {}
    tables = []
    for t in store.tables():
        roles[t["role"]] = roles.get(t["role"], 0) + 1
        tables.append({
            "name": t["table_name"], "role": t["role"],
            "source": t["display_name"], "line": t["line"],
            "columns": t["column_count"], "pk": json.loads(t["pk_json"] or "[]"),
        })
    return {
        "summary": counts,
        "roles": roles,
        "candidates_by_kind": by_kind,
        "tables": tables,
        "candidates": rows,
        "definitions": [
            {"term": c["term"], "definition": c["definition"], "holder": c["holder"],
             "asserted_at": c["asserted_at"], "standing": c["standing"]}
            for c in store.definition_claims()
        ],
        "disagreements": [
            {"term": d["term"], "status": d["status"], "severity": d["severity"],
             "holder_a": d["holder_a"], "at_a": d["at_a"],
             "holder_b": d["holder_b"], "at_b": d["at_b"]}
            for d in store.disagreements()
        ],
        "stewards": [{"person": s["person"], "answered_terms": s["answered_terms"]}
                     for s in store.stewards()],
        "gaps": [dict(g) for g in store.gaps()],
    }


def write_register(store: Store, out_dir: str | Path) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    data = _register(store)
    yml = out / "register.yaml"
    js = out / "register.json"
    yml.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    js.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return yml, js


def write_reports(store: Store, out_dir: str | Path) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    counts = store.counts()
    tables = store.tables()
    candidates = store.candidates()
    gaps = store.gaps()

    by_role: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    for t in tables:
        by_role[t["role"]] = by_role.get(t["role"], 0) + 1
    for c in candidates:
        by_kind[c["kind"]] = by_kind.get(c["kind"], 0) + 1

    prov = audit(store)
    lines = ["# Coverage", "",
             f"Sources {counts['sources']} · tables {counts['tables']} · "
             f"candidates {counts['candidates']} · spans {counts['spans']} · gaps {counts['gaps']} · "
             f"definitions {counts['definitions']} · conflicts {counts['disagreements']}",
             "", f"## Provenance — {'PASS' if prov['ok'] else 'FAIL'}",
             f"{prov['with_span']}/{prov['candidates']} candidates cite a source, "
             f"a locator, and an exact quote."]
    for miss in prov["missing"][:20]:
        lines.append(f"- missing evidence: {miss['candidate']} ({miss['reason']})")
    lines += ["", "## Table roles", "", "| Role | Tables |", "|---|---|"]
    for role, n in sorted(by_role.items()):
        lines.append(f"| {role} | {n} |")
    lines += ["", "## Candidates by kind", "", "| Kind | Count |", "|---|---|"]
    for kind, n in sorted(by_kind.items()):
        lines.append(f"| {kind} | {n} |")
    lines += ["", "## Tables", "",
              "| Table | Role | Columns | Candidates | Source |", "|---|---|---|---|---|"]
    per_table: dict[str, int] = {}
    names = {pascal(t["table_name"]): t["table_name"] for t in tables}
    for c in candidates:
        key = c["label"].split(".")[0]
        name = names.get(key, key.lower())
        per_table[name] = per_table.get(name, 0) + 1
    for t in tables:
        lines.append(f"| {t['table_name']} | {t['role']} | {t['column_count']} | "
                     f"{per_table.get(t['table_name'], 0)} | {t['display_name']} |")
    coverage = out / "coverage.md"
    coverage.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "provenance.json").write_text(json.dumps(prov, indent=2), encoding="utf-8")

    report = ["# Gap report", "",
              f"{len(gaps)} item(s). A gap is a legal output, not a failure.", ""]
    if not gaps:
        report.append("No gaps.")
    for g in gaps:
        report += [f"- **{g['kind']}** · `{g['subject']}` — {g['reason']}"]
    gap_path = out / "gap-report.md"
    gap_path.write_text("\n".join(report) + "\n", encoding="utf-8")
    return coverage, gap_path


def write_completion(db_path, out_dir, job: dict) -> Path:
    """Why the run stopped, what it covered, what is still open, what restarts it.

    A run is allowed to end with unresolved questions. The report exists so that
    "complete" never means "we ran out of things we noticed".
    """
    from .store import Store

    store = Store(db_path)
    try:
        sources = dict(store.conn.execute(
            "SELECT status, COUNT(*) FROM source GROUP BY status").fetchall())
        claims = store.conn.execute(
            "SELECT COUNT(*) FROM definition_claim").fetchone()[0]
        proposals = dict(store.conn.execute(
            "SELECT status, COUNT(*) FROM reconcile_proposal GROUP BY status").fetchall())
        gaps = store.conn.execute("SELECT COUNT(*) FROM gap_item").fetchone()[0]
        unresolved = store.conn.execute(
            "SELECT COUNT(*) FROM reconcile_proposal WHERE status='unresolved'").fetchone()[0]
    finally:
        store.close()

    total = sum(sources.values())
    lines = [
        "# Run completion", "",
        f"**Outcome:** {job.get('status', 'unknown')} — {job.get('message', '')}", "",
        "## Sources", "",
        f"{total} registered · " + " · ".join(
            f"{count} {status}" for status, count in sorted(sources.items())),
        "", "## Results", "",
        f"{claims} definition claim(s) · " + (" · ".join(
            f"{count} {status} proposal(s)" for status, count in sorted(proposals.items()))
            or "no proposals"),
        "", "## Still open", "",
        f"{unresolved} unresolved question(s) · {gaps} recorded gap(s).",
        "Unresolved is an outcome, not a failure: the evidence available did not decide it.",
        "", "## What would restart the run", "",
        "- a changed or added source revision",
        "- a reviewer answering an open question",
        "- a newly supported parser for an unsupported format",
        "- a larger investigation budget",
        "",
        "Complete means every in-scope source has an accounted-for outcome, "
        "not that every question is answered.",
    ]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "completion.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
