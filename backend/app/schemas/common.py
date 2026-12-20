from typing import Literal

from pydantic import BaseModel

# Values the existing frontend understands (see lib/types.ts, lib/new-case.ts).
Decision = Literal["APPROVE", "REJECT", "REQUEST_INFO", "ESCALATE"]
CaseStatus = Literal["APPROVE", "REJECT", "REQUEST_INFO", "ESCALATE", "PENDING"]
VerificationStatus = Literal["verified", "unverified", "contradicted", "not_provided", "error", "supported", "unsupported", "unverifiable", "not_required"]
StageKey = Literal["policy", "transaction", "claim", "exception"]
SourceType = Literal["policy", "transaction", "exception", "customer_claim"]
ClaimStatus = Literal["verified", "unverified", "contradicted", "supported", "unsupported", "unverifiable"]

# Same list as REQUEST_TYPES in the frontend's lib/new-case.ts.
REQUEST_TYPES = ("Refund", "Chargeback", "Warranty", "Goodwill credit", "Other")

# Multipart field names (frontend lib/api/config.ts -> formFields).
FIELD_POLICY = "policyDocuments"
FIELD_TRANSACTION = "transactionRecords"
FIELD_EXCEPTION = "exceptionRegister"
CATEGORY_BY_FIELD = {FIELD_POLICY: "policy", FIELD_TRANSACTION: "transaction", FIELD_EXCEPTION: "exception"}


class ErrorResponse(BaseModel):
    message: str
    code: str
    details: list[dict] | None = None


class AIEngineHealth(BaseModel):
    mode: str
    # ok | mock | unavailable | not_configured | disabled | unknown
    status: str
    message: str


class ComponentStatus(BaseModel):
    status: str
    message: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    message: str
    backend: ComponentStatus
    database: ComponentStatus
    aiEngine: AIEngineHealth
    checkedAt: str
