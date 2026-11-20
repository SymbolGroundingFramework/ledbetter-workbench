"""Calibration and policy: has the model earned the right to decide?

Reviewer decisions are the only ground truth we have. This module measures
whether a confidence value predicts agreement, and refuses to enable automatic
decisions until a threshold clears a target precision with enough evidence.
"""
from __future__ import annotations

from .store import Store, now, uid

BINS = (0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
THRESHOLDS = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
DECIDED = ("accepted", "rejected", "distinct")
POLICY_VERSION = "gated-v1"


def _bin(confidence: float) -> str:
    for low, high in zip(BINS, BINS[1:]):
        if low <= confidence < high or (high == 1.0 and confidence >= low):
            return f"{low:.1f}-{high:.1f}"
    return "unknown"


def _rows(store: Store, scope: str) -> list[dict]:
    if scope == "reconcile":
        rows = store.conn.execute(
            """SELECT relation AS label, confidence, status
               FROM reconcile_proposal
               WHERE confidence IS NOT NULL AND status IN (?,?,?)""",
            DECIDED)
    else:
        rows = store.conn.execute(
            """SELECT relationship AS label, confidence, status
               FROM table_match
               WHERE confidence IS NOT NULL AND status IN (?,?,?)""",
            DECIDED)
    return [dict(row) for row in rows]


def _summary(rows: list[dict]) -> dict:
    total = len(rows)
    accepted = sum(1 for row in rows if row["status"] == "accepted")
    return {"n": total, "accepted": accepted,
            "precision": round(accepted / total, 3) if total else None}


def _bins(rows: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str], dict] = {}
    for row in rows:
        key = (row["label"] or "unknown", _bin(float(row["confidence"])))
        bucket = grouped.setdefault(key, {"relation": key[0], "bin": key[1],
                                          "n": 0, "accepted": 0})
        bucket["n"] += 1
        bucket["accepted"] += 1 if row["status"] == "accepted" else 0
    for bucket in grouped.values():
        bucket["precision"] = round(bucket["accepted"] / bucket["n"], 3)
    return sorted(grouped.values(), key=lambda b: (b["relation"], b["bin"]))


def _thresholds(rows: list[dict], min_n: int) -> list[dict]:
    out = []
    for threshold in THRESHOLDS:
        subset = [row for row in rows if float(row["confidence"]) >= threshold]
        summary = _summary(subset)
        summary["threshold"] = threshold
        summary["enough"] = summary["n"] >= min_n
        out.append(summary)
    return out


def report(store: Store, min_n: int = 10) -> dict:
    result = {}
    for scope in ("reconcile", "table"):
        rows = _rows(store, scope)
        summary = _summary(rows)
        # A decision set with no negatives cannot demonstrate precision.
        rejected = sum(1 for r in rows if r["status"] in ("rejected", "distinct"))
        summary["rejected"] = rejected
        summary["one_sided"] = rejected == 0 and summary["n"] > 0
        if summary["one_sided"]:
            summary["warning"] = (
                "all decisions are accepts; precision is unproven without "
                "rejected examples")
        result[scope] = {"summary": summary, "bins": _bins(rows),
                         "thresholds": _thresholds(rows, min_n)}
    return result


def choose_threshold(rows: list[dict], target: float = 0.97,
                     min_n: int = 10) -> float | None:
    for threshold in THRESHOLDS:
        subset = [row for row in rows if float(row["confidence"]) >= threshold]
        if len(subset) < min_n:
            continue
        accepted = sum(1 for row in subset if row["status"] == "accepted")
        if accepted / len(subset) >= target:
            return threshold
    return None


def plan(store: Store, target: float = 0.97, min_n: int = 10) -> dict:
    """What a gated policy would decide, and why it may not act yet."""
    recon_rows = _rows(store, "reconcile")
    table_rows = _rows(store, "table")
    recon_threshold = choose_threshold(recon_rows, target, min_n)
    table_threshold = choose_threshold(table_rows, target, min_n)

    reasons = []
    if recon_threshold is None:
        reasons.append("reconcile: no confidence threshold meets "
                       f"{target:.0%} precision with n>={min_n}")
    if table_threshold is None:
        reasons.append("tables: no confidence threshold meets "
                       f"{target:.0%} precision with n>={min_n}")

    escalated = [dict(row) for row in store.conn.execute(
        """SELECT proposal_id, term_a, term_b, relation, confidence,
                  context_a, context_b
           FROM reconcile_proposal
           WHERE status='proposed' AND relation='sameConcept'
             AND TRIM(context_a) <> '' AND TRIM(context_b) <> ''
             AND LOWER(TRIM(context_a)) <> LOWER(TRIM(context_b))""")]
    eligible_reconcile = []
    if recon_threshold is not None:
        eligible_reconcile = [dict(row) for row in store.conn.execute(
            """SELECT proposal_id, term_a, term_b, relation, confidence
               FROM reconcile_proposal
               WHERE status='proposed' AND relation='sameConcept'
                 AND confidence >= ?
                 AND (TRIM(context_a) = '' OR TRIM(context_b) = ''
                      OR LOWER(TRIM(context_a)) = LOWER(TRIM(context_b)))""",
            (recon_threshold,))]
    eligible_tables = []
    if table_threshold is not None:
        eligible_tables = [dict(row) for row in store.conn.execute(
            """SELECT match_id, a_table, b_table, relationship, confidence,
                      coverage
               FROM table_match
               WHERE status='proposed' AND relationship='same_entity'
                 AND confidence >= ? AND coverage >= 0.8""", (table_threshold,))]

    reject_tables = [dict(row) for row in store.conn.execute(
        """SELECT match_id, a_table, b_table, relationship, confidence,
                  coverage
           FROM table_match
           WHERE status='proposed' AND relationship='same_entity'
             AND coverage < 0.4""")]
    return {"enabled": bool(eligible_reconcile or eligible_tables
                            or reject_tables),
            "target": target, "min_n": min_n,
            "thresholds": {"reconcile": recon_threshold, "table": table_threshold},
            "eligible": {"reconcile": len(eligible_reconcile),
                         "table": len(eligible_tables)},
            "reject": {"table": len(reject_tables),
                       "reason": "claimed same entity but column coverage < 40%"},
            "rejections": reject_tables[:5],
            "escalate": {"reconcile": len(escalated),
                         "reason": "different bounded contexts; a person decides"},
            "escalations": escalated[:5],
            "sample": (eligible_reconcile[:5] + eligible_tables[:5]),
            "reasons": reasons,
            "note": "Dry run only: nothing is decided by this plan."}


def audit_sample(store: Store, rate: float = 0.1, minimum: int = 3,
                 limit: int = 25) -> list[dict]:
    """Provisional decisions for a human audit, most uncertain first.

    The sample grows with the provisional population: fixed samples stop being
    evidence once a policy decides thousands of items.
    """
    items = [dict(row) for row in store.conn.execute(
        """SELECT proposal_id AS id, term_a, term_b, relation AS label,
                  confidence, 'reconcile' AS scope
           FROM reconcile_proposal
           WHERE provisional=1 AND status='provisional'
           UNION ALL
           SELECT match_id, a_table, b_table, relationship, confidence, 'table'
           FROM table_match
           WHERE provisional=1 AND status='provisional'""")]
    if not items:
        return []
    target = min(limit, max(minimum, int(round(len(items) * max(0.0, rate)))))
    items.sort(key=lambda row: (row["confidence"] or 0.0, row["id"]))
    return items[:target]


def audit_metrics(store: Store, policy: str = "") -> dict:
    """Agreement between provisional policy acceptance and the human audit."""
    query = """SELECT policy_decision, status, decision_policy
               FROM reconcile_proposal
               WHERE policy_decision <> '' AND provisional=0
               UNION ALL
               SELECT policy_decision, status, decision_policy FROM table_match
               WHERE policy_decision <> '' AND provisional=0"""
    audited = [row for row in store.conn.execute(query)
               if not policy or row["decision_policy"] == policy]
    total = len(audited)
    upheld = sum(1 for row in audited
                 if row["status"] == "accepted"
                 and row["policy_decision"] == "accepted")
    versions = sorted({row["decision_policy"] for row in store.conn.execute(
        """SELECT decision_policy FROM reconcile_proposal
           WHERE decision_policy <> ''
           UNION SELECT decision_policy FROM table_match
           WHERE decision_policy <> ''""")})
    return {"audited": total, "upheld": upheld,
            "agreement": round(upheld / total, 3) if total else None,
            "versions": versions}


def audit_status(store: Store, target: float = 0.97,
                 min_audit: int = 3, policy: str = f"policy:{POLICY_VERSION}") -> dict:
    """Healthy, pending, or demoted — measured per policy version."""
    metrics = audit_metrics(store, policy=policy)
    if metrics["audited"] < min_audit:
        return {"state": "pending", "audited": metrics["audited"],
                "agreement": metrics["agreement"],
                "reason": f"needs {min_audit} audited decisions, has "
                          f"{metrics['audited']}"}
    if (metrics["agreement"] or 0.0) < target:
        return {"state": "demoted", "audited": metrics["audited"],
                "agreement": metrics["agreement"],
                "reason": f"audit agreement {metrics['agreement']:.0%} is below "
                          f"the {target:.0%} promise"}
    return {"state": "healthy", "audited": metrics["audited"],
            "agreement": metrics["agreement"], "reason": "audit passed"}


def apply(store: Store, target: float = 0.97, min_n: int = 10,
          limit: int = 500, actor: str = f"policy:{POLICY_VERSION}") -> dict:
    """Apply provisional decisions that cleared the calibrated gates.

    Provisional means: published as provisional, excluded from concept merging,
    revocable, and awaiting audit. It is not a human acceptance.
    """
    status = audit_status(store, target=target, policy=actor)
    if status["state"] == "demoted":
        return {"applied": 0, "reason": "policy demoted by audit",
                "details": [status["reason"]]}
    plan_result = plan(store, target=target, min_n=min_n)
    if not plan_result["enabled"]:
        return {"applied": 0, "reason": "policy not enabled",
                "details": plan_result["reasons"]}
    applied_reconcile = applied_tables = rejected_tables = 0
    if plan_result["thresholds"]["reconcile"] is not None:
        rows = store.conn.execute(
            """SELECT proposal_id FROM reconcile_proposal
               WHERE status='proposed' AND relation='sameConcept'
                 AND confidence >= ?
                 AND (TRIM(context_a) = '' OR TRIM(context_b) = ''
                      OR LOWER(TRIM(context_a)) = LOWER(TRIM(context_b)))
               LIMIT ?""",
            (plan_result["thresholds"]["reconcile"], limit)).fetchall()
        for row in rows:
            store.conn.execute(
                """UPDATE reconcile_proposal
                   SET status='provisional', provisional=1,
                       policy_decision='accepted', decision_policy=?
                   WHERE proposal_id=?""", (actor, row["proposal_id"]))
            store.add_review_event("mapping", row["proposal_id"], "accept",
                                   actor, note="provisional policy decision")
            applied_reconcile += 1
    if plan_result["thresholds"]["table"] is not None:
        rows = store.conn.execute(
            """SELECT match_id FROM table_match
               WHERE status='proposed' AND relationship='same_entity'
                 AND confidence >= ? AND coverage >= 0.8 LIMIT ?""",
            (plan_result["thresholds"]["table"], limit)).fetchall()
        for row in rows:
            store.conn.execute(
                """UPDATE table_match
                   SET status='provisional', provisional=1,
                       policy_decision='accepted', decision_policy=?
                   WHERE match_id=?""", (actor, row["match_id"]))
            store.add_review_event("mapping", row["match_id"], "accept",
                                   actor, note="provisional policy decision")
            applied_tables += 1
    reject_rows = store.conn.execute(
        """SELECT match_id FROM table_match
           WHERE status='proposed' AND relationship='same_entity'
             AND coverage < 0.4 LIMIT ?""", (limit,)).fetchall()
    for row in reject_rows:
        store.conn.execute(
            """UPDATE table_match
               SET status='provisional', provisional=1,
                   policy_decision='rejected', decision_policy=?
               WHERE match_id=?""", (actor, row["match_id"]))
        store.add_review_event("mapping", row["match_id"], "reject", actor,
                               note="provisional policy rejection: coverage too low")
        rejected_tables += 1
    store.conn.commit()
    return {"applied": applied_reconcile + applied_tables + rejected_tables,
            "rejected": rejected_tables,
            "reconcile": applied_reconcile, "table": applied_tables,
            "actor": actor,
            "thresholds": plan_result["thresholds"]}


def enforce(store: Store, target: float = 0.97,
            actor: str = "policy:demoted") -> dict:
    """If the audit disagrees, reopen every provisional decision."""
    status = audit_status(store, target=target)
    if status["state"] != "demoted":
        return {"revoked": 0, "status": status}
    revoked = revoke(store, actor=actor)
    return {"revoked": revoked, "status": status}


def revoke(store: Store, actor: str = "revoke:all") -> int:
    """Return every provisional decision to the queue."""
    changed = 0
    for table, key in (("reconcile_proposal", "proposal_id"),
                       ("table_match", "match_id")):
        rows = store.conn.execute(
            f"""SELECT {key} FROM {table}
                WHERE provisional=1 AND status='provisional'""").fetchall()
        for row in rows:
            store.conn.execute(
                f"""UPDATE {table} SET status='proposed', provisional=0,
                    decision_policy='' WHERE {key}=?""", (row[key],))
            store.add_review_event("mapping", row[key], "edit", actor,
                                   note="provisional decision revoked")
            changed += 1
    store.conn.commit()
    return changed
