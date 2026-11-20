"""Automatic match triage: green, yellow, red, with a reason.

Scoring is deterministic and explains itself. A proposal is not "true" because a
number is high; the colour states what the evidence supports and why.

green  : strong, consistent evidence; can be accepted automatically
yellow : plausible but conditional, mixed, or low-coverage; needs a person
red    : evidence contradicts the claim, or a reviewer said no
"""
from __future__ import annotations

from .reconcile import decide as decide_term
from .store import Store
from .systems import decide as decide_link
from .tablematch import decide as decide_table

ORDER = {"red": 0, "yellow": 1, "green": 2}


def _table_item(row: dict) -> dict:
    confidence = float(row["confidence"] or 0)
    coverage = float(row["coverage"] or 0)
    relationship = row["relationship"] or ""
    if row["status"] in ("rejected", "distinct"):
        color, reason = "red", f"a reviewer decided {row['status']}"
    elif relationship in ("distinct", "unrelated"):
        color, reason = "red", f"model says {relationship}"
    elif coverage < 0.4:
        color, reason = "red", f"only {coverage:.0%} of columns correspond"
    elif confidence < 0.6:
        color, reason = "red", f"confidence {confidence:.2f} is below 0.60"
    elif relationship == "conditional":
        color, reason = "yellow", "correspondence holds only under a condition"
    elif confidence < 0.85 or coverage < 0.6:
        color, reason = "yellow", (f"{relationship}, {confidence:.0%} confidence, "
                                   f"{coverage:.0%} column coverage")
    else:
        color, reason = "green", (f"{relationship}, {confidence:.0%} confidence, "
                                  f"{coverage:.0%} column coverage")
    return {"kind": "table", "id": row["match_id"], "a": row["a_table"],
            "b": row["b_table"], "scope": f"{row['a_unit']} / {row['b_unit']}",
            "relation": relationship, "confidence": confidence,
            "color": color, "reason": reason, "status": row["status"],
            "action": f"/table-alignment/{row['match_id']}/decide"}


def _link_item(row: dict) -> dict:
    confidence = float(row["confidence"] or 0)
    relationship = row["relation"] or ""
    if row["status"] in ("rejected", "distinct"):
        color, reason = "red", f"a reviewer decided {row['status']}"
    elif confidence < 0.6:
        color, reason = "red", f"confidence {confidence:.2f} is below 0.60"
    elif relationship == "definitionConflict":
        color, reason = "yellow", ("same label but the definitions differ; "
                                   "recorded as a difference, not a contradiction")
    elif relationship == "closeMatch" and confidence >= 0.85:
        color, reason = "green", f"same label and compatible definitions ({confidence:.0%})"
    else:
        color, reason = "yellow", f"{relationship} at {confidence:.0%} confidence"
    return {"kind": "link", "id": row["link_id"], "a": row["label_a"],
            "b": row["label_b"],
            "scope": f"{row['system_a']} / {row['system_b']}",
            "relation": relationship, "confidence": confidence,
            "color": color, "reason": reason, "status": row["status"],
            "action": f"/cross-unit/{row['link_id']}/decide"}


def _term_item(row: dict) -> dict:
    confidence = float(row["confidence"] or 0)
    relation = row["relation"] or ""
    if row["status"] in ("rejected", "distinct"):
        color, reason = "red", f"a reviewer decided {row['status']}"
    elif relation in ("conflict", "unrelated"):
        color, reason = "red", f"model says {relation}"
    elif confidence < 0.6:
        color, reason = "red", f"confidence {confidence:.2f} is below 0.60"
    elif relation == "sameConcept" and confidence >= 0.85:
        color, reason = "green", f"same concept at {confidence:.0%} confidence"
    else:
        color, reason = "yellow", f"{relation} at {confidence:.0%} confidence"
    if row["why"]:
        reason = f"{reason}. {row['why'][:160]}"
    if row["conditions"]:
        reason = f"{reason} [condition: {row['conditions'][:120]}]"
    return {"kind": "term", "id": row["proposal_id"], "a": row["term_a"],
            "b": row["term_b"], "scope": row["file_a"] or "",
            "relation": relation, "confidence": confidence,
            "color": color, "reason": reason, "status": row["status"],
            "action": f"/reconciliation/{row['proposal_id']}/decide"}


def classify(store: Store) -> list[dict]:
    items: list[dict] = []
    for row in store.conn.execute("SELECT * FROM table_match"):
        items.append(_table_item(dict(row)))
    for row in store.conn.execute("SELECT * FROM system_link"):
        items.append(_link_item(dict(row)))
    for row in store.conn.execute("SELECT * FROM reconcile_proposal"):
        items.append(_term_item(dict(row)))
    items.sort(key=lambda item: (ORDER[item["color"]], -item["confidence"]))
    return items


def counts(items: list[dict]) -> dict:
    result = {"green": 0, "yellow": 0, "red": 0, "green_pending": 0}
    for item in items:
        result[item["color"]] += 1
        if item["color"] == "green" and item["status"] == "proposed":
            result["green_pending"] += 1
    return result


def auto_apply(store: Store, actor: str = "auto:triage") -> dict:
    """Accept every green proposal that is still pending."""
    accepted = {"term": 0, "table": 0, "link": 0}
    for item in classify(store):
        if item["color"] != "green" or item["status"] != "proposed":
            continue
        try:
            if item["kind"] == "term":
                decide_term(store, item["id"], "accepted", actor=actor)
            elif item["kind"] == "table":
                decide_table(store, item["id"], "accepted", actor=actor)
            else:
                decide_link(store, item["id"], "accepted", actor=actor)
            accepted[item["kind"]] += 1
        except (ValueError, KeyError):
            continue
    return {"accepted": accepted, "total": sum(accepted.values()), "actor": actor}


def filter_items(items: list[dict], color: str = "", query: str = "",
                 kind: str = "", status: str = "", sort: str = "") -> list[dict]:
    """Filter and sort the triage table without losing the underlying counts."""
    result = items
    if color:
        result = [item for item in result if item["color"] == color]
    if kind:
        result = [item for item in result if item["kind"] == kind]
    if status:
        result = [item for item in result if item["status"] == status]
    if query:
        needle = query.lower()
        result = [item for item in result if needle in " ".join(
            str(item.get(field, "")) for field in
            ("a", "b", "scope", "relation", "reason", "status")).lower()]
    if sort == "confidence":
        result = sorted(result, key=lambda i: -i["confidence"])
    elif sort == "name":
        result = sorted(result, key=lambda i: (i["a"].lower(), i["b"].lower()))
    elif sort == "status":
        result = sorted(result, key=lambda i: i["status"])
    # default keeps the red->yellow->green ORDER from classify()
    return result
