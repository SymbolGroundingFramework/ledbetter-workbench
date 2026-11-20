"""Generic ETL-spec lineage: source -> target declarations in XML/JSON/YAML.

There are dozens of ETL products and each has its own file format. Rather than a
parser per vendor, this reads the one thing they all encode: a source and a
target near each other, under directional keys. Recognized tools are labelled;
unrecognized ones are still scanned, with lower confidence.

These are candidate data-movement facts, never semantic equivalence.
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

SOURCE_KEYS = ("source", "src", "from", "input", "origin", "extract", "reader",
               "source_table", "sourcetable", "sourceobject")
TARGET_KEYS = ("target", "tgt", "to", "output", "destination", "sink", "load",
               "writer", "target_table", "targettable", "targetobject")
TABLE_HINT_KEYS = ("table", "tablename", "table_name", "dataset", "object",
                   "entity", "name")
_IDENT = re.compile(r"^[A-Za-z_][\w$#]*([.][A-Za-z_][\w$#]*){0,3}$")

TOOL_MARKERS = (
    ("ssis", ("DTS:Executable", "www.microsoft.com/SqlServer/Dts")),
    ("adf", ('"type": "Copy"', '"type":"Copy"', "AzureDataFactory", "CopyActivity")),
    ("matillion", ('"components"', "Matillion", '"orchestration"')),
    ("informatica", ("POWERMART", "INFORMATICA")),
    ("talend", ("Talend", "<talendfile", "talendfile:")),
    ("pentaho", ("<transformation>", "<step>", "kettle")),
    ("airbyte", ("airbyte", "destinationSyncMode")),
    ("fivetran", ("fivetran",)),
)


def detect(text: str, suffix: str = "") -> str:
    lowered = text[:80_000]
    for tool, markers in TOOL_MARKERS:
        if any(marker.lower() in lowered.lower() for marker in markers):
            return tool
    return {".dtsx": "ssis", ".ktr": "pentaho", ".kjb": "pentaho",
            ".item": "talend"}.get(suffix.lower(), "generic")


def _identifier(value) -> str:
    if not isinstance(value, str):
        return ""
    text = value.strip().strip("[]\"")
    text = ".".join(part.strip().strip("[]\"") for part in text.split("."))
    if not _IDENT.match(text):
        return ""
    if text.lower() in ("true", "false", "null", "none"):
        return ""
    return text


def _collect(value, key: str = "") -> list[str]:
    """Directional value to table names: strings, {table|name: ...}, or lists."""
    found: list[str] = []
    if isinstance(value, str):
        name = _identifier(value)
        if name:
            found.append(name)
    elif isinstance(value, dict):
        for hint in TABLE_HINT_KEYS:
            if hint in value:
                found.extend(_collect(value[hint]))
        if not found:
            for item in value.values():
                found.extend(_collect(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_collect(item))
    return found


def _edges_from_dict(node: dict, locator: str, tool: str) -> list[dict]:
    edges = []
    sources: list[str] = []
    targets: list[str] = []
    for key, value in node.items():
        lowered = str(key).lower()
        if lowered in SOURCE_KEYS:
            sources.extend(_collect(value, lowered))
        elif lowered in TARGET_KEYS:
            targets.extend(_collect(value, lowered))
    for source in dict.fromkeys(sources):
        for target in dict.fromkeys(targets):
            if source != target:
                edges.append({"source": source, "target": target,
                              "kind": f"etl:{tool}", "sql": f"{locator} ({tool})"})
    return edges


def _walk_json(data, locator: str, tool: str, out: list[dict]) -> None:
    if isinstance(data, dict):
        out.extend(_edges_from_dict(data, locator, tool))
        for key, value in data.items():
            _walk_json(value, f"{locator}/{key}", tool, out)
    elif isinstance(data, list):
        for index, item in enumerate(data):
            _walk_json(item, f"{locator}[{index}]", tool, out)


def _walk_xml(root, tool: str, out: list[dict]) -> None:
    for element in root.iter():
        tag = element.tag.split("}")[-1]
        sources, targets = [], []
        for key, value in element.attrib.items():
            lowered = key.split("}")[-1].lower()
            if lowered in SOURCE_KEYS:
                name = _identifier(value)
                if name:
                    sources.append(name)
            elif lowered in TARGET_KEYS:
                name = _identifier(value)
                if name:
                    targets.append(name)
        text = (element.text or "").strip()
        if text and tag.lower() in SOURCE_KEYS:
            sources.append(_identifier(text))
        if text and tag.lower() in TARGET_KEYS:
            targets.append(_identifier(text))
        sources = [s for s in sources if s]
        targets = [t for t in targets if t]
        for source in dict.fromkeys(sources):
            for target in dict.fromkeys(targets):
                if source != target:
                    out.append({"source": source, "target": target,
                                "kind": f"etl:{tool}",
                                "sql": f"<{tag}> ({tool})"})


def extract(text: str, suffix: str = "") -> list[dict]:
    """Candidate source->target edges from an ETL specification."""
    if not (text or "").strip():
        return []
    tool = detect(text, suffix)
    edges: list[dict] = []
    try:
        if text.lstrip().startswith(("{", "[")):
            _walk_json(json.loads(text), "$", tool, edges)
        elif text.lstrip().startswith("<"):
            _walk_xml(ET.fromstring(text), tool, edges)
    except (ValueError, ET.ParseError, RecursionError):
        return []
    unique = {(e["source"], e["target"], e["kind"]): e for e in edges}
    return list(unique.values())
