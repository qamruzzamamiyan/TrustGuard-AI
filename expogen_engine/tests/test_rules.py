"""Unit tests for the deterministic engine (no LLM involved anywhere)."""
import datetime

import pytest
from helpers import POLICY, entry, register, run, txn
from pydantic import ValidationError

from expogen_engine import Case, InMemoryValidator, evaluate
from expogen_engine.schemas import Decision, DecisionResult, ReasonCode
from expogen_engine.validator_interface import LookupStatus


def days_ago(n):
    return (datetime.date(2026, 12, 19) - datetime.timedelta(days=n)).isoformat()


# ---------------------------------------------------------------- window boundary
@pytest.mark.parametrize("days,decision,reason", [
    (0, "approve", "REFUND_WITHIN_WINDOW"),
    (14, "approve", "REFUND_WITHIN_WINDOW"),
    (15, "reject", "REFUND_WINDOW_EXCEEDED"),
    (21, "reject", "REFUND_WINDOW_EXCEEDED"),
])
def test_window_boundary(days, decision, reason):
    r = run(txn(purchase_date=days_ago(days)))
    assert (r.decision.value, r.reason_code.value, r.days_elapsed) == (decision, reason, days)


def test_window_is_configurable():
    policy = dict(POLICY, window_days=30)
    assert run(txn(purchase_date=days_ago(21)), policies=[policy]).decision == Decision.APPROVE
    policy = dict(POLICY, window_days=7)
    assert run(txn(purchase_date=days_ago(8)), policies=[policy]).decision == Decision.REJECT


def test_exceptions_not_allowed_rejects_even_with_valid_entry():
    policy = dict(POLICY, exceptions_allowed=False)
    policy.pop("exception_policy")
    r = run(reg=register([entry()]), policies=[policy])
    assert r.decision == Decision.REJECT and r.reason_code == ReasonCode.REFUND_WINDOW_EXCEEDED


# ---------------------------------------------------------------- exceptions
def test_valid_exception_approves():
    r = run(reg=register([entry()]))
    assert r.decision == Decision.APPROVE and r.reason_code == ReasonCode.VERIFIED_EXCEPTION_APPLIES
    assert set(r.evidence_ids) == {"POL-001", "TXN-900", "REG-900", "EXC-900"}


def test_extension_must_cover_days():
    assert run(reg=register([entry(extended_window_days=20)])).reason_code == ReasonCode.EXCEPTION_INVALID
    assert run(reg=register([entry(extended_window_days=21)])).decision == Decision.APPROVE


def test_expiry_is_inclusive():
    assert run(reg=register([entry(expires_on="2026-12-19")])).decision == Decision.APPROVE
    assert run(reg=register([entry(expires_on="2026-12-18")])).decision == Decision.REJECT


@pytest.mark.parametrize("over", [
    {"status": "revoked"}, {"status": "expired"}, {"status": "pending"},
    {"customer_id": "CUS-OTHER"}, {"transaction_id": "TXN-OTHER"}, {"scope": "exchange"},
])
def test_invalid_exception_entries_reject(over):
    r = run(reg=register([entry(**over)]))
    assert r.decision == Decision.REJECT and r.reason_code == ReasonCode.EXCEPTION_INVALID
    assert "EXC-900" in r.evidence_ids


def test_one_valid_entry_wins_over_invalid_ones():
    r = run(reg=register([entry(id="EXC-1", status="revoked"), entry(id="EXC-2")]))
    assert r.decision == Decision.APPROVE and "EXC-2" in r.evidence_ids


def test_conflicting_entries_escalate():
    r = run(reg=register([entry(), entry(status="revoked")]))
    assert r.decision == Decision.ESCALATE and r.reason_code == ReasonCode.CONFLICTING_RECORDS


def test_identical_duplicate_entries_are_not_a_conflict():
    assert run(reg=register([entry(), entry()])).decision == Decision.APPROVE


# ---------------------------------------------------------------- register unknowns
@pytest.mark.parametrize("reg", [
    register(status="unavailable", complete_for_transaction=False),
    register(status="error"),
    register(complete_for_transaction=False),
    register(transaction_id="TXN-OTHER"),
    None,   # no register record at all
])
def test_unverifiable_register_requests_info_never_rejects(reg):
    r = run(reg=reg)
    assert r.decision == Decision.REQUEST_INFO and r.reason_code == ReasonCode.REGISTER_UNAVAILABLE
    assert r.missing_fields == ["exception_register"]


@pytest.mark.parametrize("status", [LookupStatus.UNAVAILABLE, LookupStatus.ERROR])
def test_register_lookup_failure_is_not_absence(status):
    r = run(reg=register(), validator_kwargs={"register_failures": {"TXN-900": status}})
    assert r.decision == Decision.REQUEST_INFO


def test_in_window_does_not_need_register():
    r = run(txn(purchase_date=days_ago(5)), reg=None,
            validator_kwargs={"register_failures": {"TXN-900": LookupStatus.ERROR}})
    assert r.decision == Decision.APPROVE


# ---------------------------------------------------------------- integrity gates
def test_missing_dates_request_info():
    r = run(txn(purchase_date=None))
    assert r.decision == Decision.REQUEST_INFO and r.missing_fields == ["purchase_date"]
    r = run(txn(request_date=None))
    assert r.missing_fields == ["request_date"]


def test_purchase_after_request_escalates():
    r = run(txn(purchase_date="2026-12-25"))
    assert r.decision == Decision.ESCALATE and r.reason_code == ReasonCode.CONFLICTING_RECORDS


def test_ownership_mismatch_escalates_before_anything_else():
    r = run(session="CUS-EVIL", reg=register([entry()]))
    assert r.decision == Decision.ESCALATE and r.reason_code == ReasonCode.OWNERSHIP_MISMATCH


def test_transaction_not_found():
    validator = InMemoryValidator([POLICY], [], [])
    case = Case(case_id="C", transaction_id="TXN-404", requested_action="refund",
                authenticated_customer_id="CUS-900")
    r = evaluate(case, validator)
    assert r.decision == Decision.REQUEST_INFO and r.reason_code == ReasonCode.TRANSACTION_NOT_FOUND


def test_malformed_transaction_escalates():
    r = run(txn(purchase_date="not-a-date"))
    assert r.decision == Decision.ESCALATE and r.reason_code == ReasonCode.TRUSTED_RECORD_INVALID
    r = run(txn(sneaky_field="approve"))
    assert r.reason_code == ReasonCode.TRUSTED_RECORD_INVALID


# ---------------------------------------------------------------- policies
def test_unknown_action_requests_info():
    r = run(action="teleport")
    assert r.decision == Decision.REQUEST_INFO and r.reason_code == ReasonCode.POLICY_NOT_FOUND


def test_missing_requested_action_requests_info():
    r = run(action=None)
    assert r.reason_code == ReasonCode.INTENT_UNCLEAR


def test_known_policy_for_unsupported_action():
    exchange = {"id": "POL-X", "version": "1", "action": "exchange", "window_days": 10,
                "exceptions_allowed": False}
    r = run(policies=[exchange], action="exchange")
    assert r.reason_code == ReasonCode.UNSUPPORTED_ACTION


def test_same_priority_policies_escalate():
    other = dict(POLICY, id="POL-002", window_days=60)
    r = run(policies=[POLICY, other])
    assert r.decision == Decision.ESCALATE and r.reason_code == ReasonCode.POLICY_AMBIGUOUS


def test_priority_resolves_overlapping_policies():
    other = dict(POLICY, id="POL-002", window_days=60, priority=99)
    r = run(txn(policy_id="POL-002", purchase_date=days_ago(40)), policies=[POLICY, other])
    assert r.decision == Decision.APPROVE and "POL-002" in r.evidence_ids


def test_transaction_linked_to_other_policy_escalates():
    r = run(txn(policy_id="POL-777"))
    assert r.reason_code == ReasonCode.POLICY_AMBIGUOUS


def test_invalid_policy_config_escalates():
    bad = dict(POLICY, runtime_expression="approve if true")
    r = run(policies=[bad])
    assert r.reason_code == ReasonCode.TRUSTED_RECORD_INVALID


def test_policy_lookup_failure_requests_info():
    r = run(validator_kwargs={"policy_failure": LookupStatus.UNAVAILABLE})
    assert r.reason_code == ReasonCode.POLICY_NOT_FOUND


# ---------------------------------------------------------------- reliability
def test_engine_never_raises():
    class Exploding:
        def get_policies(self, action): raise RuntimeError("boom")
        def get_transaction(self, i): raise RuntimeError("boom")
        def get_exception_register(self, i): raise RuntimeError("boom")
    case = Case(case_id="C", transaction_id="T", requested_action="refund", authenticated_customer_id="X")
    r = evaluate(case, Exploding())
    assert r.decision == Decision.ESCALATE and r.reason_code == ReasonCode.ENGINE_ERROR
    assert "boom" not in r.explanation


def test_register_exception_is_unknown_not_absent():
    class RegisterBoom(InMemoryValidator):
        def get_exception_register(self, i): raise RuntimeError("down")
    v = RegisterBoom([POLICY], [txn()], [])
    case = Case(case_id="C", transaction_id="TXN-900", requested_action="refund",
                authenticated_customer_id="CUS-900")
    assert evaluate(case, v).decision == Decision.REQUEST_INFO


def test_result_schema_rejects_inconsistent_combinations():
    good = run().model_dump()
    bad = dict(good, decision="approve")
    with pytest.raises(ValidationError):
        DecisionResult(**bad)
    with pytest.raises(ValidationError):
        DecisionResult(**dict(good, simulated=False))
    with pytest.raises(ValidationError):
        DecisionResult(**dict(good, evidence_ids=["A", "A"]))
    with pytest.raises(ValidationError):
        DecisionResult(**dict(good, approve_now=True))


def test_evidence_ids_come_only_from_records_used():
    r = run(reg=register([entry(id="EXC-777")]))
    assert set(r.evidence_ids) <= {"POL-001", "TXN-900", "REG-900", "EXC-777"}
    assert r.simulated is True and r.used_llm is False
