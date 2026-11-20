"""Interface schemas: OpenAPI and Avro become classes and properties.

These are the contracts services actually agree on, so they are first-class
evidence for concepts, not prose. Only declared schemas are read; examples and
free-form payloads are ignored.
"""
from __future__ import annotations

import json

from .model import Candidate


def _candidate(kind: str, label: str, definition: str, line: int,
               quoted: str, extractor: str) -> Candidate:
    return Candidate(kind=kind, label=label, anchor=label, line=line,
                     selector_kind="line_range", selector=str(line),
                     quoted=quoted[:200], definition=definition or None,
                     extractor=extractor, confidence=0.7,
                     evidence_kind="structural")


def _load(text: str):
    try:
        return json.loads(text)
    except ValueError:
        return None


def openapi_candidates(text: str, filename: str) -> list[Candidate]:
    data = _load(text)
    if not isinstance(data, dict):
        return []
    if not ("openapi" in data or "swagger" in data):
        return []
    components = data.get("components") or {}
    schemas = components.get("schemas") or data.get("definitions") or {}
    if not isinstance(schemas, dict):
        return []
    out: list[Candidate] = []
    for name, schema in schemas.items():
        if not isinstance(schema, dict):
            continue
        definition = str(schema.get("description") or "").strip()
        out.append(_candidate("class", name, definition, 0, name,
                              "schema:openapi"))
        properties = schema.get("properties")
        if isinstance(properties, dict):
            for prop_name, prop in properties.items():
                prop_definition = ""
                if isinstance(prop, dict):
                    prop_definition = str(prop.get("description") or "")
                out.append(_candidate("property", f"{name}.{prop_name}",
                                      prop_definition, 0,
                                      f"{name}.{prop_name}", "schema:openapi"))
    return out


def avro_candidates(text: str, filename: str) -> list[Candidate]:
    data = _load(text)
    if isinstance(data, dict):
        records = [data]
    elif isinstance(data, list):
        records = [item for item in data if isinstance(item, dict)]
    else:
        return []
    out: list[Candidate] = []
    for record in records:
        if record.get("type") != "record" or not record.get("name"):
            continue
        name = str(record["name"])
        out.append(_candidate("class", name, str(record.get("doc") or ""),
                              0, name, "schema:avro"))
        for field in record.get("fields") or []:
            if not isinstance(field, dict) or not field.get("name"):
                continue
            out.append(_candidate("property", f"{name}.{field['name']}",
                                  str(field.get("doc") or ""), 0,
                                  f"{name}.{field['name']}", "schema:avro"))
    return out


def parse_schema(text: str, filename: str) -> list[Candidate]:
    """Try each supported schema format; return nothing if none matches."""
    return openapi_candidates(text, filename) or avro_candidates(text, filename)
