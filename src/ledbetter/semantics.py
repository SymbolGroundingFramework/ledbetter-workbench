"""LLM-derived column semantics.

One call per table, all columns in context.  The model names the business
purpose of each column; columns that share a purpose become probable matches.
Purposes are proposals with model provenance, never automatic merges.
"""
from __future__ import annotations

import json
from pathlib import Path

from .conflicts import normalize
from .extract import pascal
from .llm_extract import (LLMOptions, parse_response, resolve_model, run_wrapper,
                          PROMPT_VERSION as EXTRACT_PROMPT)
from .store import Store, now

PROMPT_VERSION = "column-purpose-v2"


def table_columns(store: Store, table_name: str) -> list[dict]:
    cls = pascal(table_name)
    rows = store.conn.execute(
        """SELECT label, definition FROM type_candidate
           WHERE kind='property' AND label LIKE ? ORDER BY label""",
        (cls + ".%",)).fetchall()
    return [{"name": r["label"].split(".", 1)[1], "note": r["definition"] or ""}
            for r in rows]


def build_prompt(table_name: str, role: str, columns: list[dict]) -> str:
    lines = [
        "<system>",
        "You are a data-modeling analyst. Infer business meaning from a whole table, not from one column name in isolation.",
        "</system>",
        "<big_picture>",
        "A column's name is often an abbreviation. The other columns in the same table are context clues.",
        "</big_picture>",
        "<context>",
        f"TABLE: {table_name}",
        f"ROLE: {role}",
        "COLUMNS:",
    ]
    for col in columns:
        note = f" — {col['note']}" if col["note"] else ""
        lines.append(f"- {col['name']}{note}")
    lines += [
        "</context>",
        "<rules>",
        "1. Return exactly one entry for every column, with the name copied exactly.",
        "2. purpose is 1-4 lowercase words naming the business concept, e.g. "
        "'customer name', 'customer identifier', 'invoice amount'.",
        "3. Use the SAME purpose phrase for columns with the same meaning; use "
        "different phrases for different concepts.",
        "4. Name the business attribute, not the key role. `id`, `identifier`, "
        "`key`, and `code` columns for the same entity all use the same phrase, "
        "e.g. 'customer identifier' — not 'primary key' or 'customer key'.",
        "5. Be specific: include the entity, not just 'identifier' or 'name'.",
        "6. Do not invent columns. No markdown fences.",
        "</rules>",
        "<output_format>",
        '{"columns": [{"name": "cust_nm", "purpose": "customer name"}]}',
        "</output_format>",
        "<reminder>Return one JSON object inside <answer>...</answer>.</reminder>",
    ]
    return "\n".join(lines)


def annotate_table(store: Store, table_name: str, role: str,
                   options: LLMOptions, out_dir: str | Path) -> dict:
    columns = table_columns(store, table_name)
    actual = {c["name"] for c in columns}
    result = {"table": table_name, "accepted": 0, "rejected": 0,
              "missing": 0, "error": None}
    if not columns:
        result["error"] = "no column candidates"
        return result
    prompt = build_prompt(table_name, role, columns)
    raw, error = run_wrapper(prompt, options, out_dir)
    if error:
        result["error"] = error
        return result
    try:
        data = parse_response(raw)
    except Exception as exc:
        result["error"] = f"unparseable: {exc}"
        return result

    seen = set()
    for item in (data.get("columns") or [])[:200]:
        if not isinstance(item, dict):
            result["rejected"] += 1
            continue
        name = str(item.get("name") or "").strip()
        purpose = str(item.get("purpose") or "").strip()
        if name not in actual or not purpose or name in seen:
            result["rejected"] += 1
            continue
        seen.add(name)
        store.add_purpose(table_name, name, purpose.lower(),
                          resolve_model(options), PROMPT_VERSION)
        result["accepted"] += 1
    result["missing"] = len(actual - seen)
    return result


def annotate_all(store: Store, options: LLMOptions, out_dir: str | Path,
                 max_tables: int = 10) -> dict:
    tables = store.conn.execute(
        """SELECT table_name, role FROM source_table
           GROUP BY table_name ORDER BY table_name LIMIT ?""",
        (max_tables,)).fetchall()
    stats = {"tables": 0, "calls": 0, "accepted": 0, "rejected": 0,
             "missing": 0, "errors": [], "model": resolve_model(options),
             "prompt_version": PROMPT_VERSION}
    for row in tables:
        stats["tables"] += 1
        stats["calls"] += 1
        result = annotate_table(store, row["table_name"], row["role"],
                                options, out_dir)
        stats["accepted"] += result["accepted"]
        stats["rejected"] += result["rejected"]
        stats["missing"] += result["missing"]
        if result["error"]:
            stats["errors"].append({"table": row["table_name"],
                                    "error": result["error"]})
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "column-semantics.json").write_text(json.dumps(stats, indent=2),
                                               encoding="utf-8")
    return stats


def propose_matches(store: Store) -> list[dict]:
    groups: dict[str, list] = {}
    for row in store.purposes():
        key = normalize(row["purpose"])
        if key:
            groups.setdefault(key, []).append(row)
    matches = []
    for key, rows in groups.items():
        if len(rows) < 2:
            continue
        for i, a in enumerate(rows):
            for b in rows[i + 1:]:
                if a["table_name"] == b["table_name"] and a["column_name"] == b["column_name"]:
                    continue
                same_table = a["table_name"] == b["table_name"]
                matches.append({
                    "purpose": rows[0]["purpose"],
                    "a": f"{pascal(a['table_name'])}.{a['column_name']}",
                    "b": f"{pascal(b['table_name'])}.{b['column_name']}",
                    "context": "same-table" if same_table else "different-table",
                    "assessment": ("same-table variant" if same_table
                                   else "same purpose across tables"),
                })
    matches.sort(key=lambda m: (m["purpose"], m["a"], m["b"]))
    return matches


def write_report(matches: list[dict], out_dir: str | Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "column-matches.json").write_text(
        json.dumps(matches, indent=2), encoding="utf-8")
    lines = [
        "# Column purpose matches", "",
        "The LLM read every column in each table, named a business purpose, and "
        "these pairs share a purpose. Proposals only; nothing was merged.", "",
        "| Purpose | A | B | Context |",
        "|---|---|---|---|",
    ]
    for m in matches:
        lines.append(f"| {m['purpose']} | {m['a']} | {m['b']} | {m['context']} |")
    if not matches:
        lines.append("| — | No shared purposes | | |")
    path = out / "column-matches.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
