"""Deterministic Python code extraction: classes, docstrings, enum values.

Code is not a table, so these candidates cite `file:line` spans directly.
"""
from __future__ import annotations

import ast

from .model import Candidate, Gap


def parse_python(text: str, source_name: str) -> tuple[list[Candidate], list[Gap]]:
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return [], [Gap("other", source_name,
                        f"Python parse failed: line {exc.lineno}: {exc.msg}")]
    lines = text.splitlines()
    candidates: list[Candidate] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        line = node.lineno
        quote = lines[line - 1].strip() if 0 < line <= len(lines) else f"class {node.name}"
        doc = ast.get_docstring(node)
        candidates.append(Candidate(
            kind="class", label=node.name, anchor=node.name, line=line,
            selector_kind="line_range", selector=str(line), quoted=quote,
            definition=doc, extractor="code", evidence_kind="structural"))
        values = []
        for item in node.body:
            if isinstance(item, ast.Assign) and isinstance(item.value, ast.Constant) \
                    and isinstance(item.value.value, str):
                values.append(item.value.value)
        if values:
            candidates.append(Candidate(
                kind="value_set", label=f"{node.name} values", anchor=node.name,
                line=line, selector_kind="line_range", selector=str(line),
                quoted=quote, definition="Allowed values: " + ", ".join(values),
                extractor="code", evidence_kind="structural"))
    return candidates, []
