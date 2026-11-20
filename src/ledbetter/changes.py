"""What changed in the corpus since the previous run.

A re-run that cannot say what moved is a re-run you cannot trust. Every run
already keeps `out/runs/<run_id>/run.json` with the hash of each source, so the
comparison is a lookup, not a new bookkeeping burden.
"""
from __future__ import annotations

import json
from pathlib import Path

from .store import Store


def previous_sources(out_dir: str | Path) -> dict[str, str]:
    """display_name -> sha256 from the most recent earlier run."""
    runs = Path(out_dir) / "runs"
    if not runs.is_dir():
        return {}
    for folder in sorted((p for p in runs.iterdir() if p.is_dir()), reverse=True):
        manifest = folder / "run.json"
        if not manifest.is_file():
            continue
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        return {s["display_name"]: s["sha256"] for s in data.get("sources", [])}
    return {}


def screen(store: Store, out_dir: str | Path) -> dict:
    before = previous_sources(out_dir)
    # A file that no longer exists on disk is a removal, not a quiet no-op.
    after = {s["display_name"]: s["sha256"] for s in store.sources()
             if Path(s["uri"]).exists()}
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    common = set(before) & set(after)
    changed = sorted(name for name in common if before[name] != after[name])
    return {
        "baseline": bool(before),
        "added": added,
        "removed": removed,
        "changed": changed,
        "unchanged": len(common) - len(changed),
        "files_before": len(before),
        "files_after": len(after),
    }


def total(changes: dict) -> int:
    return len(changes["added"]) + len(changes["removed"]) + len(changes["changed"])


def write(out_dir: str | Path, changes: dict) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "changes.json").write_text(json.dumps(changes, indent=2),
                                      encoding="utf-8")
    lines = ["# What changed since the previous run", ""]
    if not changes["baseline"]:
        lines += ["No earlier run in this output folder, so every file is new.",
                  ""]
    lines += [
        f"**{total(changes)} change(s)** · {changes['unchanged']} file(s) unchanged"
        f" · {changes['files_before']} before, {changes['files_after']} now",
        "",
        "A changed file is the same path with a different content hash. Renames",
        "appear as one removal and one addition.",
        "",
    ]
    for label, key in (("Added", "added"), ("Removed", "removed"),
                       ("Changed", "changed")):
        rows = changes[key]
        lines.append(f"## {label} ({len(rows)})")
        lines.append("")
        lines.extend([f"- `{name}`" for name in rows] or ["- none"])
        lines.append("")
    path = out / "change-report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
