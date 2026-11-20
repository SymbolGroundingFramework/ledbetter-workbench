"""SHACL conformance run over an exported graph.

SHACL proves conformance to shapes, not truth. The report says which shapes
were checked and what failed; it is not a certification.
"""
from __future__ import annotations

import json
from pathlib import Path

from pyshacl import validate


def run_validate(shapes: str | Path, data: str | Path,
                 out_dir: str | Path = "dist") -> dict:
    conforms, _, report = validate(
        data_graph=str(data), shacl_graph=str(shapes), inference="none")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    result = {
        "conforms": bool(conforms),
        "shapes": str(shapes),
        "data": str(data),
        "checked_at": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).isoformat(timespec="seconds"),
        "report": report,
    }
    (out / "conformance.json").write_text(json.dumps(result, indent=2),
                                          encoding="utf-8")
    lines = [
        "# Conformance report",
        "",
        f"Shapes: `{shapes}`",
        f"Data: `{data}`",
        "",
        f"**Conforms:** {'yes' if conforms else 'no'}",
        "",
        "SHACL proves conformance to these shapes; it does not prove that a",
        "definition is true, current, or authoritative.",
        "",
        "```",
        report.strip() or "No violations reported.",
        "```",
        "",
    ]
    (out / "conformance-report.md").write_text("\n".join(lines), encoding="utf-8")
    return result
