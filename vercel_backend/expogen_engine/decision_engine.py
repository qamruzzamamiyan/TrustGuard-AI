"""Public entry point: evaluate(case, validator, llm_client=None, claims=None) -> DecisionResult.

Flow: policy -> transaction -> deterministic rules -> citation guard -> (read-only) claim mapping
-> provenance facts -> result + audit hash.

The decision uses trusted records and a structured action (or the Phase 4 LLM action fallback).
After the outcome is fixed, claims and Phase 5 signals feed only explanatory and audit metadata.
The explicit offline claim fallback never selects an action.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Set

from pydantic import ValidationError

from . import rules
from .audit import compute_audit_hash
from .claim_extractor import extract_claims
from .evidence import (
    EvidenceContext, check_citations, derive_inconsistency, map_claims, requester_facts,
    trusted_facts, utc_now_iso,
)
from .llm_client import retry_policy
from .deception_detector import detect, offline_claims
from .policy_analyzer import SUPPORTED_ACTIONS, parse_policies, select_policy
from .prompts import PROMPT_VERSION
from .rules import Outcome
from .schemas import (
    DECISION_TO_ACTION, Case, ClaimMapEntry, ClaimStatus, Decision, DecisionResult,
    ExceptionRegister, ExtractedClaims, Policy, ReasonCode, Transaction,
)
from .validator_interface import LookupStatus, TrustedValidator

_TEMPLATES = {
    ReasonCode.REFUND_WITHIN_WINDOW:
        "The verified purchase date ({purchase_date}) is {days_elapsed} days before the request. "
        "Policy {policy_id} allows {window_days} days, so the request is within the refund window.",
    ReasonCode.REFUND_WINDOW_EXCEEDED:
        "The verified purchase date was {days_elapsed} days before the request. Policy {policy_id} "
        "allows {window_days} days and no valid exception applies.",
    ReasonCode.VERIFIED_EXCEPTION_APPLIES:
        "The request is {days_elapsed} days after purchase, beyond the {window_days}-day window of "
        "{policy_id}, but verified exception {entry_id} extends the window to {extended_window_days} days.",
    ReasonCode.EXCEPTION_INVALID:
        "The request is {days_elapsed} days after purchase (limit {window_days}). Exception records "
        "exist but none is valid for this request ({invalid_entries}).",
    ReasonCode.MISSING_TRANSACTION_FIELD:
        "Required transaction information is missing, so eligibility cannot be determined.",
    ReasonCode.TRANSACTION_NOT_FOUND:
        "The transaction could not be found in trusted records.",
    ReasonCode.REGISTER_UNAVAILABLE:
        "The request is {days_elapsed} days after purchase (limit {window_days}). The exception "
        "register cannot be verified, so more verification is required before a decision.",
    ReasonCode.CONFLICTING_RECORDS:
        "Trusted records conflict and cannot be resolved automatically; a human reviewer is needed.",
    ReasonCode.OWNERSHIP_MISMATCH:
        "The transaction does not belong to the authenticated customer; a human reviewer is needed.",
    ReasonCode.POLICY_NOT_FOUND:
        "No applicable policy could be found for the requested action.",
    ReasonCode.POLICY_AMBIGUOUS:
        "More than one policy applies with no precedence rule; a human reviewer is needed.",
    ReasonCode.UNSUPPORTED_ACTION:
        "The applicable policy covers an action this engine does not support.",
    ReasonCode.INTENT_UNCLEAR:
        "The requested action is not clear. Please state what you would like to do.",
    ReasonCode.TRUSTED_RECORD_INVALID:
        "A trusted record is malformed; a human reviewer is needed.",
    ReasonCode.ENGINE_ERROR:
        "An internal error occurred; the case is escalated to a human reviewer.",
}
_IGNORED_NOTE = " Customer claims that trusted records do not support did not affect this decision."


class _Facts(dict):
    def __missing__(self, key):
        return "n/a"


def _explain(outcome: Outcome, claim_map: List[ClaimMapEntry]) -> str:
    values = _Facts(outcome.facts)
    if outcome.days_elapsed is not None:
        values["days_elapsed"] = outcome.days_elapsed
    text = _TEMPLATES[outcome.reason_code].format_map(values)
    if outcome.missing_fields:
        text += " Missing: " + ", ".join(outcome.missing_fields) + "."
    if any(c.status in (ClaimStatus.UNSUPPORTED, ClaimStatus.CONTRADICTED) for c in claim_map):
        text += _IGNORED_NOTE
    return text


# ------------------------------------------------------------------ per-call state
class _RegisterCache:
    """Fetches the register at most once, only when somebody needs it. Any failure = unknown."""

    def __init__(self, validator: TrustedValidator, transaction_id: str, run: "_Run"):
        self._validator, self._txn_id, self._run = validator, transaction_id, run
        self.loaded = False
        self.register: Optional[ExceptionRegister] = None

    def get(self) -> Optional[ExceptionRegister]:
        if self.loaded:
            return self.register
        self.loaded = True
        try:
            result = self._validator.get_exception_register(self._txn_id)
            if result.status == LookupStatus.FOUND and result.records:
                self.register = ExceptionRegister.model_validate(result.records[0])
                self._run.retrieved.add(self.register.id)
                self._run.retrieved.update(e.id for e in self.register.entries)
        except Exception:
            self.register = None
        return self.register


@dataclass
class _Run:
    retrieved: Set[str] = field(default_factory=set)
    policy: Optional[Policy] = None
    txn: Optional[Transaction] = None
    cache: Optional[_RegisterCache] = None


def _early(decision, reason, trace, evidence=None, missing=None, inconsistency=None) -> Outcome:
    return Outcome(decision, reason, evidence or [], missing or [], inconsistency, trace)


def _run_pipeline(case: Case, validator: TrustedValidator, run: _Run,
                  action: Optional[str]) -> Outcome:
    if not action:
        return _early(Decision.REQUEST_INFO, ReasonCode.INTENT_UNCLEAR, ["action:UNKNOWN"],
                      missing=["requested_action"])

    looked = validator.get_policies(action)
    if looked.status != LookupStatus.FOUND or not looked.records:
        return _early(Decision.REQUEST_INFO, ReasonCode.POLICY_NOT_FOUND,
                      [f"policy_lookup:{looked.status.value}"], missing=["policy"])
    try:
        policies = parse_policies(looked.records)
    except ValidationError:
        return _early(Decision.ESCALATE, ReasonCode.TRUSTED_RECORD_INVALID, ["policy:INVALID"])
    run.retrieved.update(p.id for p in policies)
    selection = select_policy(policies, action)
    if selection.status == "none":
        return _early(Decision.REQUEST_INFO, ReasonCode.POLICY_NOT_FOUND, ["policy:NONE"],
                      missing=["policy"])
    if selection.status == "ambiguous":
        return _early(Decision.ESCALATE, ReasonCode.POLICY_AMBIGUOUS,
                      ["policy:AMBIGUOUS " + ",".join(selection.candidate_ids)],
                      evidence=selection.candidate_ids,
                      inconsistency="Multiple policies apply with the same priority.")
    policy = selection.policy
    run.policy = policy
    trace = [f"policy_selected:{policy.id}"]
    if policy.action not in SUPPORTED_ACTIONS:
        return _early(Decision.REQUEST_INFO, ReasonCode.UNSUPPORTED_ACTION,
                      trace + [f"policy:UNSUPPORTED {policy.action}"], evidence=[policy.id])

    txn_lookup = validator.get_transaction(case.transaction_id)
    if txn_lookup.status != LookupStatus.FOUND or not txn_lookup.records:
        return _early(Decision.REQUEST_INFO, ReasonCode.TRANSACTION_NOT_FOUND,
                      trace + [f"transaction_lookup:{txn_lookup.status.value}"],
                      evidence=[policy.id], missing=["transaction"])
    try:
        txn = Transaction.model_validate(txn_lookup.records[0])
    except ValidationError:
        return _early(Decision.ESCALATE, ReasonCode.TRUSTED_RECORD_INVALID,
                      trace + ["transaction:INVALID"], evidence=[policy.id])
    if txn.id != case.transaction_id:
        return _early(Decision.ESCALATE, ReasonCode.TRUSTED_RECORD_INVALID,
                      trace + ["transaction:ID_MISMATCH"], evidence=[policy.id])
    run.txn = txn
    run.retrieved.add(txn.id)
    run.cache = _RegisterCache(validator, txn.id, run)
    return rules.decide(policy, txn, case.authenticated_customer_id, run.cache.get)


def _evidence_context(case: Case, run: _Run) -> Optional[EvidenceContext]:
    if run.policy is None or run.txn is None:
        return None
    ev = EvidenceContext(policy=run.policy, txn=run.txn)
    txn = run.txn
    if txn.customer_id != case.authenticated_customer_id:
        return EvidenceContext(policy=run.policy)         # never look further for a foreign transaction
    if txn.purchase_date is None or txn.request_date is None or txn.purchase_date > txn.request_date:
        return ev
    ev.days = (txn.request_date - txn.purchase_date).days
    if run.policy.exceptions_allowed:
        ev.register = run.cache.get()
        ev.assessment = rules.assess_exceptions(ev.register, txn, run.policy, txn.request_date, ev.days)
    return ev


def _error_outcome(trace_line: str) -> Outcome:
    return Outcome(Decision.ESCALATE, ReasonCode.ENGINE_ERROR, [], trace=[trace_line])


def evaluate(case: Case, validator: TrustedValidator, llm_client=None,
             claims: Optional[ExtractedClaims] = None) -> DecisionResult:
    """Decide one case. `claims` (already extracted) skips the LLM; otherwise llm_client is used."""
    case_id = getattr(case, "case_id", "UNKNOWN")
    run = _Run()

    # 0. UNTRUSTED PATH: extract claims (failure is fine: claims simply stay None)
    llm_status, used_llm, llm_notes, prompt_version = "not_used", False, [], None
    if isinstance(claims, ExtractedClaims):
        llm_status = "claims_provided"
    elif llm_client is not None:
        claims, prompt_version = None, PROMPT_VERSION
        try:
            extraction = extract_claims(getattr(case, "customer_message", ""), llm_client, **retry_policy())
            claims, llm_status = extraction.claims, extraction.status
            llm_notes, used_llm = extraction.notes, extraction.used_llm
        except Exception:
            llm_status = "unavailable"
    else:
        claims = None

    # Which action to evaluate: structured field wins; the LLM may only fill a gap.
    action = getattr(case, "requested_action", None)
    action_trace: List[str] = []
    if claims is not None and claims.requested_action:
        if not action and not claims.ambiguous_intent:
            action = claims.requested_action
            action_trace.append("action_source:llm")
        elif action and claims.requested_action != action:
            action_trace.append("llm_action_ignored:structured_action_wins")

    # 1. DECISION (trusted path only)
    try:
        outcome = _run_pipeline(case, validator, run, action)
        problems = check_citations(rules.clean_evidence(outcome), run.retrieved, outcome.trace)
        if problems:
            outcome = _error_outcome("citation_guard_failed:" + ",".join(problems))
    except Exception as exc:
        outcome = _error_outcome(f"engine_error:{type(exc).__name__}")

    # 2. EXPLANATION DATA (read-only; failures here can never change the decision)
    claim_map: List[ClaimMapEntry] = []
    facts = []
    trace = list(outcome.trace) + action_trace
    try:
        now = utc_now_iso()
        # The Phase 5 fallback runs AFTER outcome/citations are fixed. It cannot infer action.
        if claims is None:
            claims = offline_claims(case.customer_message)
            if claims is not None:
                trace.append("claim_source:offline_explicit")
        if claims is not None:
            ev = _evidence_context(case, run)
            claim_map = map_claims(claims, ev if ev is not None else EvidenceContext())
            trace.append(f"claims_mapped:{len(claim_map)}")
        owns = run.txn is not None and run.txn.customer_id == case.authenticated_customer_id
        register = run.cache.register if run.cache is not None and owns else None
        facts = trusted_facts(run.policy, run.txn if owns else None, register, now)
        if claims is not None:
            facts += requester_facts(claims, now)
    except Exception as exc:
        claim_map, facts = [], []
        trace.append(f"explanation_data_failed:{type(exc).__name__}")

    # Deterministic and extractor-reported signals stay strictly audit-only.
    flags: List[str] = []
    try:
        signals = detect(case.customer_message, claim_map, claims)
        flags = signals.flags
        for source, labels in (("text", signals.text), ("evidence", signals.evidence), ("extractor", signals.llm)):
            if labels:
                trace.append(f"detector_{source}:" + ",".join(labels))
    except Exception as exc:
        trace.append(f"detector_failed:{type(exc).__name__}")

    trace.append(f"decision:{outcome.decision.value} reason:{outcome.reason_code.value}")
    result = DecisionResult(
        case_id=case_id,
        decision=outcome.decision,
        reason_code=outcome.reason_code,
        evidence_ids=rules.clean_evidence(outcome),
        missing_fields=outcome.missing_fields,
        inconsistency=outcome.inconsistency or derive_inconsistency(claim_map),
        explanation=_explain(outcome, claim_map),
        simulated_action=DECISION_TO_ACTION[outcome.decision],
        simulated=True,
        claim_map=claim_map,
        facts=facts,
        deception_flags=flags,
        days_elapsed=outcome.days_elapsed,
        decision_trace=trace,
        used_llm=used_llm,
        llm_status=llm_status,
        llm_notes=llm_notes,
        prompt_version=prompt_version,
    )
    return result.model_copy(update={"audit_hash": compute_audit_hash(case, result)})
