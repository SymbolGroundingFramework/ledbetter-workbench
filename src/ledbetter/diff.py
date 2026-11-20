"""Drift between two registers: what changed, what broke, and for CI."""
from __future__ import annotations

import json
from pathlib import Path


def load_register(path: str | Path) -> dict:
    p = Path(path)
    if p.is_dir():
        p = p / "register.json"
    if not p.exists():
        raise FileNotFoundError(f"register not found: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid register JSON in {p}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"register root must be a JSON object: {p}")
    candidates = data.get("candidates", [])
    if not isinstance(candidates, list):
        raise ValueError(f"register 'candidates' must be a list: {p}")
    for item in candidates:
        if not isinstance(item, dict) or "kind" not in item or "label" not in item:
            raise ValueError(f"register candidate is missing kind/label: {p}")
    return data


def _candidates(reg: dict) -> dict[tuple, dict]:
    return {(c["kind"], c["label"]): c for c in reg.get("candidates", [])}


def _anchor(c: dict) -> tuple:
    return (c.get("source"), str(c.get("selector") or ""))


def _defs(reg: dict) -> dict[tuple, dict]:
    return {(d["term"], d["holder"], d["definition"]): d
            for d in reg.get("definitions", [])}


def compare(old: dict, new: dict,
            baseline_label: str = "baseline", current_label: str = "current") -> dict:
    old_map, new_map = _candidates(old), _candidates(new)
    old_by_anchor = {_anchor(c): (k, c) for k, c in old_map.items()}

    added, removed, renamed, retyped, changed, standing_changed = [], [], [], [], [], []
    matched_old: set = set()

    for key, cur in new_map.items():
        prior = old_map.get(key)
        if prior is not None:
            matched_old.add(key)
            if prior.get("role") != cur.get("role"):
                retyped.append({"label": cur["label"], "kind": cur["kind"],
                                "from": prior.get("role"), "to": cur.get("role")})
            elif (prior.get("definition") or "") != (cur.get("definition") or ""):
                changed.append({"label": cur["label"], "kind": cur["kind"],
                                "from": prior.get("definition"),
                                "to": cur.get("definition")})
            if prior.get("standing") != cur.get("standing"):
                standing_changed.append({"label": cur["label"], "kind": cur["kind"],
                                         "from": prior.get("standing"),
                                         "to": cur.get("standing")})
            continue

        anchor = _anchor(cur)
        if anchor in old_by_anchor:
            old_key, prior = old_by_anchor[anchor]
            matched_old.add(old_key)
            if old_key[0] != key[0]:
                retyped.append({"label": cur["label"], "kind": cur["kind"],
                                "from": old_key[0], "to": key[0]})
            else:
                renamed.append({"from": prior["label"], "to": cur["label"],
                                "kind": cur["kind"]})
            continue
        added.append({"label": cur["label"], "kind": cur["kind"],
                      "role": cur.get("role")})

    for key, prior in old_map.items():
        if key not in matched_old:
            removed.append({"label": prior["label"], "kind": prior["kind"],
                            "role": prior.get("role")})

    old_defs, new_defs = _defs(old), _defs(new)
    defs_added = [{"term": k[0], "holder": k[1]} for k in new_defs.keys() - old_defs.keys()]
    defs_removed = [{"term": k[0], "holder": k[1]} for k in old_defs.keys() - new_defs.keys()]

    summary = {
        "added": len(added), "removed": len(removed), "renamed": len(renamed),
        "retyped": len(retyped), "changed": len(changed),
        "standing_changed": len(standing_changed),
        "definitions_added": len(defs_added),
        "definitions_removed": len(defs_removed),
    }
    drift = any(summary.values())
    breaking = bool(removed or retyped)
    return {
        "baseline": baseline_label,
        "current": current_label,
        "summary": summary,
        "added": added,
        "removed": removed,
        "renamed": renamed,
        "retyped": retyped,
        "changed": changed,
        "standing_changed": standing_changed,
        "definitions_added": defs_added,
        "definitions_removed": defs_removed,
        "drift": drift,
        "breaking": breaking,
    }


def write_report(result: dict, out_dir: str | Path) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    s = result["summary"]
    lines = [
        "# Drift report",
        "",
        f"Baseline {result['baseline']} → current {result['current']}",
        "",
        "## Summary",
        "",
        "| Change | Count |",
        "|---|---|",
    ]
    for key in ("added", "removed", "renamed", "retyped", "changed",
                "standing_changed", "definitions_added", "definitions_removed"):
        lines.append(f"| {key.replace('_', ' ')} | {s[key]} |")
    lines += ["", f"**Drift:** {'yes' if result['drift'] else 'no'} · "
              f"**breaking:** {'yes' if result['breaking'] else 'no'}", ""]

    def section(title, items, fmt):
        lines.extend([f"## {title}", ""])
        if not items:
            lines.append("None.")
        for item in items:
            lines.append(fmt(item))
        lines.append("")

    section("Added", result["added"],
            lambda i: f"- [{i['kind']}] {i['label']}")
    section("Removed", result["removed"],
            lambda i: f"- [{i['kind']}] {i['label']}")
    section("Renamed", result["renamed"],
            lambda i: f"- [{i['kind']}] {i['from']} → {i['to']}")
    section("Retyped", result["retyped"],
            lambda i: f"- [{i['kind']}] {i['label']}: {i['from']} → {i['to']}")
    section("Definition changed", result["changed"],
            lambda i: f"- [{i['kind']}] {i['label']}")
    section("Standing changed", result["standing_changed"],
            lambda i: f"- [{i['kind']}] {i['label']}: {i['from']} → {i['to']}")
    section("Definitions added", result["definitions_added"],
            lambda i: f"- {i['term']} ({i['holder']})")
    section("Definitions removed", result["definitions_removed"],
            lambda i: f"- {i['term']} ({i['holder']})")

    md = out / "drift.md"
    js = out / "drift.json"
    md.write_text("\n".join(lines), encoding="utf-8")
    js.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return md, js
