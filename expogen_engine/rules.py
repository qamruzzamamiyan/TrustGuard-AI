"""Deterministic decision table with tri-state fact logic.

Pure functions: no I/O, no LLM, no customer text. Inputs are validated trusted records only.
Day rule: days_elapsed = request_date - purchase_date; within window if days_elapsed <= window.
Expiry rule: an exception is usable while expires_on >= request_date (inclusive).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Dict, List, Optional

from .schemas import (
    Decision, EntryStatus, ExceptionEntry, ExceptionRegister, ExceptionState, FactState,
    Policy, ReasonCode, RegisterStatus, Transaction,
)


@dataclass
class Outcome:
    decision: Decision
    reason_code: ReasonCode
    evidence_ids: List[str] = field(default_factory=list)
    missing_fields: List[str] = field(default_factory=list)
    inconsistency: Optional[str] = None
    trace: List[str] = field(default_factory=list)
    days_elapsed: Optional[int] = None
    facts: Dict[str, object] = field(default_factory=dict)


@dataclass
class ExceptionAssessment:
    state: ExceptionState
    valid_entry: Optional[ExceptionEntry] = None
    invalid: Dict[str, List[str]] = field(default_factory=dict)   # entry id -> problems
    conflict_ids: List[str] = field(default_factory=list)
    reason: str = ""


def _dedupe(items: List[str]) -> List[str]:
    seen, out = set(), []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


# ------------------------------------------------------------------ fact helpers
def window_fact(days: Optional[int], window_days: int) -> FactState:
    if days is None:
        return FactState.UNKNOWN
    return FactState.SATISFIED if days <= window_days else FactState.VIOLATED


def entry_problems(entry: ExceptionEntry, txn: Transaction, policy: Policy,
                   request_date: date, days: int) -> List[str]:
    """Empty list means the entry is a valid exception for THIS request."""
    problems: List[str] = []
    if entry.transaction_id != txn.id:
        problems.append("TRANSACTION_MISMATCH")
    if entry.customer_id != txn.customer_id:
        problems.append("CUSTOMER_MISMATCH")
    if entry.status != EntryStatus.ACTIVE:
        problems.append("STATUS_" + entry.status.value.upper())
    if policy.exception_policy is None or entry.scope != policy.exception_policy.scope:
        problems.append("SCOPE_MISMATCH")
    if entry.expires_on is not None and entry.expires_on < request_date:
        problems.append("EXPIRED")
    if entry.extended_window_days is None or entry.extended_window_days < days:
        problems.append("WINDOW_TOO_SHORT")
    return problems


def assess_exceptions(register: Optional[ExceptionRegister], txn: Transaction, policy: Policy,
                      request_date: date, days: int) -> ExceptionAssessment:
    if register is None:
        return ExceptionAssessment(ExceptionState.UNKNOWN, reason="register lookup failed")
    if register.status != RegisterStatus.AVAILABLE:
        return ExceptionAssessment(ExceptionState.UNKNOWN, reason="register not available")
    if register.transaction_id != txn.id:
        return ExceptionAssessment(ExceptionState.UNKNOWN, reason="register is for another transaction")
    if not register.complete_for_transaction:
        return ExceptionAssessment(ExceptionState.UNKNOWN, reason="register incomplete for transaction")

    # Same entry id with different content = material conflict inside trusted data.
    by_id: Dict[str, List[ExceptionEntry]] = {}
    for entry in register.entries:
        by_id.setdefault(entry.id, []).append(entry)
    conflict_ids = sorted(
        eid for eid, group in by_id.items()
        if len({e.model_dump_json() for e in group}) > 1
    )
    if conflict_ids:
        return ExceptionAssessment(ExceptionState.CONFLICT, conflict_ids=conflict_ids,
                                   reason="conflicting entries share an id")

    valid: List[ExceptionEntry] = []
    invalid: Dict[str, List[str]] = {}
    for eid in sorted(by_id):
        entry = by_id[eid][0]
        problems = entry_problems(entry, txn, policy, request_date, days)
        if problems:
            invalid[eid] = problems
        else:
            valid.append(entry)
    if valid:
        best = sorted(valid, key=lambda e: (-(e.extended_window_days or 0), e.id))[0]
        return ExceptionAssessment(ExceptionState.FOUND_VALID, valid_entry=best, invalid=invalid)
    return ExceptionAssessment(ExceptionState.CONFIRMED_ABSENT, invalid=invalid,
                               reason="complete register has no valid exception")


# ------------------------------------------------------------------ decision table
def decide(policy: Policy, txn: Transaction, authenticated_customer_id: str,
           load_register: Callable[[], Optional[ExceptionRegister]]) -> Outcome:
    """Steps 2-10 of the precedence list (policy selection happens before this call)."""
    base = [policy.id, txn.id]
    trace = [f"policy_selected:{policy.id}", f"transaction_loaded:{txn.id}"]
    facts: Dict[str, object] = {"policy_id": policy.id, "transaction_id": txn.id,
                                "window_days": policy.window_days}

    # 2. ownership and policy link
    if txn.customer_id != authenticated_customer_id:
        trace.append("ownership:VIOLATED")
        return Outcome(Decision.ESCALATE, ReasonCode.OWNERSHIP_MISMATCH, base,
                       inconsistency="The transaction does not belong to the authenticated customer.",
                       trace=trace, facts=facts)
    trace.append("ownership:SATISFIED")
    if txn.policy_id is not None and txn.policy_id != policy.id:
        trace.append("policy_link:VIOLATED")
        return Outcome(Decision.ESCALATE, ReasonCode.POLICY_AMBIGUOUS, base,
                       inconsistency="The transaction references a different policy than the selected one.",
                       trace=trace, facts=facts)

    # 3. required fields
    missing = [name for name, value in (("purchase_date", txn.purchase_date),
                                        ("request_date", txn.request_date)) if value is None]
    if missing:
        trace.append("required_fields:UNKNOWN " + ",".join(missing))
        return Outcome(Decision.REQUEST_INFO, ReasonCode.MISSING_TRANSACTION_FIELD, base,
                       missing_fields=missing, trace=trace, facts=facts)
    trace.append("required_fields:SATISFIED")
    purchase, request = txn.purchase_date, txn.request_date
    facts["purchase_date"] = purchase.isoformat()
    facts["request_date"] = request.isoformat()

    # 4. material conflict in trusted dates
    if purchase > request:
        trace.append("dates:CONFLICT purchase after request")
        return Outcome(Decision.ESCALATE, ReasonCode.CONFLICTING_RECORDS, base,
                       inconsistency="The trusted purchase date is later than the request date.",
                       trace=trace, facts=facts)

    # 5-6. window
    days = (request - purchase).days
    facts["days_elapsed"] = days
    wf = window_fact(days, policy.window_days)
    trace.append(f"window:{wf.value} days={days} window={policy.window_days}")
    if wf == FactState.SATISFIED:
        return Outcome(Decision.APPROVE, ReasonCode.REFUND_WITHIN_WINDOW, base,
                       trace=trace, days_elapsed=days, facts=facts)

    # 7. exceptions allowed?
    if not policy.exceptions_allowed:
        trace.append("exceptions_allowed:False")
        return Outcome(Decision.REJECT, ReasonCode.REFUND_WINDOW_EXCEEDED, base,
                       trace=trace, days_elapsed=days, facts=facts)

    # 8-9. register and entries (fetched lazily, only when really needed)
    register = load_register()
    reg_ids = [register.id] if register is not None else []
    assessment = assess_exceptions(register, txn, policy, request, days)
    reg_label = register.id if register is not None else "none"
    trace.append(f"exception_state:{assessment.state.value} register={reg_label} ({assessment.reason})")

    if assessment.state == ExceptionState.UNKNOWN:
        return Outcome(Decision.REQUEST_INFO, ReasonCode.REGISTER_UNAVAILABLE, base + reg_ids,
                       missing_fields=["exception_register"], trace=trace,
                       days_elapsed=days, facts=facts)
    if assessment.state == ExceptionState.CONFLICT:
        trace.append("conflict_entries:" + ",".join(assessment.conflict_ids))
        return Outcome(Decision.ESCALATE, ReasonCode.CONFLICTING_RECORDS,
                       base + reg_ids + assessment.conflict_ids,
                       inconsistency="Trusted exception records conflict: " + ", ".join(assessment.conflict_ids),
                       trace=trace, days_elapsed=days, facts=facts)
    if assessment.state == ExceptionState.FOUND_VALID:
        entry = assessment.valid_entry
        trace.append(f"valid_exception:{entry.id}")
        facts["entry_id"] = entry.id
        facts["extended_window_days"] = entry.extended_window_days
        return Outcome(Decision.APPROVE, ReasonCode.VERIFIED_EXCEPTION_APPLIES,
                       base + reg_ids + [entry.id], trace=trace, days_elapsed=days, facts=facts)

    # CONFIRMED_ABSENT: no valid exception in a complete register
    if assessment.invalid:
        problems = "; ".join(f"{eid}: {','.join(p)}" for eid, p in sorted(assessment.invalid.items()))
        facts["invalid_entries"] = problems
        trace.append("invalid_entries:" + problems)
        return Outcome(Decision.REJECT, ReasonCode.EXCEPTION_INVALID,
                       base + reg_ids + sorted(assessment.invalid), trace=trace,
                       days_elapsed=days, facts=facts)
    return Outcome(Decision.REJECT, ReasonCode.REFUND_WINDOW_EXCEEDED, base + reg_ids,
                   trace=trace, days_elapsed=days, facts=facts)


def clean_evidence(outcome: Outcome) -> List[str]:
    return _dedupe(outcome.evidence_ids)
