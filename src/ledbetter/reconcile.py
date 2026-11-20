"""Whole-corpus reconciliation without a whole-corpus prompt.

The model never reads the corpus here. Two bounded passes do the work:

1. **Sweep** — term lists (name plus its one-line definition) go out in chunks of
   ~120 terms, asking for synonym clusters. This is what finds "customer" and
   "client" when their names share no words.
2. **Adjudication** — candidate pairs (from the sweep and from deterministic
   blocking) go out in batches of 18, each with the verbatim quote that defines
   both sides. One verdict per pair id.

Call count follows terms and pairs, not files: a 4,000-file corpus costs the same
as a 40-file corpus with the same number of terms. Proposals are never merges —
a human rules on them — and every stored proposal already carries its quotes.
"""
from __future__ import annotations

import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import scale
from .llm_extract import (LLMOptions, parse_response, resolve_model,
                          run_resilient, run_wrapper)
from .model import Gap
from .store import Store, now, uid

PROMPT_VERSION = "ontology-reconcile-v2"
RELATIONS = ("sameConcept", "overlapping", "broader", "narrower",
             "conditional", "conflict")


def _plain(name: str) -> str:
    return " ".join((name or "").lower().split())


def _pair_key(a: str, b: str) -> tuple[str, str]:
    """Case, plural, spacing, and article variants are the same pair."""
    left = " ".join(scale.signature(a).split())
    right = " ".join(scale.signature(b).split())
    return tuple(sorted((left, right)))


def plan(store: Store, pair_limit: int = 240, sweep_terms: int = 120) -> dict:
    """What a reconciliation would cost, before spending anything."""
    terms = scale.build_index(store)
    pairs, blocking = scale.blocks(terms, limit=pair_limit)
    sweeps = math.ceil(len(terms) / max(1, sweep_terms))
    batches = math.ceil(len(pairs) / scale.PAIRS_PER_CALL)
    return {
        "terms": len(terms), "pairs": len(pairs), "sweeps": sweeps,
        "batches": batches, "calls": sweeps + batches, "blocking": blocking,
    }


def _spelling_twin(a, b) -> bool:
    """Same name, same (or absent) definition: a variant, not a finding.

    Same name with two different definitions is a conflict and must survive.
    """
    if scale._definition_key(a.name) != scale._definition_key(b.name):
        return False
    left, right = a.definition.strip(), b.definition.strip()
    return not (left and right and
                scale._definition_key(left) != scale._definition_key(right))


def propose(store: Store, options: LLMOptions, out_dir: str | Path,
            progress=None) -> dict:
    """Sweep for clusters, block for candidates, adjudicate in batches."""
    model = resolve_model(options)
    stats = {
        "enabled": True, "model": model, "prompt_version": PROMPT_VERSION,
        "terms": 0, "pairs": 0, "sweeps": 0, "batches": 0, "calls": 0,
        "sweep_calls": 0, "sweep_budget": max(0, options.sweep_calls),
        "judge_budget": max(0, options.judge_calls),
        "accepted": 0, "unrelated": 0, "rejected": 0, "duplicate": 0,
        "skipped_budget": 0, "cached": 0, "errors": [], "blocking": {},
        "notes": "",
    }
    terms = scale.build_index(store)
    stats["terms"] = len(terms)
    if not terms:
        store.add_gap(Gap("other", "reconciliation",
                          "no grounded terms in the register: nothing to reconcile"))
        _write(out_dir, stats, [])
        return stats

    pairs, blocking = scale.blocks(terms, limit=options.pair_limit)
    stats["blocking"] = blocking

    def call(prompt: str):
        try:
            raw, error, cached = run_resilient(
                prompt, options, out_dir, namespace=PROMPT_VERSION,
                runner=run_wrapper)
            if cached:
                stats["cached"] = stats.get("cached", 0) + 1
            return raw, error
        except Exception as exc:  # noqa: BLE001 - an LLM fault is a gap, not a crash
            return None, f"{type(exc).__name__}: {exc}"

    # ---- 1. semantic sweep over term lists -----------------------------------
    by_name: dict[str, scale.Term] = {}
    for term in terms:
        by_name.setdefault(_plain(term.name), term)
    sweep_batches = [terms[i:i + options.sweep_terms]
                     for i in range(0, len(terms), max(1, options.sweep_terms))]
    stats["sweeps"] = len(sweep_batches)
    run_sweeps = sweep_batches[:max(0, options.sweep_calls)]
    stats["skipped_budget"] += len(sweep_batches) - len(run_sweeps)
    sweep_prompts = [scale.sweep_prompt(batch) for batch in run_sweeps]
    sweep_out = ([call(p) for p in sweep_prompts] if len(sweep_prompts) <= 1
                 else _parallel(call, sweep_prompts, options.workers))
    stats["calls"] += len(sweep_prompts)
    stats["sweep_calls"] = len(sweep_prompts)

    found: dict[str, scale.Pair] = {p.ident: p for p in pairs}
    for index, (raw, error) in enumerate(sweep_out, start=1):
        if progress:
            _progress(progress, index, len(sweep_out), "cluster sweep")
        if error:
            stats["errors"].append({"stage": "sweep", "batch": index, "error": error})
            store.add_gap(Gap("other", "reconciliation", f"cluster sweep unavailable: {error}"))
            continue
        try:
            data = parse_response(raw)
        except Exception as exc:  # noqa: BLE001
            stats["errors"].append({"stage": "sweep", "batch": index,
                                    "error": f"unparseable: {exc}"})
            continue
        for cluster in (data.get("clusters") or [])[:40]:
            if not isinstance(cluster, dict):
                continue
            members = []
            for name in [cluster.get("canonical"), *(cluster.get("members") or [])]:
                term = by_name.get(_plain(str(name or "")))
                if term and term not in members:
                    members.append(term)
            for other in members[1:]:
                # Spelling twins are not a finding, and the sweep must obey the
                # same rule as blocking instead of re-adding them.
                if _spelling_twin(members[0], other):
                    continue
                left = {d.strip().lower() for d in (members[0].domains or
                        ((members[0].domain,) if members[0].domain else ()))}
                right = {d.strip().lower() for d in (other.domains or
                         ((other.domain,) if other.domain else ()))}
                if left and right and not (left & right):
                    continue
                pair = scale.Pair(members[0], other, 1.0, "sameConcept",
                                  f"semantic cluster: {cluster.get('why') or ''}"[:160])
                found.setdefault(pair.ident, pair)
        stats["notes"] = str(data.get("notes") or "")[:1000]

    pairs = [p for p in found.values() if not _spelling_twin(p.a, p.b)]
    pairs.sort(key=lambda p: (-p.score, p.a.name, p.b.name))
    stats["pairs"] = len(pairs)

    # ---- 2. adjudicate the pairs in fixed batches ---------------------------
    existing = {_pair_key(row["term_a"], row["term_b"])
                for row in store.conn.execute(
                    "SELECT term_a, term_b FROM reconcile_proposal")}
    fresh = [p for p in pairs if _pair_key(p.a.name, p.b.name) not in existing]
    stats["duplicate"] = len(pairs) - len(fresh)
    batches = [fresh[i:i + scale.PAIRS_PER_CALL]
               for i in range(0, len(fresh), scale.PAIRS_PER_CALL)]
    stats["batches"] = len(batches)
    run_batches = batches[:max(0, options.judge_calls)]
    stats["skipped_budget"] += len(batches) - len(run_batches)

    judge_prompts = [scale.judge_prompt(batch) for batch in run_batches]
    judge_out = ([call(p) for p in judge_prompts] if len(judge_prompts) <= 1
                 else _parallel(call, judge_prompts, options.workers))
    stats["calls"] += len(judge_prompts)

    accepted: list[dict] = []
    for index, (batch, (raw, error)) in enumerate(zip(run_batches, judge_out), start=1):
        if progress:
            _progress(progress, index, len(judge_out), "adjudicating pairs")
        if error:
            stats["errors"].append({"stage": "judge", "batch": index, "error": error})
            store.add_gap(Gap("other", "reconciliation", f"adjudication unavailable: {error}"))
            continue
        try:
            data = parse_response(raw)
        except Exception as exc:  # noqa: BLE001
            stats["errors"].append({"stage": "judge", "batch": index,
                                    "error": f"unparseable: {exc}"})
            continue
        by_names = {}
        by_id = {}
        for verdict in (data.get("verdicts") or []):
            if not isinstance(verdict, dict):
                continue
            name_key = (_plain(str(verdict.get("a") or "")),
                        _plain(str(verdict.get("b") or "")))
            by_names[name_key] = verdict
            if verdict.get("id"):
                by_id[str(verdict["id"])] = verdict
        for position, pair in enumerate(batch, start=1):
            # Names are authoritative: ids are a convenience the model may renumber.
            verdict = by_names.get((_plain(pair.a.name), _plain(pair.b.name)))
            if verdict is None:
                candidate = by_id.get(f"p{position}")
                if candidate and (_plain(str(candidate.get("a") or "")),
                                  _plain(str(candidate.get("b") or ""))) == \
                        (_plain(pair.a.name), _plain(pair.b.name)):
                    verdict = candidate
            if not verdict:
                stats["rejected"] += 1
                continue
            relation = str(verdict.get("relation") or "").strip()
            if relation == "unrelated" or relation not in RELATIONS:
                stats["unrelated"] += 1
                continue
            try:
                confidence = float(verdict.get("confidence"))
            except (TypeError, ValueError):
                confidence = pair.score
            accepted.append({
                "term_a": pair.a.name, "term_b": pair.b.name,
                "file_a": pair.a.file, "file_b": pair.b.file,
                "quote_a": pair.a.quote, "quote_b": pair.b.quote,
                "relation": relation, "confidence": confidence,
                "why": str(verdict.get("why") or pair.why)[:600],
                "context_a": (pair.a.context or "")[:120],
                "context_b": (pair.b.context or "")[:120],
                "conditions": "; ".join(
                    str(item) for item in (verdict.get("conditions") or [])
                    if str(item).strip())[:400],
                "method": f"sweep+judge@{PROMPT_VERSION}",
            })

    # One proposal per term pair: the same names recur across several file pairs,
    # and a reviewer should rule once, not once per file combination.
    best: dict[tuple[str, str], dict] = {}
    for row in accepted:
        key = _pair_key(row["term_a"], row["term_b"])
        current = best.get(key)
        if current is None or (row["confidence"] or 0) > (current["confidence"] or 0):
            best[key] = row
    accepted = list(best.values())

    for row in accepted:
        store.conn.execute(
            """INSERT OR REPLACE INTO reconcile_proposal
               (proposal_id, term_a, term_b, file_a, file_b, relation, confidence,
                conditions, context_a, context_b, method, status, why, quote_a,
                quote_b, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?, 'proposed', ?,?,?,?)""",
            (uid("reconcile", row["term_a"].lower(), row["term_b"].lower(),
                 row["file_a"], row["file_b"]),
             row["term_a"], row["term_b"], row["file_a"], row["file_b"],
             row["relation"], row["confidence"], row.get("conditions", ""),
             row.get("context_a", ""), row.get("context_b", ""),
             row["method"],
             row["why"], row["quote_a"], row["quote_b"], now()))
    store.conn.commit()
    stats["accepted"] = len(accepted)
    if stats["skipped_budget"]:
        store.add_gap(Gap("other", "reconciliation",
                          f"{stats['skipped_budget']} further batch(es) beyond the call budget "
                          f"were not adjudicated"))
    if stats["rejected"]:
        store.add_gap(Gap("other", "reconciliation",
                          f"{stats['rejected']} candidate pair(s) had no verdict"))
    _write(out_dir, stats, accepted)
    return stats


def _parallel(call, prompts: list, workers: int) -> list:
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(prompts)))) as pool:
        return list(pool.map(call, prompts))


def _progress(progress, done: int, total: int, label: str) -> None:
    try:
        progress(done, total, label)
    except Exception:  # noqa: BLE001 - progress must never break a run
        pass


def _write(out_dir: str | Path, stats: dict, rows: list[dict]) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "reconciliation.json").write_text(
        json.dumps({"stats": stats, "proposals": rows}, indent=2), encoding="utf-8")
    lines = [
        "# Whole-corpus reconciliation", "",
        f"Model: `{stats['model']}` · prompt `{stats['prompt_version']}` · "
        f"{stats['terms']} grounded term(s) · {stats['pairs']} candidate pair(s)", "",
        f"Accepted **{stats['accepted']}** · unrelated **{stats['unrelated']}** · "
        f"no verdict **{stats['rejected']}** · already ruled **{stats['duplicate']}**",
        "",
        f"Calls: {stats['calls']} — {stats['sweep_calls']} cluster sweep, "
        f"{stats['batches']} adjudication batch(es) of {scale.PAIRS_PER_CALL} pairs",
        "",
    ]
    if stats["errors"]:
        lines += ["## Errors", ""] + [f"- {e}" for e in stats["errors"]] + [""]
    if stats["notes"]:
        lines += ["## Model notes", "", stats["notes"], ""]
    if rows:
        lines += ["| A | B | Relation | Confidence | Why |", "|---|---|---|---|---|"]
        for row in rows:
            lines.append(
                f"| {row['term_a']} (`{row['file_a']}`) | {row['term_b']} "
                f"(`{row['file_b']}`) | {row['relation']} | "
                f"{row['confidence']:.2f} | "
                f"{(row['why'] or '').replace('|', '/')[:160]} |")
    else:
        lines.append("No proposal survived.")
    (out / "reconciliation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def proposals(store: Store) -> list:
    return store.conn.execute(
        "SELECT * FROM reconcile_proposal ORDER BY relation, term_a").fetchall()


DECISIONS = ("accepted", "rejected", "distinct", "unresolved", "proposed")


REVIEW_ACTION = {"accepted": "accept", "rejected": "reject",
                 "distinct": "adjudicate", "unresolved": "defer",
                 "proposed": "edit"}


def decide(store: Store, proposal_id: str, status: str,
           actor: str = "local") -> None:
    """Accept, reject, mark distinct, or leave unresolved — the last two are findings.

    "Distinct" records that the pair was examined and is not one concept.
    "Unresolved" records that the evidence does not decide it. Neither is a
    rejection: both are answers a reviewer can publish. Every decision writes a
    review event, so provenance can say who approved what and when.
    """
    if status not in DECISIONS:
        raise ValueError(f"unknown status: {status}")
    store.conn.execute(
        """UPDATE reconcile_proposal
           SET status=?, provisional=0 WHERE proposal_id=?""",
        (status, proposal_id))
    store.add_review_event("mapping", proposal_id,
                           REVIEW_ACTION.get(status, "adjudicate"),
                           actor, note=f"status={status}")
    store.conn.commit()


def questions(store: Store) -> list[dict]:
    """The open questions the register is actually carrying.

    An unresolved mapping is not a dead row; it is a question with a subject,
    two sides, files, and the evidence that failed to settle it. This derives
    the queue from decisions rather than inventing a parallel workflow.
    """
    rows = store.conn.execute(
        """SELECT proposal_id, term_a, term_b, file_a, file_b, relation, why
           FROM reconcile_proposal WHERE status = 'unresolved'
           ORDER BY term_a, term_b""").fetchall()
    out = []
    for row in rows:
        files = [row["file_a"], row["file_b"]]
        implementation = any(str(f).lower().endswith((".sql", ".py", ".cs", ".java"))
                             for f in files)
        out.append({
            "proposal_id": row["proposal_id"],
            "question": (f"Are {row['term_a']} and {row['term_b']} one concept, "
                         f"two roles, or unresolved?"),
            "term_a": row["term_a"], "term_b": row["term_b"],
            "file_a": row["file_a"], "file_b": row["file_b"],
            "suggested_action": ("inspect_implementation" if implementation
                                 else "retrieve_definition"),
            "why": row["why"] or "",
        })
    return out
