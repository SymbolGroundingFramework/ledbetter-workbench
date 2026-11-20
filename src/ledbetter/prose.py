"""Deterministic prose extraction: definitions, holders, dates.

P1 has no LLM in this path by design.  It reads what is already written in
definitional form and leaves everything else as a gap.
"""
from __future__ import annotations

import re

from .model import Definition

HEADING = re.compile(r"^(#{2,6})\s+(.+?)\s*$")
BULLET = re.compile(r"^\s*[-*]\s+(.*)$")
BOLD_LABEL = re.compile(r"^\*\*(.+?)\*\*\s*:?\s*")
HOLDER = re.compile(r"\bHolder:\s*(.+?)\s*$", re.I)
DATE = re.compile(r"\b((?:19|20)\d{2}-\d{2}-\d{2})\b")
SENTENCE = re.compile(
    r"(?P<term>[A-Z][A-Za-z0-9 _\-]{2,40}?)\s+"
    r"(?:means|refers to|is defined as)\s+"
    r"(?P<definition>.{8,300}?)(?:\.|$)",
    re.I,
)
COLON = re.compile(r"^\s*\**([A-Z][A-Za-z0-9 _\-]{1,40}?)\**\s*:\s+(.{8,300})$")
# The most common definition sentence in real prose: "A customer is a party
# that buys goods." Not a taxonomy claim ("is a kind of") and not a negation
# ("is not an active customer") — those are handled elsewhere.
COPULA = re.compile(
    r"^\s*(?:An?|The)?\s*(?P<term>[A-Za-z][A-Za-z0-9 _\-]{1,40}?)\s+is\s+"
    r"(?P<definition>(?:a|an|the)\s+.{8,300}?)\s*\.?\s*$", re.I)
_COPULA_SKIP = ("a kind of", "a type of", "a subclass of", "not ", "also ")
COLON_LABELS = {"note", "warning", "example", "source", "owner", "holder",
                "date", "status", "see", "ref", "figure", "table", "scope",
                "purpose", "summary", "background", "decision"}
PLACEHOLDER = re.compile(
    r"^(tbd|tba|todo|n/?a|none|null|unknown|placeholder|"
    r"see (above|below)|as discussed|not applicable)\b", re.I)


def parse_markdown(text: str) -> list[Definition]:
    lines = text.splitlines()
    records: list[Definition] = []
    term: str | None = None
    term_line = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        heading = HEADING.match(line)
        if heading:
            term = heading.group(2).strip().strip("*").strip()
            term_line = i + 1
            i += 1
            continue

        bullet = BULLET.match(line)
        if bullet and term:
            start = i + 1
            block = [bullet.group(1)]
            j = i + 1
            while j < len(lines) and lines[j].strip() and not BULLET.match(lines[j]) \
                    and not HEADING.match(lines[j]):
                block.append(lines[j].strip())
                j += 1
            record = _definition_from_block(" ".join(block), term, start)
            if record:
                records.append(record)
            i = j
            continue

        # Glossary form: "Customer: the party that buys goods."
        colon = COLON.match(line)
        if colon:
            label = colon.group(1).strip()
            definition = colon.group(2).strip()
            if (label.lower() not in COLON_LABELS
                    and not PLACEHOLDER.match(definition)):
                records.append(Definition(term=label, definition=definition,
                                          holder="unattributed", line=i + 1))
                i += 1
                continue

        # "A customer is a party that buys goods." — a definition, unless it is
        # a taxonomy claim, a negation, or a vague statement.
        copula = COPULA.match(line) if not heading else None
        if copula is not None:
            term_text = copula.group("term").strip()
            definition = copula.group("definition").strip()
            low = definition.lower()
            valid = (
                term_text.lower() not in COLON_LABELS
                and len(term_text) > 2
                and not any(low.startswith(skip) for skip in _COPULA_SKIP)
                and not PLACEHOLDER.match(definition)
            )
            if valid:
                records.append(Definition(
                    term=term_text, definition=definition,
                    holder="unattributed", line=i + 1))
                i += 1
                continue

        # A plain sentence under a term heading, e.g. "Active customer means ...".
        if term and line.strip() and not line.strip().startswith(("*", "-", "|", ">")):
            sentence = SENTENCE.search(line)
            if sentence and term.lower() in sentence.group("term").lower():
                records.append(Definition(
                    term=term,
                    definition=sentence.group("definition").strip(),
                    holder="unattributed",
                    line=i + 1,
                ))
        i += 1
    return records


def _definition_from_block(block: str, term: str, line: int) -> Definition | None:
    source_label = None
    label = BOLD_LABEL.match(block)
    if label:
        source_label = label.group(1).strip()
        block = block[label.end():]

    holder_match = HOLDER.search(block)
    holder, role, asserted = "unattributed", None, None
    if holder_match:
        holder, role, asserted = _parse_holder(holder_match.group(1))
        block = block[:holder_match.start()]
    else:
        date = DATE.search(block)
        if date:
            asserted = date.group(1)

    label_is_definition = bool(source_label and "definition" in source_label.lower())
    if not holder_match and not label_is_definition:
        # A bullet under a heading is not automatically a definition.
        return None

    definition = re.sub(r"\s+", " ", block).strip().rstrip(".").strip()
    if len(definition) < 8 or PLACEHOLDER.match(definition):
        return None
    return Definition(
        term=term,
        definition=definition,
        holder=holder,
        line=line,
        asserted_at=asserted,
        role=role,
        source_label=source_label,
    )


def _parse_holder(raw: str) -> tuple[str, str | None, str | None]:
    parts = [p.strip() for p in re.split(r"[·|;]", raw) if p.strip()]
    date = None
    role = None
    for part in parts:
        found = DATE.search(part)
        if found and not date:
            date = found.group(1)
    names = [p for p in parts if not DATE.search(p)]
    holder = names[0] if names else raw.strip()
    if len(names) > 1:
        role = names[1]
    return holder, role, date
