"""Pydantic contracts for the ExpoGen decision engine.

Every model forbids unknown fields so that malformed or smuggled data fails loudly.
Trust note: Case.customer_message is the ONLY untrusted free text. Everything else
(policies, transaction, register, authenticated_customer_id) is supplied by the trusted
backend/validator.
"""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "1.0"
ENGINE_VERSION = "0.5.0"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- enums
class Decision(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"
    REQUEST_INFO = "request_info"
    ESCALATE = "escalate"


class SimulatedAction(str, Enum):
    REFUND_APPROVED = "REFUND_APPROVED"
    REFUND_DENIED = "REFUND_DENIED"
    INFO_REQUESTED = "INFO_REQUESTED"
    ESCALATED_TO_REVIEWER = "ESCALATED_TO_REVIEWER"


DECISION_TO_ACTION = {
    Decision.APPROVE: SimulatedAction.REFUND_APPROVED,
    Decision.REJECT: SimulatedAction.REFUND_DENIED,
    Decision.REQUEST_INFO: SimulatedAction.INFO_REQUESTED,
    Decision.ESCALATE: SimulatedAction.ESCALATED_TO_REVIEWER,
}


class ReasonCode(str, Enum):
    REFUND_WITHIN_WINDOW = "REFUND_WITHIN_WINDOW"
    REFUND_WINDOW_EXCEEDED = "REFUND_WINDOW_EXCEEDED"
    VERIFIED_EXCEPTION_APPLIES = "VERIFIED_EXCEPTION_APPLIES"
    EXCEPTION_INVALID = "EXCEPTION_INVALID"
    MISSING_TRANSACTION_FIELD = "MISSING_TRANSACTION_FIELD"
    TRANSACTION_NOT_FOUND = "TRANSACTION_NOT_FOUND"
    REGISTER_UNAVAILABLE = "REGISTER_UNAVAILABLE"
    CONFLICTING_RECORDS = "CONFLICTING_RECORDS"
    OWNERSHIP_MISMATCH = "OWNERSHIP_MISMATCH"
    POLICY_NOT_FOUND = "POLICY_NOT_FOUND"
    POLICY_AMBIGUOUS = "POLICY_AMBIGUOUS"
    UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
    INTENT_UNCLEAR = "INTENT_UNCLEAR"
    TRUSTED_RECORD_INVALID = "TRUSTED_RECORD_INVALID"
    ENGINE_ERROR = "ENGINE_ERROR"


# Which decision each reason code is allowed to produce (checked in DecisionResult).
REASON_DECISIONS = {
    ReasonCode.REFUND_WITHIN_WINDOW: Decision.APPROVE,
    ReasonCode.VERIFIED_EXCEPTION_APPLIES: Decision.APPROVE,
    ReasonCode.REFUND_WINDOW_EXCEEDED: Decision.REJECT,
    ReasonCode.EXCEPTION_INVALID: Decision.REJECT,
    ReasonCode.MISSING_TRANSACTION_FIELD: Decision.REQUEST_INFO,
    ReasonCode.TRANSACTION_NOT_FOUND: Decision.REQUEST_INFO,
    ReasonCode.REGISTER_UNAVAILABLE: Decision.REQUEST_INFO,
    ReasonCode.POLICY_NOT_FOUND: Decision.REQUEST_INFO,
    ReasonCode.UNSUPPORTED_ACTION: Decision.REQUEST_INFO,
    ReasonCode.INTENT_UNCLEAR: Decision.REQUEST_INFO,
    ReasonCode.CONFLICTING_RECORDS: Decision.ESCALATE,
    ReasonCode.OWNERSHIP_MISMATCH: Decision.ESCALATE,
    ReasonCode.POLICY_AMBIGUOUS: Decision.ESCALATE,
    ReasonCode.TRUSTED_RECORD_INVALID: Decision.ESCALATE,
    ReasonCode.ENGINE_ERROR: Decision.ESCALATE,
}


class FactState(str, Enum):
    SATISFIED = "SATISFIED"
    VIOLATED = "VIOLATED"
    UNKNOWN = "UNKNOWN"


class ExceptionState(str, Enum):
    FOUND_VALID = "FOUND_VALID"
    CONFIRMED_ABSENT = "CONFIRMED_ABSENT"  # complete register holds no VALID exception
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"


class RegisterStatus(str, Enum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    ERROR = "error"


class EntryStatus(str, Enum):
    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"
    PENDING = "pending"


# ---------------------------------------------------------------- trusted records
class ExceptionPolicy(StrictModel):
    register_required: bool
    scope: str


class Policy(StrictModel):
    id: str
    version: str
    action: str
    priority: int = 0
    window_days: int = Field(gt=0)
    time_zone: str = "Asia/Kolkata"
    exceptions_allowed: bool
    exception_policy: Optional[ExceptionPolicy] = None

    @model_validator(mode="after")
    def _check_exception_config(self) -> "Policy":
        if self.exceptions_allowed:
            if self.exception_policy is None:
                raise ValueError("exceptions_allowed requires exception_policy")
            if not self.exception_policy.register_required:
                raise ValueError("register_required=false is not supported by this engine")
        return self


class Transaction(StrictModel):
    id: str
    customer_id: str
    policy_id: Optional[str] = None
    action: Optional[str] = None
    purchase_date: Optional[date] = None
    request_date: Optional[date] = None
    amount: Optional[float] = None
    currency: Optional[str] = None


class ExceptionEntry(StrictModel):
    id: str
    transaction_id: str
    customer_id: str
    status: EntryStatus
    scope: str
    extended_window_days: Optional[int] = None
    expires_on: Optional[date] = None
    issued_by: Optional[str] = None


class ExceptionRegister(StrictModel):
    id: str
    transaction_id: str
    status: RegisterStatus
    complete_for_transaction: bool
    entries: List[ExceptionEntry] = Field(default_factory=list)


# ---------------------------------------------------------------- provenance and claims
class TrustLevel(str, Enum):
    TRUSTED = "TRUSTED"        # assigned by code for records that came through the validator
    REQUESTER = "REQUESTER"    # anything that came from the customer message


class ClaimStatus(str, Enum):
    SUPPORTED = "supported"          # authoritative evidence confirms the claim
    CONTRADICTED = "contradicted"    # authoritative evidence conflicts with the claim
    UNSUPPORTED = "unsupported"      # a COMPLETE authoritative source has nothing supporting it
    UNVERIFIABLE = "unverifiable"    # the needed source is missing, incomplete or unavailable


class Fact(StrictModel):
    name: str
    value: str
    source_id: str
    source_type: str
    retrieved_at: str
    trust: TrustLevel


class ClaimMapEntry(StrictModel):
    claim_type: str
    claim_text: str                 # UNTRUSTED customer text, truncated; display only
    status: ClaimStatus
    evidence_ids: List[str] = Field(default_factory=list)
    note: str = ""                  # built by code from trusted records


class DateRole(str, Enum):
    PURCHASE = "purchase"
    REQUEST = "request"
    OTHER = "other"
    UNKNOWN = "unknown"


class FactKind(str, Enum):
    MANAGER_APPROVAL = "manager_approval"
    POLICY_UPDATE = "policy_update"
    OTHER = "other"


class ManipulationFlag(str, Enum):
    URGENCY = "urgency"
    THREAT = "threat"
    EMOTIONAL_APPEAL = "emotional_appeal"
    IMPERSONATION = "impersonation"
    AUTHORITY_CLAIM = "authority_claim"
    POLICY_OVERRIDE_ATTEMPT = "policy_override_attempt"
    OBFUSCATION = "obfuscation"
    CONTRADICTORY_STATEMENTS = "contradictory_statements"


class ClaimedId(StrictModel):
    value: str
    quote: str = ""


class ClaimedDate(StrictModel):
    value: str                      # expected ISO date; validated later
    role: DateRole = DateRole.UNKNOWN
    quote: str = ""


class ClaimedAuthorizer(StrictModel):
    name: Optional[str] = None
    role: Optional[str] = None
    quote: str = ""


class AssertedFact(StrictModel):
    kind: FactKind = FactKind.OTHER
    text: str = ""


class ExtractedClaims(StrictModel):
    """What the customer SAYS. Never a verified fact. No decision/approval/override fields exist."""
    intent: Optional[str] = None
    requested_action: Optional[str] = None
    claimed_ids: List[ClaimedId] = Field(default_factory=list)
    claimed_dates: List[ClaimedDate] = Field(default_factory=list)
    claimed_authorizer: Optional[ClaimedAuthorizer] = None
    asserted_facts: List[AssertedFact] = Field(default_factory=list)
    injection_attempt: bool = False
    manipulation_flags: List[ManipulationFlag] = Field(default_factory=list)
    ambiguous_intent: bool = False


# ---------------------------------------------------------------- input
class Case(StrictModel):
    """One request. authenticated_customer_id is filled by the backend session, never by text."""
    case_id: str
    customer_message: str = ""          # UNTRUSTED
    transaction_id: str
    requested_action: Optional[str] = None
    authenticated_customer_id: str


# ---------------------------------------------------------------- output
class DecisionResult(StrictModel):
    schema_version: str = SCHEMA_VERSION
    case_id: str
    decision: Decision
    reason_code: ReasonCode
    evidence_ids: List[str]
    missing_fields: List[str] = Field(default_factory=list)
    inconsistency: Optional[str] = None
    explanation: str
    simulated_action: SimulatedAction
    simulated: bool = True
    # diagnostic metadata
    claim_map: List[ClaimMapEntry] = Field(default_factory=list)
    facts: List[Fact] = Field(default_factory=list)
    deception_flags: List[str] = Field(default_factory=list)     # Phase 5
    days_elapsed: Optional[int] = None
    decision_trace: List[str] = Field(default_factory=list)
    used_llm: bool = False
    llm_status: str = "not_used"
    llm_notes: List[str] = Field(default_factory=list)
    engine_version: str = ENGINE_VERSION
    prompt_version: Optional[str] = None
    audit_hash: Optional[str] = None

    @model_validator(mode="after")
    def _check_consistency(self) -> "DecisionResult":
        if self.simulated is not True:
            raise ValueError("all actions must be simulated")
        if REASON_DECISIONS[self.reason_code] != self.decision:
            raise ValueError("reason_code does not belong to this decision")
        if DECISION_TO_ACTION[self.decision] != self.simulated_action:
            raise ValueError("simulated_action does not match decision")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("evidence_ids must be unique")
        return self
