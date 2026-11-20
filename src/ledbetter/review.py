"""Conflict rulings: what happens when two versions disagree.

The losing claim is never deleted.  Every ruling writes a review_event with
an actor, a rationale and (where relevant) a scope, and every claim keeps its
own span.
"""
from __future__ import annotations

import json

from .conflicts import normalize, term_key
from .store import Store, now

RULINGS = ("a_governs", "b_governs", "split", "supersede",
           "scope_partition", "defer")


def decide_candidate(store: Store, candidate_id: str, action: str, actor: str,
                     note: str | None = None) -> dict:
    """Accept, reject, or reset one candidate. Always writes a review event."""
    if action not in ("accept", "reject", "reset"):
        raise ValueError(f"unknown candidate action: {action}")
    if not actor or not actor.strip():
        raise ValueError("a named actor is required")
    row = store.conn.execute(
        "SELECT * FROM type_candidate WHERE candidate_id=?", (candidate_id,)).fetchone()
    if row is None:
        raise ValueError(f"no such candidate: {candidate_id}")
    new = {"accept": "accepted", "reject": "rejected", "reset": "candidate"}[action]
    before = {"standing": row["standing"]}
    store.conn.execute(
        "UPDATE type_candidate SET standing=?, updated_at=? "
        "WHERE candidate_id=?", (new, now(), candidate_id))
    store.conn.commit()
    event_id = store.add_review_event(
        "candidate", candidate_id, action, actor.strip(), note=note,
        before=before, after={"standing": new})
    return {"candidate_id": candidate_id, "label": row["label"],
            "from": row["standing"], "to": new, "review_event": event_id}


def bulk_decide(store: Store, candidate_ids: list[str], action: str, actor: str,
                note: str | None = None) -> dict:
    if action not in ("accept", "reject", "reset"):
        raise ValueError(f"unknown candidate action: {action}")
    if not actor or not actor.strip():
        raise ValueError("a named actor is required")
    # Validate the whole batch before writing anything: a bad id in the middle
    # must not leave the first half accepted.
    for cid in candidate_ids:
        if store.conn.execute("SELECT 1 FROM type_candidate WHERE candidate_id=?",
                              (cid,)).fetchone() is None:
            raise ValueError(f"no such candidate: {cid}")
    done = []
    for cid in candidate_ids:
        done.append(decide_candidate(store, cid, action, actor, note))
    return {"count": len(done), "action": action, "results": done}


def undo_event(store: Store, event_id: str, actor: str) -> dict:
    """Compensating event: restore the standing recorded in before_json."""
    if not actor or not actor.strip():
        raise ValueError("a named actor is required")
    event = store.conn.execute(
        "SELECT * FROM review_event WHERE event_id=?", (event_id,)).fetchone()
    if event is None:
        raise ValueError(f"no such review event: {event_id}")
    if event["subject_kind"] != "candidate":
        raise ValueError("only candidate decisions can be undone here")
    before = json.loads(event["before_json"] or "{}")
    current = store.conn.execute(
        "SELECT * FROM type_candidate WHERE candidate_id=?",
        (event["subject_id"],)).fetchone()
    if current is None:
        raise ValueError("candidate no longer exists")
    restored = before.get("standing", "candidate")
    store.conn.execute(
        "UPDATE type_candidate SET standing=?, updated_at=? "
        "WHERE candidate_id=?", (restored, now(), current["candidate_id"]))
    store.conn.commit()
    undo_id = store.add_review_event(
        "candidate", current["candidate_id"], "edit", actor.strip(),
        note=f"undo of {event_id}", before={"standing": current["standing"]},
        after={"standing": restored})
    return {"candidate_id": current["candidate_id"], "restored": restored,
            "review_event": undo_id}


def _claim_snapshot(claim) -> dict:
    return {k: claim[k] for k in ("claim_id", "term", "definition", "holder",
                                  "standing", "asserted_at", "valid_from",
                                  "valid_until", "scope", "domain_id")}


def resolve(store: Store, disagreement_id: str, ruling: str, actor: str,
            note: str | None = None, scope_a: str | None = None,
            scope_b: str | None = None, term_a: str | None = None,
            term_b: str | None = None) -> dict:
    if ruling not in RULINGS:
        raise ValueError(f"unknown ruling: {ruling}")
    if not actor or not actor.strip():
        raise ValueError("a named actor is required")
    dispute = store.disagreement(disagreement_id)
    if dispute is None:
        raise ValueError(f"no such disagreement: {disagreement_id}")
    if dispute["status"] not in ("open", "deferred"):
        raise ValueError(f"disagreement is already {dispute['status']}")
    dispute_id = dispute["disagreement_id"]

    a = store.claim(dispute["claim_a"])
    b = store.claim(dispute["claim_b"])
    if a is None or b is None:
        raise ValueError("disagreement references a missing claim")

    before = {"a": _claim_snapshot(a), "b": _claim_snapshot(b),
              "status": dispute["status"]}
    stamp = now()
    action = "adjudicate"
    scope_text = None
    status = "adjudicated"
    adjudication = None

    if ruling in ("a_governs", "b_governs"):
        winner, loser = (a, b) if ruling == "a_governs" else (b, a)
        store.update_claim(winner["claim_id"], standing="accepted",
                           valid_from=winner["valid_from"] or winner["asserted_at"] or stamp)
        store.update_claim(loser["claim_id"], standing="superseded",
                           valid_until=stamp)
        adjudication = winner["claim_id"]

    elif ruling == "supersede":
        # The later claim wins; the earlier keeps a valid-until date.
        if not a["asserted_at"] or not b["asserted_at"] \
                or a["asserted_at"] == b["asserted_at"]:
            raise ValueError("supersede requires two claims with distinct "
                             "asserted dates; use a_governs/b_governs instead")
        if (a["asserted_at"] or "") <= (b["asserted_at"] or ""):
            earlier, later = a, b
        else:
            earlier, later = b, a
        store.update_claim(later["claim_id"], standing="accepted",
                           valid_from=later["valid_from"] or later["asserted_at"] or stamp,
                           supersedes=earlier["claim_id"])
        store.update_claim(earlier["claim_id"], standing="superseded",
                           valid_until=later["asserted_at"] or stamp)
        adjudication = later["claim_id"]

    elif ruling == "split":
        if not term_a or not term_b or term_a.strip().lower() == term_b.strip().lower():
            raise ValueError("split requires two distinct --term-a and --term-b values")
        pair = {a["claim_id"], b["claim_id"]}
        taken = {term_key(c["term"]) for c in store.definition_claims()
                 if c["claim_id"] not in pair}
        if term_key(term_a) in taken or term_key(term_b) in taken:
            raise ValueError("split term already exists in the register")
        for claim, new_term in ((a, term_a), (b, term_b)):
            store.update_claim(claim["claim_id"], standing="accepted", term=new_term)
            store.rename_candidate(claim["candidate_id"],
                                   f"{new_term} definition [{claim['holder']}]")
        action = "split"
        adjudication = b["claim_id"]

    elif ruling == "scope_partition":
        if not scope_a or not scope_b:
            raise ValueError("scope_partition requires --scope-a and --scope-b")
        if normalize(scope_a) == normalize(scope_b):
            raise ValueError("scope-partition requires two distinct scopes")
        for claim, scope in ((a, scope_a), (b, scope_b)):
            domain_id = store.add_domain(
                scope, actor, basis=f"scope-partition ruling on {dispute['term']}")
            store.update_claim(claim["claim_id"], standing="accepted",
                               scope="domain", domain_id=domain_id)
        status = "kept"                       # both are right, in their scope
        scope_text = f"a={scope_a}; b={scope_b}"
        adjudication = b["claim_id"]

    else:  # defer
        status = "deferred"
        action = "defer"

    store.update_disagreement(dispute_id, status=status,
                              adjudication=adjudication, ruling=ruling)
    after = {"a": _claim_snapshot(store.claim(a["claim_id"])),
             "b": _claim_snapshot(store.claim(b["claim_id"])),
             "status": status, "ruling": ruling}
    event_id = store.add_review_event(
        "disagreement", dispute_id, action, actor.strip(),
        scope=scope_text, note=note, before=before, after=after)
    return {"disagreement_id": dispute_id, "ruling": ruling,
            "status": status, "review_event": event_id,
            "adjudication": adjudication}
