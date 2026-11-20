"""Write the Atlas job result card and metrics JSON."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path


def one(conn, sql):
    row = conn.execute(sql).fetchone()
    return row[0] if row else 0


def main(db_path: str, out_path: str) -> None:
    conn = sqlite3.connect(db_path)
    metrics = {
        "tables": one(conn, "SELECT COUNT(*) FROM source_table"),
        "candidates": one(conn, "SELECT COUNT(*) FROM type_candidate"),
        "classes": one(conn, "SELECT COUNT(*) FROM type_candidate WHERE kind='class'"),
        "properties": one(conn, "SELECT COUNT(*) FROM type_candidate WHERE kind='property'"),
        "relations": one(conn, "SELECT COUNT(*) FROM type_candidate WHERE kind='relation'"),
        "constraints": one(conn, "SELECT COUNT(*) FROM type_candidate WHERE kind='constraint'"),
        "value_sets": one(conn, "SELECT COUNT(*) FROM type_candidate WHERE kind='value_set'"),
        "definitions": one(conn, "SELECT COUNT(*) FROM definition_claim"),
        "conflicts": one(conn, "SELECT COUNT(*) FROM disagreement"),
        "gaps": one(conn, "SELECT COUNT(*) FROM gap_item"),
        "domains": one(conn, "SELECT COUNT(*) FROM domain"),
        "profile_columns": one(conn, "SELECT COUNT(*) FROM data_profile"),
        "profile_keys": one(conn, "SELECT COALESCE(SUM(candidate_key),0) FROM data_profile"),
        "lexicon_terms": one(conn, "SELECT COUNT(*) FROM term_link"),
        "public_entries": one(conn, "SELECT COUNT(*) FROM lexicon_entry WHERE is_public=1"),
        "private_entries": one(conn, "SELECT COUNT(*) FROM lexicon_entry WHERE is_public=0"),
        "ghosts": one(conn, "SELECT COUNT(*) FROM term_link WHERE status='ghost'"),
    }
    Path(out_path).write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    lines = [
        "# Atlas case run", "",
        f"{metrics['tables']} tables · {metrics['candidates']} candidates · "
        f"{metrics['definitions']} definitions · {metrics['conflicts']} open conflict(s) · "
        f"{metrics['domains']} domains", "",
        "| Artifact | Count |",
        "|---|---:|",
    ]
    for key in ("classes", "properties", "relations", "constraints", "value_sets",
                "gaps", "profile_columns", "profile_keys", "lexicon_terms",
                "public_entries", "private_entries", "ghosts"):
        lines.append(f"| {key.replace('_', ' ')} | {metrics[key]} |")
    lines += ["", "Inspect:", "",
              "- `out/profile.md` — data-derived keys and value sets",
              "- `out/lexicon.md` — public/private/ghost term links",
              "- `out/similarity.md` — spelling-variant proposals",
              "- `out/register.yaml` — full candidate register",
              "- `dist/` — SKOS, OWL, SHACL, Cypher, SQLite, JSON-LD, CSV, XLSX",
              "- `dist/conformance-report.md` — SHACL result", ""]
    Path(out_path).with_name("SUMMARY.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
