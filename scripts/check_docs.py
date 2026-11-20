"""Verify the in-app documentation index has real files and no duplicates."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ledbetter.docs import DOCS  # noqa: E402

problems = []
seen_slugs = set()
seen_files = set()
for entry in DOCS:
    slug, filename = entry["slug"], entry["file"]
    if slug in seen_slugs:
        problems.append(f"duplicate slug: {slug}")
    if filename in seen_files:
        problems.append(f"duplicate file: {filename}")
    seen_slugs.add(slug)
    seen_files.add(filename)
    if not (ROOT / filename).is_file():
        problems.append(f"missing file: {filename}")
index_text = (ROOT / "DOCS.md").read_text(encoding="utf-8")
for entry in DOCS:
    if entry["file"] not in index_text:
        problems.append(f"DOCS.md does not index {entry['file']}")

for problem in problems:
    print(problem)
print(f"{len(DOCS)} indexed document(s); {len(problems)} problem(s)")
raise SystemExit(1 if problems else 0)
