"""Check product-owned text for common British spellings.

Customer corpora, vendored code, build output, and superseded drafts are skipped.
This is a guide, not an auto-fixer: a quoted customer sentence may legitimately
use British spelling, so findings need a human look.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {"corpus", "demo_corpus", "vendor", "dist", "build", ".venv", ".git",
        "screens", "_superseded", "node_modules", ".pytest_cache", "__pycache__"}
VARIANTS = {
    "analyse": "analyze", "analysed": "analyzed", "analysing": "analyzing",
    "behaviour": "behavior", "behaviours": "behaviors",
    "cancelled": "canceled", "cancelling": "canceling",
    "catalogue": "catalog", "catalogues": "catalogs",
    "centre": "center", "centres": "centers",
    "colour": "color", "colours": "colors",
    "defence": "defense", "fulfil": "fulfill",
    "grey": "gray", "labelled": "labeled", "labelling": "labeling",
    "licence": "license", "litre": "liter", "litres": "liters",
    "metre": "meter", "metres": "meters",
    "modelling": "modeling", "modelled": "modeled",
    "normalise": "normalize", "normalised": "normalized",
    "organise": "organize", "organised": "organized",
    "prioritise": "prioritize", "prioritised": "prioritized",
    "programme": "program", "programmes": "programs",
    "recognise": "recognize", "recognised": "recognized",
    "signalling": "signaling", "signalled": "signaled",
    "travelled": "traveled", "travelling": "traveling",
    "utilise": "utilize", "utilised": "utilized",
}
PATTERN = re.compile(r"\b(" + "|".join(sorted(VARIANTS, key=len, reverse=True)) + r")\b",
                     re.I)
MOJIBAKE = re.compile(r"â€|â†|Ã[\x80-\xbf]|Â[\x80-\xbf]|\ufffd")


def _skip(path: Path) -> bool:
    return any(part in SKIP for part in path.parts)


def main() -> int:
    findings = []
    for suffix in ("*.md", "*.py", "*.html"):
        for path in ROOT.rglob(suffix):
            if _skip(path) or path.name in {"check_writing.py", "WRITING_GUIDE.md"}:
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except OSError:
                continue
            for number, line in enumerate(lines, 1):
                for match in PATTERN.finditer(line):
                    findings.append((path, number, match.group(0),
                                     VARIANTS[match.group(0).lower()]))
                if MOJIBAKE.search(line):
                    findings.append((path, number, "mojibake", "repair UTF-8 text"))
    for path, number, found, suggestion in findings:
        print(f"{path.relative_to(ROOT)}:{number}: '{found}' -> '{suggestion}'")
    print(f"{len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
