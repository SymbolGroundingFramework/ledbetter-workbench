"""Portable ontology evidence bundle: register + reports + exports + hashes."""
from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

from . import __version__
from .store import now

BUNDLE_NAME = "ontology-bundle.zip"
SKIP = {BUNDLE_NAME, "SHA256SUMS.txt"}


def _files(folder: Path, prefix: str) -> list[tuple[str, Path]]:
    if not folder.is_dir():
        return []
    return [(f"{prefix}/{p.name}", p) for p in sorted(folder.iterdir())
            if p.is_file() and p.name not in SKIP]


def build_bundle(analysis_dir: str | Path = "out",
                 export_dir: str | Path = "dist",
                 target: str | Path | None = None) -> tuple[Path, int]:
    analysis = Path(analysis_dir)
    exports = Path(export_dir)
    if not analysis.is_dir() and not exports.is_dir():
        raise FileNotFoundError("no analysis or export directory to bundle")
    target = Path(target) if target else exports / BUNDLE_NAME
    target.parent.mkdir(parents=True, exist_ok=True)

    entries = _files(analysis, "analysis") + _files(exports, "exports")
    hashes = []
    for arcname, path in entries:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        hashes.append(f"{digest}  {arcname}")

    manifest = {
        "format": "ledbetter-ontology-bundle",
        "version": __version__,
        "created_at": now(),
        "analysis_dir": str(analysis),
        "export_dir": str(exports),
        "files": [{"name": arc, "bytes": path.stat().st_size}
                  for arc, path in entries],
    }
    readme = f"""# Ledbetter ontology bundle

Created: {manifest['created_at']}
Version: {manifest['version']}

This package contains the evidence register, reports, and standards exports
from one analysis run. It is a projection with declared loss; it is not a
running graph or a source of truth.

- `analysis/` — register, coverage, gaps, profile, lexicon, systems, provenance
- `exports/` — SKOS, RDFS, OWL, RDF/XML, N-Triples, SHACL, Cypher, SQLite,
  JSON-LD, review pack, loss and conformance reports
- `manifest.json` — file inventory and creation metadata
- `SHA256SUMS.txt` — verify with `sha256sum -c SHA256SUMS.txt`

No credentials, no customer secrets, no vendor lock-in.
"""
    checksums = "\n".join(hashes) + "\n"

    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, path in entries:
            zf.write(path, arcname)
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
        zf.writestr("README.md", readme)
        zf.writestr("SHA256SUMS.txt", checksums)
    return target, len(entries) + 3
