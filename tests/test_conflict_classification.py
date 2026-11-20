"""Why a disagreement exists, before deciding who wins."""
from __future__ import annotations

from ledbetter.conflicts import classify

BASE = {"assertion_mode": "stated", "scope": "global",
        "valid_from": None, "valid_until": None}


def _claim(**overrides):
    claim = dict(BASE)
    claim.update(overrides)
    return claim


def test_policy_versus_implementation_is_its_own_class():
    assert classify(_claim(assertion_mode="policy"),
                    _claim(assertion_mode="implemented")) == "policy_implementation_difference"


def test_a_proposal_is_not_a_contradiction_yet():
    assert classify(_claim(assertion_mode="proposed"),
                    _claim(assertion_mode="stated")) == "proposal_vs_current"


def test_different_scopes_are_named():
    assert classify(_claim(scope="domain"), _claim(scope="global")) == "scope_difference"


def test_different_effective_dates_are_named():
    assert classify(_claim(valid_from="2024-01-01"),
                    _claim(valid_from="2026-01-01")) == "time_difference"


def test_same_scope_same_time_is_a_possible_contradiction():
    assert classify(_claim(), _claim()) == "possible_same_scope_contradiction"
