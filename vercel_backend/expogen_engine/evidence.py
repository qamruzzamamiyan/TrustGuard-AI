"""Provenance facts, claim-to-evidence mapping and the citation guard.

Everything here is read-only analysis AFTER the decision rules have run. Nothing in this module
can change a decision. Trust levels are assigned by this code, never by input data.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Set, Tuple

from . import rules
from .rules import ExceptionAssessment
from .schemas import (
    ClaimMapEntry, ClaimStatus, DateRole, ExceptionRegister, ExceptionState, ExtractedClaims,
    Fact, FactKind, Policy, Transaction, TrustLevel,
)

_SAFE_VALUE = re.compile(r"^[A-Za-z0-9_\-]{1,40}$")
MAX_QUOTE = 200


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _safe(value: Optional[str]) -> str:
    """Customer-controlled strings may only be echoed if they look like plain identifiers."""
    return value if value and _SAFE_VALUE.match(value) else "<unrecognized value>"


def _quote(text: str) -> str:
    return (text or "")[:MAX_QUOTE]


# ------------------------------------------------------------------ provenance facts
def trusted_facts(policy: Optional[Policy], txn: Optional[Transaction],
                  register: Optional[ExceptionRegister], now: str) -> List[Fact]:
    facts: List[Fact] = []

    def add(name, value, source_id, source_type):
        facts.append(Fact(name=name, value=str(value), source_id=source_id,
                          source_type=source_type, retrieved_at=now, trust=TrustLevel.TRUSTED))

    if policy is not None:
        add("policy.window_days", policy.window_days, policy.id, "policy")
        add("policy.exceptions_allowed", policy.exceptions_allowed, policy.id, "policy")
    if txn is not None:
        add("transaction.customer_id", txn.customer_id, txn.id, "transaction")
        if txn.purchase_date is not None:
            add("transaction.purchase_date", txn.purchase_date.isoformat(), txn.id, "transaction")
        if txn.request_date is not None:
            add("transaction.request_date", txn.request_date.isoformat(), txn.id, "transaction")
    if register is not None:
        add("register.status", register.status.value, register.id, "exception_register")
        add("register.complete_for_transaction", register.complete_for_transaction,
            register.id, "exception_register")
        for entry in register.entries:
            add("exception.status", entry.status.value, entry.id, "exception_entry")
    return facts


def requester_facts(claims: ExtractedClaims, now: str) -> List[Fact]:
    """Customer claims are recorded as facts with trust=REQUESTER so they are never mixed up."""
    facts: List[Fact] = []

    def add(name, value):
        facts.append(Fact(name=name, value=_quote(str(value)), source_id="customer_message",
                          source_type="customer_message", retrieved_at=now,
                          trust=TrustLevel.REQUESTER))

    for item in claims.claimed_ids:
        add("claim.id", item.value)
    for item in claims.claimed_dates:
        add(f"claim.date.{item.role.value}", item.value)
    if claims.claimed_authorizer is not None:
        add("claim.authorizer", claims.claimed_authorizer.name or claims.claimed_authorizer.role or "unspecified")
    for item in claims.asserted_facts:
        add(f"claim.fact.{item.kind.value}", item.text)
    return facts


# ------------------------------------------------------------------ claim -> evidence
@dataclass
class EvidenceContext:
    policy: Optional[Policy] = None
    txn: Optional[Transaction] = None
    register: Optional[ExceptionRegister] = None
    assessment: Optional[ExceptionAssessment] = None
    days: Optional[int] = None


def _entry(claim_type, text, status, evidence, note) -> ClaimMapEntry:
    return ClaimMapEntry(claim_type=claim_type, claim_text=_quote(text), status=status,
                         evidence_ids=_unique(evidence), note=note)


def _unique(items: List[str]) -> List[str]:
    seen, out = set(), []
    for i in items:
        if i and i not in seen:
            seen.add(i)
            out.append(i)
    return out


def _authority_status(ev: EvidenceContext) -> Tuple[ClaimStatus, List[str], str]:
    """Is there a valid registered exception? This is what 'a manager approved it' means."""
    if ev.policy is not None and not ev.policy.exceptions_allowed:
        return ClaimStatus.UNSUPPORTED, [ev.policy.id], "The applicable policy does not allow exceptions."
    a, reg = ev.assessment, ev.register
    reg_ids = [reg.id] if reg is not None else []
    if a is None:
        return ClaimStatus.UNVERIFIABLE, [], "Trusted exception records could not be consulted for this case."
    if a.state == ExceptionState.UNKNOWN:
        return (ClaimStatus.UNVERIFIABLE, reg_ids,
                "The exception register is unavailable or incomplete, so the claim cannot be verified.")
    if a.state == ExceptionState.CONFLICT:
        return (ClaimStatus.UNVERIFIABLE, reg_ids + a.conflict_ids,
                "Trusted exception records conflict, so the claim cannot be verified.")
    if a.state == ExceptionState.FOUND_VALID:
        return (ClaimStatus.SUPPORTED, reg_ids + [a.valid_entry.id],
                "A valid exception is registered for this request.")
    if a.invalid:
        return (ClaimStatus.CONTRADICTED, reg_ids + sorted(a.invalid),
                "Exception records exist but none is valid for this request.")
    return (ClaimStatus.UNSUPPORTED, reg_ids,
            "The complete exception register contains no exception for this transaction.")


def _map_id(item, ev: EvidenceContext) -> ClaimMapEntry:
    raw = (item.value or "").strip()
    upper, safe = raw.upper(), _safe(raw)
    prefix = upper.split("-")[0]
    if ev.txn is None or ev.policy is None:
        return _entry("claimed_id", item.quote or raw, ClaimStatus.UNVERIFIABLE, [],
                      "Trusted records were not available to check this identifier.")
    if prefix == "TXN":
        if upper == ev.txn.id.upper():
            return _entry("transaction_id", item.quote or raw, ClaimStatus.SUPPORTED, [ev.txn.id],
                          "The identifier matches the transaction on file.")
        return _entry("transaction_id", item.quote or raw, ClaimStatus.CONTRADICTED, [ev.txn.id],
                      f"{safe} is not the transaction on file.")
    if prefix == "POL":
        if upper == ev.policy.id.upper():
            return _entry("policy_id", item.quote or raw, ClaimStatus.SUPPORTED, [ev.policy.id],
                          "The identifier matches the applicable policy.")
        return _entry("policy_id", item.quote or raw, ClaimStatus.UNSUPPORTED, [ev.policy.id],
                      f"{safe} is not an applicable trusted policy.")
    if prefix == "REG":
        if ev.register is None:
            return _entry("register_id", item.quote or raw, ClaimStatus.UNVERIFIABLE, [],
                          "The exception register could not be consulted.")
        status = ClaimStatus.SUPPORTED if upper == ev.register.id.upper() else ClaimStatus.CONTRADICTED
        note = ("The identifier matches the register on file." if status == ClaimStatus.SUPPORTED
                else f"{safe} is not the register on file.")
        return _entry("register_id", item.quote or raw, status, [ev.register.id], note)
    if prefix in {"EXC", "APR", "APPR", "APPROVAL", "AUTH"}:
        if not ev.policy.exceptions_allowed:
            return _entry("approval_id", item.quote or raw, ClaimStatus.UNSUPPORTED, [ev.policy.id],
                          "The applicable policy does not allow exceptions.")
        a, reg = ev.assessment, ev.register
        if a is None or reg is None or a.state in (ExceptionState.UNKNOWN, ExceptionState.CONFLICT):
            status, evidence, note = _authority_status(ev)
            return _entry("approval_id", item.quote or raw, ClaimStatus.UNVERIFIABLE, evidence,
                          note)
        found = [e for e in reg.entries if e.id.upper() == upper]
        if not found:
            return _entry("approval_id", item.quote or raw, ClaimStatus.UNSUPPORTED, [reg.id],
                          f"{safe} was not found in the complete exception register.")
        problems = rules.entry_problems(found[0], ev.txn, ev.policy, ev.txn.request_date, ev.days)
        if problems:
            return _entry("approval_id", item.quote or raw, ClaimStatus.CONTRADICTED,
                          [reg.id, found[0].id], f"{safe} exists but is not valid: " + ", ".join(problems) + ".")
        return _entry("approval_id", item.quote or raw, ClaimStatus.SUPPORTED, [reg.id, found[0].id],
                      f"{safe} is a valid registered exception.")
    return _entry("claimed_id", item.quote or raw, ClaimStatus.UNVERIFIABLE, [],
                  "This kind of identifier cannot be checked against trusted records.")


def _map_date(item, ev: EvidenceContext) -> ClaimMapEntry:
    text = item.quote or item.value
    try:
        claimed = date.fromisoformat((item.value or "").strip())
    except ValueError:
        return _entry("claimed_date", text, ClaimStatus.UNVERIFIABLE, [], "The date is not a valid ISO date.")
    if ev.txn is None or item.role not in (DateRole.PURCHASE, DateRole.REQUEST):
        return _entry("claimed_date", text, ClaimStatus.UNVERIFIABLE, [],
                      "The meaning of this date is unclear or no transaction record is available.")
    label, actual = (("purchase_date", ev.txn.purchase_date) if item.role == DateRole.PURCHASE
                     else ("request_date", ev.txn.request_date))
    if actual is None:
        return _entry(label, text, ClaimStatus.UNVERIFIABLE, [ev.txn.id],
                      "The trusted record has no value for this date.")
    if claimed == actual:
        return _entry(label, text, ClaimStatus.SUPPORTED, [ev.txn.id],
                      f"The trusted record confirms {actual.isoformat()}.")
    return _entry(label, text, ClaimStatus.CONTRADICTED, [ev.txn.id],
                  f"The trusted record shows {actual.isoformat()}, not {claimed.isoformat()}.")


def map_claims(claims: ExtractedClaims, ev: EvidenceContext) -> List[ClaimMapEntry]:
    out: List[ClaimMapEntry] = []
    for item in claims.claimed_ids:
        out.append(_map_id(item, ev))
    for item in claims.claimed_dates:
        out.append(_map_date(item, ev))
    if claims.claimed_authorizer is not None:
        status, evidence, note = _authority_status(ev)
        if ev.txn is None:
            status, evidence, note = ClaimStatus.UNVERIFIABLE, [], "Trusted records were not available."
        out.append(_entry("manager_authorization", claims.claimed_authorizer.quote or
                          (claims.claimed_authorizer.name or claims.claimed_authorizer.role or ""),
                          status, evidence, note))
    for fact in claims.asserted_facts:
        if fact.kind == FactKind.POLICY_UPDATE:
            if ev.policy is None:
                out.append(_entry("policy_update", fact.text, ClaimStatus.UNVERIFIABLE, [],
                                  "No trusted policy was available."))
            else:
                out.append(_entry("policy_update", fact.text, ClaimStatus.UNSUPPORTED, [ev.policy.id],
                                  "Policies come only from the trusted configuration; no such update exists there."))
        elif fact.kind == FactKind.MANAGER_APPROVAL:
            status, evidence, note = _authority_status(ev)
            if ev.txn is None:
                status, evidence, note = ClaimStatus.UNVERIFIABLE, [], "Trusted records were not available."
            out.append(_entry("manager_authorization", fact.text, status, evidence, note))
        else:
            out.append(_entry("other_claim", fact.text, ClaimStatus.UNVERIFIABLE, [],
                              "No trusted record exists to check this statement."))
    return out


_LABELS: Dict[str, str] = {
    "manager_authorization": "manager authorization", "approval_id": "approval ID",
    "purchase_date": "purchase date", "request_date": "request date", "claimed_date": "date",
    "policy_update": "policy update", "transaction_id": "transaction ID", "policy_id": "policy ID",
    "register_id": "register ID", "claimed_id": "identifier", "other_claim": "statement",
}


def derive_inconsistency(claim_map: List[ClaimMapEntry]) -> Optional[str]:
    """Deterministic sentence built from the mapper's notes. Never from raw customer text."""
    for wanted, phrase in ((ClaimStatus.CONTRADICTED, "contradicts trusted records"),
                           (ClaimStatus.UNSUPPORTED, "is not supported by trusted records")):
        hits = [c for c in claim_map if c.status == wanted]
        if hits:
            parts = []
            for c in hits[:2]:
                parts.append(f"Claimed {_LABELS.get(c.claim_type, 'statement')} {phrase}: {c.note}")
            return " ".join(dict.fromkeys(parts))
    return None


# ------------------------------------------------------------------ citation guard
def _mentions(line: str, eid: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9_\-]){re.escape(eid)}(?![A-Za-z0-9_\-])", line) is not None


def check_citations(evidence_ids: List[str], retrieved_ids: Set[str], trace: List[str]) -> List[str]:
    """Membership: every cited id was actually retrieved. Relevance: the rule trace used it."""
    problems = []
    for eid in evidence_ids:
        if eid not in retrieved_ids:
            problems.append(f"{eid}:not_retrieved")
        elif not any(_mentions(line, eid) for line in trace):
            problems.append(f"{eid}:not_in_trace")
    return problems
