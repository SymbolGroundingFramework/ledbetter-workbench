"""Corpus registration: walk a folder, hash every file, detect its kind."""
from __future__ import annotations

import hashlib
import shutil
import tarfile
import zipfile
from pathlib import Path

import yaml

from .store import Store, now

SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", "out", "dist",
             "build", ".corpus_cache"}
ARCHIVE_SUFFIXES = (".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")
CACHE_ROOT = Path(".corpus_cache")
EXT_KIND = {
    ".sql": "ddl",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".md": "document",
    ".txt": "document",
    ".docx": "document",
    ".pdf": "document",
    ".html": "document",
    ".json": "catalog",
    ".avsc": "catalog",
    ".jsonl": "catalog",
    ".csv": "glossary",
    ".tsv": "glossary",
    ".xlsx": "glossary",
    ".xml": "other",
    ".mbox": "email",
    ".eml": "email",
    ".msg": "email",
    ".py": "code",
    ".cs": "code",
    ".java": "code",
    ".ts": "code",
    ".js": "code",
    ".tsx": "code",
    ".jsx": "code",
    ".c": "code",
    ".h": "code",
    ".cpp": "code",
    ".cc": "code",
    ".cxx": "code",
    ".hpp": "code",
    ".hh": "code",
    ".rs": "code",
    ".go": "code",
    ".kt": "code",
    ".kts": "code",
    ".rb": "code",
    ".php": "code",
    ".swift": "code",
    ".scala": "code",
    ".dart": "code",
    ".lua": "code",
    ".pl": "code",
    ".pm": "code",
    ".zig": "code",
    ".fs": "code",
    ".vb": "code",
    ".proto": "code",
    ".graphql": "code",
    ".ttl": "ontology",
    ".rdf": "ontology",
    ".owl": "ontology",
}


def detect_kind(path: Path) -> str:
    """Extension first, then content sniffing, else unknown (never a crash)."""
    suffix = path.suffix.lower()
    if suffix in (".csv", ".tsv"):
        # A glossary is a named artifact, not every delimited file.
        return "glossary" if "glossar" in str(path).lower() else "other"
    kind = EXT_KIND.get(suffix)
    if kind:
        return kind
    try:
        head = path.open("rb").read(4096)
    except OSError:
        return "unknown"
    if head.startswith(b"%PDF"):
        return "document"
    if head.startswith(b"PK\x03\x04"):
        return "other"
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        return "other"                  # legacy Office / OLE
    if b"<html" in head.lower() or head.lstrip().lower().startswith(b"<!doctype"):
        return "document"
    if _looks_like_text(head):
        return "document"
    return "unknown"


def _looks_like_text(data: bytes) -> bool:
    if not data or b"\x00" in data:
        return False
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = data.decode("cp1252")
        except UnicodeDecodeError:
            return False
    if not text:
        return False
    printable = sum(1 for ch in text if ch.isprintable() or ch in "\r\n\t")
    return printable / len(text) >= 0.90


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_files(root: Path):
    for p in sorted(root.rglob("*")):
        if p.is_dir():
            continue
        if any(part in SKIP_DIRS or part.startswith(".") for part in p.relative_to(root).parts):
            continue
        if p.name.endswith((".db", ".pyc")):
            continue
        if p.name.lower() in ("scope.yaml", "scope.yml", "corpus.yaml"):
            continue
        yield p


def register(root: str | Path, store: Store) -> list[dict]:
    root = Path(root).resolve()
    if not root.exists():
        raise FileNotFoundError(root)
    files = [root] if root.is_file() else list(iter_files(root))
    rows = []
    manifests: dict[Path, dict | None] = {}
    for path in files:
        system, department = _scope_for(path, root, manifests)
        context = _context_for(path, root, manifests)
        if path.name.lower().endswith(ARCHIVE_SUFFIXES):
            members = _extract_archive(path)
            if members:
                for member, rel in members:
                    rows.append(_register_file(member, store,
                                               display=f"{path.name}/{rel}",
                                               system=system, department=department,
                                               context=context))
                continue
        rel = path.name if root.is_file() else str(path.relative_to(root))
        rows.append(_register_file(path, store, display=rel,
                                   system=system, department=department,
                                   context=context))
    return rows


def _slug(text: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_") or "default"


def _manifest_at(directory: Path, cache: dict[Path, dict | None]) -> dict | None:
    if directory in cache:
        return cache[directory]
    found = None
    for name in ("scope.yaml", "scope.yml", "corpus.yaml"):
        path = directory / name
        if path.is_file():
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    found = data
                    break
            except (OSError, yaml.YAMLError):
                pass
    cache[directory] = found
    return found


def _manifest_for(directory: Path, root: Path,
                  cache: dict[Path, dict | None]) -> dict | None:
    current = directory
    while True:
        manifest = _manifest_at(current, cache)
        if manifest:
            return manifest
        if current == root or current.parent == current:
            return None
        current = current.parent


def _context_for(path: Path, root: Path,
                 cache: dict[Path, dict | None]) -> str:
    manifest = _manifest_for(path.parent, root, cache)
    declared = str((manifest or {}).get("context") or "").strip()
    if declared:
        return declared
    try:
        parts = [p.lower() for p in path.relative_to(root).parts]
    except ValueError:
        return ""
    if "contexts" in parts:
        index = parts.index("contexts")
        if index + 1 < len(parts):
            return parts[index + 1]
    return ""


def _path_scope(path: Path, root: Path) -> tuple[str, str]:
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        return root.stem, ""
    system = root.name if root.is_dir() else root.stem
    department = ""
    if parts and parts[0].lower() in {"systems", "companies", "business_units", "units"}:
        if len(parts) > 1:
            system = parts[1]
        markers = ("departments", "domains")
        if any(marker in (p.lower() for p in parts) for marker in markers):
            idx = next(i for i, p in enumerate(parts)
                       if p.lower() in markers)
            if idx + 1 < len(parts):
                department = parts[idx + 1]
    return system, department


def _scope_for(path: Path, root: Path,
               cache: dict[Path, dict | None] | None = None) -> tuple[str, str]:
    """Nearest scope.yaml wins; path convention is the fallback."""
    cache = cache if cache is not None else {}
    system, department = _path_scope(path, root)
    manifest = _manifest_for(path.parent, root, cache)
    if not manifest:
        return system, department
    kind = str(manifest.get("kind") or "").lower()
    name = str(manifest.get("name") or "")
    declared_system = manifest.get("system")
    declared_dept = manifest.get("department")
    if not kind:
        # Be forgiving: `department:` or `system:` alone declares the scope.
        if declared_dept:
            kind = "department"
        elif declared_system:
            kind = "business_unit"
    if kind in {"business_unit", "system", "company", "unit"}:
        system = str(declared_system or _slug(name) or system)
        department = ""
    elif kind == "department":
        system = str(declared_system or system)
        department = str(declared_dept or _slug(name) or department)
    elif kind == "group":
        system = str(declared_system or _slug(name) or system)
        department = ""
    return system, department


def undeclared_scope(root: str | Path, rows: list[dict]) -> list[str]:
    """Files with no explicit system/department scope manifest.

    The path fallback still runs; this is a warning list, not a refusal.
    """
    root = Path(root).resolve()
    cache: dict[Path, dict | None] = {}
    missing: list[str] = []
    for row in rows:
        path = Path(row["uri"])
        manifest = _manifest_for(path.parent, root, cache)
        data = manifest or {}
        kind = str(data.get("kind") or "").lower()
        declared = bool(data.get("department") or data.get("system"))
        if not manifest or (kind == "group" and not declared) or \
                (not kind and not declared):
            missing.append(row.get("name") or str(path))
    return missing


def _store_bytes(store: Store, path: Path, digest: str) -> Path:
    """Keep the captured revision, so evidence survives a file being edited.

    Content-addressed: the path is the hash, so two captures of the same bytes
    share one copy and the record of origin stays separate.
    """
    root = Path(store.path).parent / "evidence" / "raw"
    root.mkdir(parents=True, exist_ok=True)
    dest = root / digest
    if not dest.exists():
        shutil.copyfile(path, dest)
    return dest


def _register_file(path: Path, store: Store, display: str, system: str,
                   department: str = "", context: str = "") -> dict:
    kind = detect_kind(path)
    digest = sha256(path)
    _store_bytes(store, path, digest)
    source_id = store.add_source(
        kind=kind,
        uri=str(path),
        display_name=display,
        sha256=digest,
        byte_size=path.stat().st_size,
        captured_at=now(),
        system=system,
        department=department,
        context=context,
    )
    return {"source_id": source_id, "kind": kind, "uri": str(path),
            "name": display, "system": system, "department": department}


def _extract_archive(path: Path) -> list[tuple[Path, str]]:
    """Extract zip/tar to a cache keyed by content hash, safely and bounded."""
    digest = sha256(path)[:16]
    dest = CACHE_ROOT / digest
    if dest.exists():
        return [(p, str(p.relative_to(dest))) for p in iter_files(dest)]
    dest.mkdir(parents=True, exist_ok=True)
    extracted: list[tuple[Path, str]] = []
    total = 0
    try:
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as archive:
                for info in archive.infolist():
                    if info.is_dir() or info.file_size > 512 * 1024 * 1024:
                        continue
                    target = _safe_member(dest, info.filename)
                    if target is None:
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(info) as src, target.open("wb") as out:
                        shutil.copyfileobj(src, out, length=1 << 20)
                    total += info.file_size
                    if total > 4 * 1024 * 1024 * 1024:
                        break
                    extracted.append((target, info.filename))
        else:
            with tarfile.open(path) as archive:
                for member in archive:
                    if not member.isfile() or member.size > 512 * 1024 * 1024:
                        continue
                    target = _safe_member(dest, member.name)
                    if target is None:
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    src = archive.extractfile(member)
                    if src is None:
                        continue
                    with src, target.open("wb") as out:
                        shutil.copyfileobj(src, out, length=1 << 20)
                    total += member.size
                    if total > 4 * 1024 * 1024 * 1024:
                        break
                    extracted.append((target, member.name))
    except (zipfile.BadZipFile, tarfile.TarError, OSError):
        shutil.rmtree(dest, ignore_errors=True)
        return []
    return extracted


def _safe_member(dest: Path, name: str) -> Path | None:
    target = (dest / name).resolve()
    try:
        target.relative_to(dest.resolve())
    except ValueError:
        return None                      # path traversal
    if target.name.startswith("."):
        return None
    return target
