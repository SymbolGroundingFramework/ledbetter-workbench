"""Published snapshots: an immutable release of the current register.

An export directory is a working artifact. A release is a frozen copy with a
manifest: what was included, how many things it contains, and content hashes so
two releases can be compared or verified later.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .exporters import run_export
from .store import Store

MANIFEST = "snapshot.json"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create(store: Store, base: str | Path, label: str = "") -> dict:
    base = Path(base)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot_id = stamp + (f"--{_slug(label)}" if label else "")
    folder = base / "releases" / snapshot_id
    folder.mkdir(parents=True, exist_ok=True)

    exported = run_export(store, folder, formats=["skos"])
    counts = exported.get("counts", {})
    files = {}
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.name != MANIFEST:
            files[str(path.relative_to(folder))] = _sha256(path)
    classes = [{"key": f"{row['system']}|{row['department']}|"
                       f"{(row['label'] or '').lower()}",
                "label": row["label"], "unit": row["system"],
                "department": row["department"]}
               for row in store.conn.execute(
                   """SELECT system, department, label FROM type_candidate
                      WHERE kind='class' ORDER BY system, department, label""")]
    links = [{"key": "|".join(sorted((row["system_a"], row["system_b"])))
                      + f"|{row['relation']}",
              "a": row["label_a"], "b": row["label_b"],
              "relation": row["relation"], "status": row["status"]}
             for row in store.conn.execute(
                 """SELECT system_a, system_b, label_a, label_b, relation, status
                    FROM system_link ORDER BY label_a""")]
    manifest = {
        "snapshot_id": snapshot_id,
        "classes": classes,
        "links": links,
        "label": label,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "counts": counts,
        "domains": sorted(path.name for path in (folder / "domains").glob("*")
                          if path.is_dir()) if (folder / "domains").is_dir() else [],
        "files": files,
    }
    (folder / MANIFEST).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def snapshots(base: str | Path) -> list[dict]:
    root = Path(base) / "releases"
    if not root.is_dir():
        return []
    found = []
    for manifest_path in sorted(root.glob(f"*/{MANIFEST}"), reverse=True):
        try:
            found.append(json.loads(manifest_path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return found


def diff(older: dict, newer: dict) -> dict:
    """What changed between two releases, in register terms."""
    old_classes = {row["key"]: row for row in older.get("classes", [])}
    new_classes = {row["key"]: row for row in newer.get("classes", [])}
    old_links = {row["key"]: row for row in older.get("links", [])}
    new_links = {row["key"]: row for row in newer.get("links", [])}
    classes_added = [new_classes[key] for key in new_classes.keys() - old_classes.keys()]
    classes_removed = [old_classes[key] for key in old_classes.keys() - new_classes.keys()]
    links_added = [new_links[key] for key in new_links.keys() - old_links.keys()]
    links_removed = [old_links[key] for key in old_links.keys() - new_links.keys()]
    status_changed = [
        {"from": old_links[key]["status"], "to": new_links[key]["status"],
         "a": new_links[key]["a"], "b": new_links[key]["b"]}
        for key in old_links.keys() & new_links.keys()
        if old_links[key]["status"] != new_links[key]["status"]]
    counts: dict[str, dict] = {}
    keys = set(older.get("counts", {})) | set(newer.get("counts", {}))
    for key in keys:
        before = older.get("counts", {}).get(key)
        after = newer.get("counts", {}).get(key)
        if before != after:
            counts[key] = {"before": before, "after": after}
    domains_before = set(older.get("domains", []))
    domains_after = set(newer.get("domains", []))
    return {
        "from": older.get("snapshot_id"),
        "to": newer.get("snapshot_id"),
        "counts": counts,
        "domains_added": sorted(domains_after - domains_before),
        "domains_removed": sorted(domains_before - domains_after),
        "classes_added": classes_added,
        "classes_removed": classes_removed,
        "links_added": links_added,
        "links_removed": links_removed,
        "status_changed": status_changed,
    }
