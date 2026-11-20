"""Calibration measures agreement; policy refuses to act without evidence."""
from __future__ import annotations

from ledbetter import calibration, review_ops
from ledbetter.concepts import build_concepts
from ledbetter.store import Store


def _proposal(store: Store, index: int, confidence: float, status: str,
              relation: str = "sameConcept", context_a: str = "",
              context_b: str = "") -> str:
    proposal_id = f"proposal-{index}"
    store.conn.execute(
        """INSERT INTO reconcile_proposal
           (proposal_id, term_a, term_b, file_a, file_b, relation, confidence,
            conditions, context_a, context_b, method, status, why, quote_a,
            quote_b, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (proposal_id, f"a{index}", f"b{index}", "a.sql", "b.sql", relation,
         confidence, "", context_a, context_b, "test", status, "", "", "",
         "2026-11-12T00:00:00Z"))
    store.conn.commit()
    return proposal_id


def test_report_measures_precision_by_bin():
    store = Store(":memory:")
    for index in range(19):
        _proposal(store, index, 0.95, "accepted")
    _proposal(store, 19, 0.95, "rejected")
    result = calibration.report(store)
    rows = [bin for bin in result["reconcile"]["bins"] if bin["bin"] == "0.9-1.0"]
    assert rows and rows[0]["n"] == 20
    assert rows[0]["precision"] == 0.95
    store.close()


def test_policy_is_disabled_with_no_decisions():
    store = Store(":memory:")
    plan = calibration.plan(store)
    assert plan["enabled"] is False
    assert plan["reasons"]
    store.close()


def test_policy_finds_a_threshold_and_counts_eligible():
    store = Store(":memory:")
    for index in range(30):
        _proposal(store, index, 0.96, "accepted")
    _proposal(store, 100, 0.96, "rejected")
    for index in range(3):
        _proposal(store, 200 + index, 0.98, "proposed")
    plan = calibration.plan(store, target=0.9, min_n=10)
    assert plan["enabled"] is True
    assert plan["thresholds"]["reconcile"] is not None
    assert plan["thresholds"]["reconcile"] <= 0.96
    assert plan["eligible"]["reconcile"] == 3
    store.close()


def test_pattern_review_decides_only_matching_rows():
    store = Store(":memory:")
    for index in range(3):
        _proposal(store, index, 0.92, "proposed")
    _proposal(store, 10, 0.97, "proposed", relation="conditional")
    preview = review_ops.preview(store, relation="sameConcept", min_confidence=0.9)
    assert preview["reconcile"] == 3
    result = review_ops.bulk(store, "accepted", relation="sameConcept",
                             min_confidence=0.9)
    assert result["reconcile"] == 3
    statuses = {row["status"] for row in store.conn.execute(
        "SELECT status FROM reconcile_proposal WHERE proposal_id IN "
        "('proposal-0','proposal-1','proposal-2')")}
    assert statuses == {"accepted"}
    conditional = store.conn.execute(
        "SELECT status FROM reconcile_proposal WHERE proposal_id='proposal-10'").fetchone()[0]
    assert conditional == "proposed"
    actor = store.conn.execute(
        "SELECT actor FROM review_event WHERE subject_id='proposal-0'").fetchone()[0]
    assert actor == "bulk:pattern"
    store.close()


def test_policy_applies_provisionally_and_never_merges(tmp_path):
    store = Store(":memory:")
    for index in range(30):
        _proposal(store, index, 0.96, "accepted")
    _proposal(store, 100, 0.96, "rejected")
    for index in range(3):
        _proposal(store, 200 + index, 0.98, "proposed")

    result = calibration.apply(store, target=0.9, min_n=10)
    assert result["reconcile"] == 3
    rows = list(store.conn.execute(
        "SELECT status, provisional, policy_decision, decision_policy "
        "FROM reconcile_proposal WHERE proposal_id IN "
        "('proposal-200','proposal-201','proposal-202')"))
    assert {row["status"] for row in rows} == {"provisional"}
    assert {row["provisional"] for row in rows} == {1}
    assert {row["policy_decision"] for row in rows} == {"accepted"}
    # Provisional decisions do not merge concepts.
    view = build_concepts(store)
    assert not [c for c in view["concepts"] if len(c["aliases"]) > 1]

    revoked = calibration.revoke(store)
    assert revoked == 3
    status = store.conn.execute(
        "SELECT status, provisional FROM reconcile_proposal "
        "WHERE proposal_id='proposal-200'").fetchone()
    assert status["status"] == "proposed" and status["provisional"] == 0
    store.close()


def test_human_audit_updates_agreement_and_clears_provisional():
    store = Store(":memory:")
    for index in range(30):
        _proposal(store, index, 0.96, "accepted")
    for index in range(2):
        _proposal(store, 300 + index, 0.98, "proposed")
    calibration.apply(store, target=0.9, min_n=10)
    calibration.decide_placeholder = None  # noqa: keep test readable
    from ledbetter.reconcile import decide
    decide(store, "proposal-300", "accepted", actor="Dana")
    decide(store, "proposal-301", "rejected", actor="Dana")
    row = store.conn.execute(
        "SELECT status, provisional, policy_decision FROM reconcile_proposal "
        "WHERE proposal_id='proposal-300'").fetchone()
    assert row["status"] == "accepted" and row["provisional"] == 0
    assert row["policy_decision"] == "accepted"
    metrics = calibration.audit_metrics(store)
    assert metrics["audited"] == 2
    assert metrics["upheld"] == 1
    assert metrics["agreement"] == 0.5
    store.close()


def test_audit_demotes_and_reopens_provisional_decisions():
    from ledbetter.reconcile import decide

    store = Store(":memory:")
    for index in range(30):
        _proposal(store, index, 0.96, "accepted")
    for index in range(5):
        _proposal(store, 400 + index, 0.98, "proposed")
    calibration.apply(store, target=0.9, min_n=10)

    decide(store, "proposal-400", "accepted", actor="Dana")
    decide(store, "proposal-401", "rejected", actor="Dana")
    decide(store, "proposal-402", "rejected", actor="Dana")

    status = calibration.audit_status(store, target=0.97)
    assert status["state"] == "demoted"
    assert status["audited"] == 3
    assert status["agreement"] == 0.333

    result = calibration.enforce(store)
    assert result["revoked"] == 2
    left = store.conn.execute(
        "SELECT COUNT(*) FROM reconcile_proposal WHERE provisional=1").fetchone()[0]
    assert left == 0
    refused = calibration.apply(store, target=0.9, min_n=10)
    assert refused["applied"] == 0
    assert "demoted" in refused["reason"]
    store.close()


def test_audit_sample_scales_with_the_population():
    store = Store(":memory:")
    for index in range(30):
        _proposal(store, index, 0.96, "accepted")
    for index in range(10):
        _proposal(store, 500 + index, 0.98, "proposed")
    calibration.apply(store, target=0.9, min_n=10)
    small = calibration.audit_sample(store, rate=0.2, minimum=3)
    large = calibration.audit_sample(store, rate=0.5, minimum=3)
    assert len(small) == 3
    assert len(large) == 5
    store.close()


def test_metrics_are_versioned():
    store = Store(":memory:")
    for index in range(30):
        _proposal(store, index, 0.96, "accepted")
    _proposal(store, 600, 0.98, "proposed")
    calibration.apply(store, target=0.9, min_n=10)
    from ledbetter.reconcile import decide
    decide(store, "proposal-600", "accepted", actor="Dana")
    metrics = calibration.audit_metrics(store, policy="policy:gated-v1")
    assert metrics["audited"] == 1 and metrics["upheld"] == 1
    other = calibration.audit_metrics(store, policy="policy:gated-v9")
    assert other["audited"] == 0
    assert "policy:gated-v1" in metrics["versions"]
    store.close()


def test_escalations_are_never_auto_accepted():
    store = Store(":memory:")
    for index in range(30):
        _proposal(store, index, 0.96, "accepted")
    _proposal(store, 700, 0.99, "proposed", context_a="billing",
              context_b="billing")
    _proposal(store, 701, 0.99, "proposed", context_a="billing",
              context_b="qualification")

    plan = calibration.plan(store, target=0.9, min_n=10)
    assert plan["eligible"]["reconcile"] == 1
    assert plan["escalate"]["reconcile"] == 1

    calibration.apply(store, target=0.9, min_n=10)
    rows = {row["proposal_id"]: row["status"] for row in store.conn.execute(
        "SELECT proposal_id, status FROM reconcile_proposal "
        "WHERE proposal_id IN ('proposal-700','proposal-701')")}
    assert rows["proposal-700"] == "provisional"
    assert rows["proposal-701"] == "proposed"
    store.close()


def _table_match(store, match_id: str, relationship: str, confidence: float,
                 coverage: float, status: str = "proposed") -> None:
    store.conn.execute(
        """INSERT INTO table_match
           (match_id, a_key, b_key, a_table, b_table, a_unit, b_unit, department,
            score, coverage, relationship, confidence, rationale, conditions,
            differences, purpose, status, method, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (match_id, "a", "b", "employee", "staff", "alpha", "beta", "hr",
         0.9, coverage, relationship, confidence, "", "[]", "[]", "",
         status, "test", "2026-11-12"))
    store.conn.commit()


def test_low_coverage_same_entity_is_provisionally_rejected():
    store = Store(":memory:")
    for index in range(30):
        _proposal(store, index, 0.96, "accepted")
    _table_match(store, "m-low", "same_entity", 0.99, 0.2)
    _table_match(store, "m-good", "same_entity", 0.99, 0.9)

    plan = calibration.plan(store, target=0.9, min_n=10)
    assert plan["reject"]["table"] == 1

    calibration.apply(store, target=0.9, min_n=10)
    rejected = store.conn.execute(
        "SELECT status, provisional, policy_decision FROM table_match WHERE match_id='m-low'").fetchone()
    assert rejected["status"] == "provisional"
    assert rejected["provisional"] == 1
    assert rejected["policy_decision"] == "rejected"
    store.close()


def test_queue_ranks_uncertainty_times_consequence():
    store = Store(":memory:")
    _proposal(store, 800, 0.90, "proposed")
    _proposal(store, 801, 0.55, "proposed", relation="conflict")
    _proposal(store, 802, 0.60, "proposed")
    ranked = review_ops.queue(store, limit=3)
    assert ranked[0]["id"] == "proposal-801"
    assert ranked[-1]["id"] == "proposal-800"
    store.close()


def test_one_sided_decisions_flag_unproven():
    store = Store(":memory:")
    for index in range(15):
        _proposal(store, index, 0.95, "accepted")  # all accepts, no rejects
    result = calibration.report(store)
    summary = result["reconcile"]["summary"]
    assert summary["one_sided"] is True
    assert "unproven" in summary["warning"]
    store.close()


def test_mixed_decisions_are_not_one_sided():
    store = Store(":memory:")
    for index in range(10):
        _proposal(store, index, 0.95, "accepted")
    _proposal(store, 100, 0.95, "rejected")
    result = calibration.report(store)
    assert result["reconcile"]["summary"]["one_sided"] is False
    store.close()
