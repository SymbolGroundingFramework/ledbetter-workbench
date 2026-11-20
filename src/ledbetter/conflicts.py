"""Conflict detection: same term, different definitions, kept not merged."""
from __future__ import annotations

import re
import unicodedata

from .store import Store


def normalize(text: str) -> str:
    """Fold Unicode, strip invisible format characters, collapse punctuation."""
    text = unicodedata.normalize("NFKC", text or "")
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 5 and word.endswith(("ches", "shes", "xes", "ses")):
        return word[:-2]
    if len(word) >= 6 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def term_key(text: str) -> str:
    """Normalization for term identity only: articles, plural folding."""
    words = normalize(text).split()
    while len(words) > 1 and words[0] in ("a", "an", "the"):
        words.pop(0)
    return " ".join(_singular(w) for w in words)


def detect(store: Store) -> int:
    groups: dict[tuple, list] = {}
    rows = store.conn.execute(
        """SELECT d.claim_id, d.term, d.definition, d.holder,
                  s.system AS system, s.department AS department
           FROM definition_claim d
           JOIN artifact_span sp ON sp.span_id = d.span_id
           JOIN source s ON s.source_id = sp.source_id""")
    for claim in rows:
        # A contradiction needs one scope. Cross-domain sameness is a name
        # collision; cross-unit sameness is an alignment question, not a conflict.
        key = (term_key(claim["term"]), claim["system"],
               (claim["department"] or "").strip().lower())
        groups.setdefault(key, []).append(claim)

    created = 0
    seen: set[tuple] = set()
    for items in groups.values():
        definitions = {normalize(c["definition"]) for c in items}
        if len(items) < 2 or len(definitions) < 2:
            continue
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i], items[j]
                if normalize(a["definition"]) == normalize(b["definition"]):
                    continue
                key = (
                    term_key(a["term"]),
                    tuple(sorted((normalize(a["definition"]), normalize(b["definition"])))),
                )
                if key in seen:
                    continue
                seen.add(key)
                severity = ("informational"
                            if normalize(a["holder"]) == normalize(b["holder"])
                            else "material")
                store.add_disagreement(a["term"], a["claim_id"], b["claim_id"],
                                       severity=severity)
                created += 1
        store.mark_claims_disputed([c["claim_id"] for c in items])
    return created


CLASSES = {
    "possible_same_scope_contradiction": "Possible same-scope contradiction",
    "scope_difference": "Different scopes",
    "time_difference": "Different effective dates",
    "policy_implementation_difference": "Policy versus implementation",
    "proposal_vs_current": "Proposed versus current",
}


def _field(row, name: str, default: str = "") -> str:
    try:
        value = row[name]
    except (KeyError, IndexError, TypeError):
        return default
    return str(value or default)


def classify(claim_a, claim_b) -> str:
    """Why two claims disagree — before anyone decides which one wins.

    Order matters: a policy/implementation gap is more specific than a scope
    difference, and a proposal is not a contradiction at all until it ships.
    """
    mode_a = _field(claim_a, "assertion_mode", "stated") or "stated"
    mode_b = _field(claim_b, "assertion_mode", "stated") or "stated"
    modes = {mode_a, mode_b}
    if {"policy", "implemented"} <= modes:
        return "policy_implementation_difference"
    if "proposed" in modes and modes != {"proposed"}:
        return "proposal_vs_current"
    if _field(claim_a, "scope", "global") != _field(claim_b, "scope", "global"):
        return "scope_difference"
    dates_a = (_field(claim_a, "valid_from"), _field(claim_a, "valid_until"))
    dates_b = (_field(claim_b, "valid_from"), _field(claim_b, "valid_until"))
    if dates_a != dates_b and any(dates_a + dates_b):
        return "time_difference"
    return "possible_same_scope_contradiction"
