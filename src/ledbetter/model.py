"""Structural model shared by parsers, extractors and the store.

Deliberately small: P0 only needs tables, columns, keys, constraints and
the line each fact came from.  Everything later (senses, domains, reviews)
is a claim built on top of these rows.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Column:
    name: str
    type: str
    line: int
    nullable: bool = True
    pk: bool = False
    fk_table: str | None = None
    fk_column: str | None = None
    checks: list[tuple[str, int]] = field(default_factory=list)
    enum_values: list[str] = field(default_factory=list)
    unique: bool = False
    comment: str | None = None


@dataclass
class Table:
    name: str
    line: int
    columns: list[Column] = field(default_factory=list)
    pk: list[str] = field(default_factory=list)
    unique: list[tuple[list[str], int]] = field(default_factory=list)
    checks: list[tuple[str, int]] = field(default_factory=list)
    comment: str | None = None
    origin: str = "ddl"          # ddl | dbt
    is_view: bool = False
    role: str | None = None
    source_id: str | None = None


@dataclass
class Candidate:
    """One proposed type-layer row, before it is written to the store."""
    kind: str                    # class | property | relation | value_set | constraint | definition
    label: str
    anchor: str                  # table or table.column
    line: int
    selector_kind: str = "table_column"
    selector: str = ""
    quoted: str | None = None
    definition: str | None = None
    role_code: str | None = None
    evidence_kind: str = "structural"
    extractor: str = "ddl"
    confidence: float | None = None
    source_id: str | None = None
    system: str | None = None
    department: str | None = None
    context: str | None = None
    data_type: str | None = None
    kind_hint: str | None = None    # entity | event | role | value, when a model proposed it


@dataclass
class Gap:
    kind: str                    # unresolved_term | missing_parent | invalid_role | no_evidence | conflict | other
    subject: str
    reason: str
    selector: str | None = None


@dataclass
class Definition:
    """One definitional assertion, with its holder and span."""
    term: str
    definition: str
    holder: str
    line: int
    asserted_at: str | None = None
    role: str | None = None
    source_label: str | None = None
    extractor: str = "doc"
    selector_kind: str = "line_range"
    selector: str | None = None
    assertion_mode: str = "stated"
    polarity: str = "positive"
    conditions: str = ""
    exceptions: str = ""
