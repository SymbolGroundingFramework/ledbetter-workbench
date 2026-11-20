"""Table-level alignment: summaries, hybrid retrieval, column-set comparison.

The question is not "are these two names similar?" It is "does this table hold
the same kind of thing as that table, in the same domain, with corresponding
columns?" This module supplies the deterministic half:

1. a table summary built from DDL (unit, domain, key, comment, columns);
2. four retrieval channels (name tokens, BM25 over columns, character n-grams,
   exact column overlap) fused by reciprocal rank;
3. an explicit column-set comparison that reports matched, unmatched, and
   coverage rather than a single similarity score.

No model calls here. A model may adjudicate a shortlist later; it never replaces
this evidence.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import org
from .llm_extract import LLMOptions, parse_response, resolve_model, run_resilient
from .parsers import parse_ddl
from .store import Store

STOP = {"id", "no", "num", "key", "the", "a", "an", "of", "to", "in"}
_WS = re.compile(r"[^a-z0-9]+")
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def tokens(text: str) -> list[str]:
    text = _CAMEL.sub(" ", text or "")
    words = [w for w in _WS.split(text.lower()) if w and w not in STOP]
    return [w[:-1] if len(w) > 4 and w.endswith("s") else w for w in words]


def _norm(name: str) -> str:
    return " ".join(tokens(name))


def char_ngrams(text: str, n: int = 3) -> set[str]:
    text = _norm(text).replace(" ", "_")
    return {text[i:i + n] for i in range(max(0, len(text) - n + 1))}


@dataclass
class TableInfo:
    key: str
    name: str
    unit: str
    department: str
    domains: tuple[str, ...]
    comment: str
    columns: tuple[str, ...]
    primary_key: tuple[str, ...] = ()
    file: str = ""

    @property
    def text(self) -> str:
        return " ".join([self.name, *self.columns, self.comment])

    def summary(self) -> dict:
        return {
            "key": self.key, "table": self.name, "unit": self.unit,
            "department": self.department, "domains": list(self.domains),
            "comment": self.comment, "columns": list(self.columns),
            "primary_key": list(self.primary_key), "file": self.file,
        }


def _columns_by_table(store: Store) -> dict[tuple[str, str], tuple[tuple[str, ...], tuple[str, ...]]]:
    """(source_id, table) -> (columns, primary key), parsed once per file."""
    cache: dict[str, dict] = {}
    out: dict[tuple[str, str], tuple[tuple[str, ...], tuple[str, ...]]] = {}
    for row in store.conn.execute(
            """SELECT t.source_id, t.table_name, s.uri
               FROM source_table t JOIN source s USING (source_id)"""):
        uri = row["uri"]
        try:
            if uri not in cache:
                text = Path(uri).read_text(encoding="utf-8", errors="replace")
                tables, _ = parse_ddl(text, Path(uri).name)
                cache[uri] = {t.name: t for t in tables}
            table = cache[uri].get(row["table_name"])
        except Exception:  # noqa: BLE001 - a parse fault is not an alignment claim
            continue
        if table is None:
            continue
        out[(row["source_id"], row["table_name"])] = (
            tuple(c.name for c in table.columns), tuple(table.pk))
    return out


def load_tables(store: Store) -> list[TableInfo]:
    """Summaries for every table, with inferred domains where known."""
    inferred: dict[tuple[str, str], list[tuple[str, float]]] = {}
    for row in store.conn.execute(
            """SELECT td.source_id, td.table_name, td.domain, td.confidence
               FROM table_domain td"""):
        inferred.setdefault((row["source_id"], row["table_name"].lower()), []).append(
            (row["domain"], row["confidence"] or 0.0))
    columns = _columns_by_table(store)
    out: list[TableInfo] = []
    for row in store.conn.execute(
            """SELECT t.source_id, t.table_name, t.system, t.department, t.comment,
                      t.line, s.display_name AS file
               FROM source_table t JOIN source s USING (source_id)"""):
        key = (row["source_id"], row["table_name"])
        cols, pk = columns.get(key, ((), ()))
        domains = tuple(name for name, _score in sorted(
            inferred.get((row["source_id"], row["table_name"].lower()), []),
            key=lambda pair: -pair[1]))
        out.append(TableInfo(
            key=f"{row['source_id']}::{row['table_name']}",
            name=row["table_name"], unit=row["system"] or "",
            department=row["department"] or "", domains=domains,
            comment=row["comment"] or "", columns=cols, primary_key=pk,
            file=row["file"]))
    return out


def _bm25(docs: dict[str, list[str]], query: list[str], k1: float = 1.5,
          b: float = 0.75) -> dict[str, float]:
    if not docs or not query:
        return {}
    lengths = {key: len(tokens_list) or 1 for key, tokens_list in docs.items()}
    avg = sum(lengths.values()) / len(lengths)
    df: Counter = Counter()
    for tokens_list in docs.values():
        for word in set(tokens_list):
            df[word] += 1
    n = len(docs)
    scores: dict[str, float] = {}
    for key, tokens_list in docs.items():
        counts = Counter(tokens_list)
        score = 0.0
        for word in query:
            if word not in counts:
                continue
            idf = math.log(1 + (n - df[word] + 0.5) / (df[word] + 0.5))
            tf = counts[word]
            score += idf * (tf * (k1 + 1)) / (
                tf + k1 * (1 - b + b * lengths[key] / avg))
        scores[key] = score
    return scores


def _rank(scores: dict[str, float]) -> list[str]:
    return [key for key, value in sorted(scores.items(), key=lambda p: -p[1])
            if value > 0]


def retrieve(tables: list[TableInfo], query: TableInfo, limit: int = 5,
             domain_only: bool = True) -> list[dict]:
    """Same-domain candidates ranked by fusion of four retrieval channels."""
    pool = [t for t in tables if t.key != query.key]
    if domain_only:
        query_domains = {d.strip().lower() for d in query.domains}
        pool = [t for t in pool
                if t.unit != query.unit and (
                    _norm(t.department) == _norm(query.department)
                    or (query_domains and query_domains & {
                        d.strip().lower() for d in t.domains}))]
    if not pool:
        return []
    q_tokens = tokens(query.text)
    name_scores = {
        t.key: len(set(tokens(query.name)) & set(tokens(t.name))) /
        max(1, len(set(tokens(query.name)) | set(tokens(t.name))))
        for t in pool}
    bm25_scores = _bm25({t.key: tokens(t.text) for t in pool}, q_tokens)
    q_grams = char_ngrams(query.text)
    gram_scores = {
        t.key: len(q_grams & char_ngrams(t.text)) / max(1, len(q_grams | char_ngrams(t.text)))
        for t in pool}
    q_cols = {_norm(c) for c in query.columns}
    column_scores = {
        t.key: len(q_cols & {_norm(c) for c in t.columns}) / max(1, len(q_cols))
        for t in pool}

    ranks: dict[str, float] = {t.key: 0.0 for t in pool}
    for scores in (name_scores, bm25_scores, gram_scores, column_scores):
        for position, key in enumerate(_rank(scores), start=1):
            ranks[key] += 1.0 / (60 + position)

    ranked = sorted(ranks.items(), key=lambda pair: -pair[1])[:limit]
    by_key = {t.key: t for t in pool}
    return [{"table": by_key[key].summary(), "score": round(score, 6),
             "channels": {"name": round(name_scores[key], 3),
                          "bm25": round(bm25_scores.get(key, 0.0), 3),
                          "ngram": round(gram_scores[key], 3),
                          "columns": round(column_scores[key], 3)}}
            for key, score in ranked]


def compare_columns(a: TableInfo, b: TableInfo, threshold: float = 0.55) -> dict:
    """Explicit column correspondence; never forces a match."""
    scored = []
    for left in a.columns:
        for right in b.columns:
            lt, rt = set(tokens(left)), set(tokens(right))
            if not lt or not rt:
                continue
            score = len(lt & rt) / len(lt | rt)
            if score == 0:
                score = len(char_ngrams(left) & char_ngrams(right)) / max(
                    1, len(char_ngrams(left) | char_ngrams(right)))
            scored.append((score, left, right))
    scored.sort(reverse=True)
    used_left, used_right, matched = set(), set(), []
    for score, left, right in scored:
        if score < threshold or left in used_left or right in used_right:
            continue
        used_left.add(left)
        used_right.add(right)
        matched.append({"source_column": left, "target_column": right,
                        "score": round(score, 3)})
    unmatched_a = [c for c in a.columns if c not in used_left]
    unmatched_b = [c for c in b.columns if c not in used_right]
    coverage = round(len(matched) / max(1, min(len(a.columns), len(b.columns))), 3)
    return {"matched": matched, "unmatched_source": unmatched_a,
            "unmatched_target": unmatched_b, "coverage": coverage,
            "relationship": ("same_entity" if coverage >= 0.8 and not unmatched_a
                             else "overlapping" if coverage >= 0.5
                             else "partial")}


def suggest(store: Store, limit: int = 20, per_table: int = 1) -> list[dict]:
    """Same-domain table pairs worth a reviewer's attention."""
    tables = load_tables(store)
    by_key = {table.key: table for table in tables}
    seen: set[tuple[str, str]] = set()
    out: list[dict] = []
    for table in tables:
        for candidate in retrieve(tables, table, limit=per_table):
            other_key = candidate["table"]["key"]
            pair = tuple(sorted((table.key, other_key)))
            if pair in seen:
                continue
            seen.add(pair)
            other = by_key.get(other_key)
            if other is None:
                continue
            out.append({"a": table.summary(), "b": other.summary(),
                        "score": candidate["score"],
                        "relationship": org.relationship(store, table.unit,
                                                         other.unit),
                        "columns": compare_columns(table, other)})
            if len(out) >= limit:
                return out
    return out


PROMPT_VERSION = "table-match-v1"
RELATIONSHIPS = ("same_entity", "overlapping", "broader", "narrower",
                 "conditional", "distinct", "unresolved")


def _judge_prompt(pair: dict, purpose: str = "") -> str:
    a, b, columns = pair["a"], pair["b"], pair["columns"]
    rows = ["<system>", "You compare two database tables from the same business",
            "domain in different business units. Decide what relationship their",
            "contents have, using only the supplied schema.",
            "</system>",
            "<relations>",
            "same_entity: same kind of record; the tables describe one entity type.",
            "overlapping: related records, neither contains the other.",
            "broader / narrower: one table's population contains the other's.",
            "conditional: correspondence holds only under a stated condition.",
            "distinct: different entities that merely look alike.",
            "unresolved: insufficient evidence to decide.",
            "</relations>",
            "<rules>",
            "1. Judge only from the schema and column correspondence supplied.",
            "2. Never merge anything. One relationship per answer.",
            "3. If a condition is required, return conditional and state it.",
            "4. Return JSON inside <answer> tags.",
            "5. Judge for the stated purpose; a mapping may be valid for one",
            "   purpose and not another.",
            "</rules>",
            f"<purpose>{purpose or 'general comparison'}</purpose>",
            f"<org_relationship>{pair.get('relationship') or 'unrelated'}"
            "</org_relationship>",
            "<table_a>",
            f"unit: {a['unit']}  department: {a['department']}  table: {a['table']}",
            f"comment: {a.get('comment', '')}",
            f"columns: {', '.join(a.get('columns', []))}",
            "</table_a>",
            "<table_b>",
            f"unit: {b['unit']}  department: {b['department']}  table: {b['table']}",
            f"comment: {b.get('comment', '')}",
            f"columns: {', '.join(b.get('columns', []))}",
            "</table_b>",
            "<column_correspondence>",
            *[f"{m['source_column']} -> {m['target_column']} ({m['score']})"
              for m in columns["matched"][:20]],
            f"unmatched in A: {', '.join(columns['unmatched_source'][:15])}",
            f"unmatched in B: {', '.join(columns['unmatched_target'][:15])}",
            "</column_correspondence>",
            '<output_format>{"relationship":"same_entity|overlapping|broader|'
            'narrower|conditional|distinct|unresolved","confidence":0.0,'
            '"why":"...","conditions":["..."],"differences":["..."]}</output_format>',
            "<reminder>Return one JSON object inside <answer>...</answer>.</reminder>"]
    return "\n".join(rows)


def adjudicate(store: Store, options: LLMOptions, out_dir: str | Path,
               limit: int = 8, progress=None, purpose: str = "") -> dict:
    """Turn table shortlists into proposals. Decisions remain human."""
    model = resolve_model(options)
    stats = {"pairs": 0, "calls": 0, "stored": 0, "skipped": 0, "errors": []}
    existing = {(tuple(sorted((row["a_key"], row["b_key"]))),
                 row["purpose"] or ""): row["status"]
                for row in store.table_matches()}
    pairs = suggest(store, limit=limit)
    stats["pairs"] = len(pairs)
    for pair in pairs:
        a, b = pair["a"], pair["b"]
        key = tuple(sorted((a["key"], b["key"])))
        state = existing.get((key, purpose))
        if state and state != "proposed":
            stats["skipped"] += 1
            continue
        raw, error, _cached = run_resilient(
            _judge_prompt(pair, purpose), options, out_dir,
            namespace=PROMPT_VERSION)
        stats["calls"] += 1
        if progress:
            try:
                progress(stats["calls"], len(pairs), f"{a['table']} vs {b['table']}")
            except Exception:  # noqa: BLE001
                pass
        if error:
            stats["errors"].append(f"{a['table']}: {error}")
            continue
        try:
            data = parse_response(raw)
        except Exception as exc:  # noqa: BLE001
            stats["errors"].append(f"{a['table']}: unparseable {exc}")
            continue
        relationship = str(data.get("relationship") or "").strip()
        if relationship not in RELATIONSHIPS:
            relationship = "unresolved"
        try:
            confidence = float(data.get("confidence"))
        except (TypeError, ValueError):
            confidence = 0.0
        store.add_table_match({
            "a_key": a["key"], "b_key": b["key"],
            "a_table": a["table"], "b_table": b["table"],
            "a_unit": a.get("unit", ""), "b_unit": b.get("unit", ""),
            "department": a.get("department", ""),
            "score": pair["score"], "coverage": pair["columns"]["coverage"],
            "relationship": relationship, "confidence": confidence,
            "rationale": str(data.get("why") or "")[:600],
            "conditions": json.dumps(data.get("conditions") or []),
            "differences": json.dumps(data.get("differences") or []),
            "purpose": purpose,
            "method": f"llm:{model}@{PROMPT_VERSION}",
        })
        stats["stored"] += 1
    return stats


DECISIONS = ("accepted", "rejected", "distinct", "unresolved")
_ACTION = {"accepted": "accept", "rejected": "reject",
           "distinct": "adjudicate", "unresolved": "defer"}


def decide(store: Store, match_id: str, status: str, actor: str = "local") -> None:
    if status not in DECISIONS:
        raise ValueError(f"unknown status: {status}")
    store.conn.execute(
        """UPDATE table_match SET status=?, provisional=0 WHERE match_id=?""",
        (status, match_id))
    store.add_review_event("mapping", match_id, _ACTION[status], actor,
                           note=f"table alignment status={status}")
    store.conn.commit()


def detail(store: Store, match_id: str) -> dict | None:
    """Everything a reviewer needs for one table pair."""
    row = store.conn.execute(
        "SELECT * FROM table_match WHERE match_id=?", (match_id,)).fetchone()
    if row is None:
        return None
    tables = {table.key: table for table in load_tables(store)}
    a = tables.get(row["a_key"])
    b = tables.get(row["b_key"])
    columns = compare_columns(a, b) if a and b else {
        "matched": [], "unmatched_source": [], "unmatched_target": [],
        "coverage": 0.0, "relationship": "unknown"}
    def _json(value):
        try:
            return json.loads(value or "[]")
        except ValueError:
            return []
    history = [dict(event) for event in store.conn.execute(
        """SELECT action, actor, at, note FROM review_event
           WHERE subject_id=? ORDER BY at""", (match_id,))]
    return {"match": dict(row), "a": a.summary() if a else None,
            "b": b.summary() if b else None, "columns": columns,
            "conditions": _json(row["conditions"]),
            "differences": _json(row["differences"]), "history": history}
