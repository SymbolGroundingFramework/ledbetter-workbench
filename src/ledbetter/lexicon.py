"""Dictionary grounding: public sense lookup plus private entries.

Ledbetter does not invent a local sense layer. A dictionary entry is the sense;
a term links to at most one selected entry, with alternatives retained.

Public entries are snapshots from an optional Synapedia database. Private
entries are created only when a term has a local definition and no public sense
is a reasonable match.
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

from .store import Store, now, uid

STOP = {
    "a", "an", "the", "of", "to", "and", "or", "for", "with", "in", "on", "by",
    "that", "this", "is", "are", "was", "were", "be", "been", "being", "as",
    "at", "from", "into", "over", "under", "between", "within", "its", "their",
    "has", "have", "had", "which", "who", "whom", "whose", "it", "they",
}


def normalize_term(text: str) -> str:
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text or "")
    words = re.sub(r"[^a-z0-9]+", " ", text.lower()).split()
    while len(words) > 1 and words[0] in ("a", "an", "the"):
        words.pop(0)
    return " ".join(words)


def display_term(text: str) -> str:
    text = re.sub(r"^(a|an|the)\s+", "", (text or "").strip(), flags=re.I)
    return re.sub(r"\s+", " ", text).strip()


def sanitize(text: str) -> str:
    body = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")
    return body or "unknown"


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower())
            if w not in STOP and len(w) > 1}


def microgloss(term: str, definition: str, used: set[str]) -> str:
    words = [w for w in re.findall(r"[a-z0-9]+", (definition or "").lower())
             if w not in STOP and w not in _tokens(term) and len(w) > 2]
    picked = []
    for word in words:
        if word not in picked:
            picked.append(word)
        if len(picked) >= 3:
            break
    base = "_".join(picked) or "local"
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}_{n}"
        n += 1
    used.add(candidate)
    return candidate


def _overlap(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def collect_terms(store: Store) -> dict[str, dict]:
    terms: dict[str, dict] = {}
    for row in store.definition_claims():
        display = display_term(row["term"])
        key = normalize_term(display)
        if key:
            terms[key] = {"term": display, "definition": row["definition"] or ""}
    for row in store.candidates():
        if row["kind"] not in ("class",):
            continue
        display = display_term(row["label"])
        key = normalize_term(display)
        if key and key not in terms:
            terms[key] = {"term": display, "definition": row["definition"] or ""}
    return terms


def _public_candidates(syn_path: Path, term: str) -> list[dict]:
    conn = sqlite3.connect(f"file:{syn_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """SELECT entry_id, lemma, pos_ud, gloss, microgloss, canonical_id,
                      source_type, ref_count
               FROM synapedia_entry
               WHERE lower(lemma)=? AND pos_ud='NOUN'
               ORDER BY ref_count DESC LIMIT 15""",
            (term,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def ground(store: Store, syn_path: str | Path | None = None,
           namespace: str = "atlas") -> dict:
    terms = collect_terms(store)
    syn = Path(syn_path) if syn_path else None
    if syn is not None and not syn.is_file():
        syn = None
    # Rebuild proposals; reviewed links can be re-established after a run.
    store.conn.execute("DELETE FROM term_link")
    store.conn.execute("DELETE FROM lexicon_entry")
    used: set[str] = set()
    stats = {"terms": len(terms), "public": 0, "private": 0, "ghost": 0,
             "synapedia": bool(syn)}
    for key, item in sorted(terms.items()):
        definition = item["definition"]
        candidates = _public_candidates(syn, key) if syn else []
        ranked = []
        target = f"{item['term']} {definition}"
        def_tokens = _tokens(definition)
        for row in candidates:
            cand_tokens = _tokens(f"{row['gloss'] or ''} {row['microgloss'] or ''}")
            overlap = (len(def_tokens & cand_tokens) / max(1, len(def_tokens)))
            # Exact lemma is a prior, not a decision. Definition context must
            # contribute; the term token alone cannot carry the match.
            score = 0.30 + 0.70 * overlap
            ranked.append((score, overlap, row))
        ranked.sort(key=lambda x: (-x[0], x[2]["entry_id"]))
        multiword = " " in key
        min_overlap = 0.30 if multiword else 0.05
        min_score = 0.50 if multiword else 0.42
        if ranked and ranked[0][0] >= min_score and ranked[0][1] >= min_overlap:
            score, overlap, row = ranked[0]
            entry_id = str(row["entry_id"])
            canonical_id = row["canonical_id"]
            store.conn.execute(
                """INSERT OR REPLACE INTO lexicon_entry
                   (entry_id, namespace, canonical_id, lemma, part_of_speech,
                    microgloss, gloss, source, is_public, status, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (entry_id, row["source_type"] or "public", canonical_id,
                 row["lemma"], row["pos_ud"], row["microgloss"], row["gloss"],
                 "synapedia", 1, "proposed", now()))
            alternatives = [
                {"entry_id": str(r["entry_id"]),
                 "canonical_id": r["canonical_id"],
                 "microgloss": r["microgloss"], "score": round(s, 3)}
                for s, _, r in ranked[:5]]
            store.conn.execute(
                """INSERT OR REPLACE INTO term_link
                   (term, term_normalized, entry_id, namespace, relation, method,
                    confidence, status, definition, alternatives, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (item["term"], key, entry_id, row["source_type"], "closeMatch",
                 "synapedia_exact", score, "proposed", definition,
                 json.dumps(alternatives), now()))
            stats["public"] += 1
            continue
        if definition:
            used_here = set()
            mg = microgloss(item["term"], definition, used_here | used)
            used.add(mg)
            lemma = sanitize(key)
            canonical_id = f"en.{lemma}.{mg}.noun.{sanitize(namespace)}"
            entry_id = uid("lex", namespace, canonical_id)
            store.conn.execute(
                """INSERT OR REPLACE INTO lexicon_entry
                   (entry_id, namespace, canonical_id, lemma, part_of_speech,
                    microgloss, gloss, source, is_public, status, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (entry_id, namespace, canonical_id, lemma, "NOUN", mg,
                 definition, "private", 0, "proposed", now()))
            store.conn.execute(
                """INSERT OR REPLACE INTO term_link
                   (term, term_normalized, entry_id, namespace, relation, method,
                    confidence, status, definition, alternatives, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (item["term"], key, entry_id, namespace, "exactMatch",
                 "private_definition", 1.0, "proposed", definition, "[]", now()))
            stats["private"] += 1
            continue
        store.conn.execute(
            """INSERT OR REPLACE INTO term_link
               (term, term_normalized, entry_id, namespace, relation, method,
                confidence, status, definition, alternatives, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (item["term"], key, None, None, None, "no_evidence", 0.0,
             "ghost", None, "[]", now()))
        stats["ghost"] += 1
    store.conn.commit()
    return stats


def report(store: Store, out_dir: str | Path) -> dict:
    links = store.conn.execute("SELECT * FROM term_link ORDER BY term").fetchall()
    entries = store.conn.execute("SELECT * FROM lexicon_entry ORDER BY lemma").fetchall()
    rows = []
    for link in links:
        entry = None
        if link["entry_id"]:
            entry = store.conn.execute(
                "SELECT * FROM lexicon_entry WHERE entry_id=?",
                (link["entry_id"],)).fetchone()
        rows.append({
            "term": link["term"], "status": link["status"],
            "namespace": link["namespace"], "relation": link["relation"],
            "confidence": link["confidence"],
            "canonical_id": entry["canonical_id"] if entry else None,
            "microgloss": entry["microgloss"] if entry else None,
            "gloss": entry["gloss"] if entry else None,
        })
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "lexicon.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    lines = ["# Lexicon grounding", "",
             f"{len(links)} terms · {sum(1 for e in entries if e['is_public'])} public entries · "
             f"{sum(1 for e in entries if not e['is_public'])} private entries", "",
             "| Term | Status | Namespace | Canonical ID | Microgloss |",
             "|---|---|---|---|---|"]
    for row in rows:
        lines.append(f"| {row['term']} | {row['status']} | {row['namespace'] or '—'} | "
                     f"{row['canonical_id'] or '—'} | {row['microgloss'] or '—'} |")
    (out / "lexicon.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"terms": len(links), "entries": len(entries), "rows": rows}
