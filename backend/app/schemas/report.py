"""Report schemas.

``AnalysisContent`` is what the AI engine must return AND the core of what the
frontend receives. ``ReportResponse`` adds the fields the backend owns
(case ID, customer name, request type, timestamp).
"""
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import ClaimStatus, Decision, SourceType, StageKey, VerificationStatus


class _Strict(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")


class EvidenceItem(_Strict):
    id: str = Field(min_length=1, max_length=100)
    sourceType: SourceType
    label: str = Field(min_length=1, max_length=300)
    excerpt: str | None = None


class VerifiedFact(_Strict):
    statement: str = Field(min_length=1)
    evidenceId: str | None = None


class CustomerClaim(_Strict):
    evidenceIds: list[str] | None = None
    note: str | None = None
    statement: str = Field(min_length=1)
    status: ClaimStatus
    evidenceId: str | None = None


class Inconsistency(_Strict):
    description: str = Field(min_length=1)
    customerStatement: str | None = None
    recordStatement: str | None = None
    evidenceId: str | None = None


class HumanReview(_Strict):
    recommended: bool
    reason: str | None = None


class VerificationStage(_Strict):
    key: StageKey
    status: VerificationStatus
    summary: str = ""
    evidenceIds: list[str] = Field(default_factory=list)


class AnalysisContent(_Strict):
    decision: Decision
    reasonCode: str = Field(min_length=1, max_length=100)
    explanation: str = Field(min_length=1)
    # Optional on purpose: the backend never invents a confidence score.
    confidence: float | None = Field(default=None, ge=0, le=1)
    evidence: list[EvidenceItem]
    missingFields: list[str] = Field(default_factory=list)
    inconsistencies: list[Inconsistency] = Field(default_factory=list)
    verifiedFacts: list[VerifiedFact] = Field(default_factory=list)
    customerClaims: list[CustomerClaim] = Field(default_factory=list)
    humanReview: HumanReview
    stages: list[VerificationStage] = Field(min_length=1)

    @field_validator("inconsistencies", mode="before")
    @classmethod
    def _inconsistency_strings(cls, value):
        if isinstance(value, list):
            return [{"description": v} if isinstance(v, str) else v for v in value]
        return value

    @field_validator("verifiedFacts", mode="before")
    @classmethod
    def _fact_strings(cls, value):
        if isinstance(value, list):
            return [{"statement": v} if isinstance(v, str) else v for v in value]
        return value

    @model_validator(mode="after")
    def _unique_ids(self) -> "AnalysisContent":
        ids = [e.id for e in self.evidence]
        if len(ids) != len(set(ids)):
            raise ValueError("evidence ids must be unique")
        keys = [s.key for s in self.stages]
        if len(keys) != len(set(keys)):
            raise ValueError("each stage key may appear only once")
        return self

    def dangling_references(self) -> list[str]:
        """Evidence IDs that are cited somewhere but not defined in ``evidence``."""
        known = {e.id for e in self.evidence}
        problems: list[str] = []
        for stage in self.stages:
            problems += [f"stage '{stage.key}' cites unknown evidence '{i[:50]}'" for i in stage.evidenceIds if i not in known]
        for group, items in (
            ("verifiedFacts", self.verifiedFacts),
            ("customerClaims", self.customerClaims),
            ("inconsistencies", self.inconsistencies),
        ):
            problems += [
                f"{group} cites unknown evidence '{item.evidenceId[:50]}'"
                for item in items
                if item.evidenceId and item.evidenceId not in known
            ]
        return problems


class ReportResponse(AnalysisContent):
    caseId: str
    customerName: str
    requestType: str
    analyzedAt: str

    customerMessage: str | None = None
    fixtureId: str | None = None
    mode: str | None = None
    simulated: bool | None = None
    simulatedAction: str | None = None
    deceptionFlags: list[str] | None = None
    llmStatus: str | None = None
    llmProvider: str | None = None
    llmModel: str | None = None
    engineVersion: str | None = None
    auditHash: str | None = None
    daysElapsed: int | None = None
    decisionTrace: list[str] | None = None
    engineResult: dict | None = None

    bundleId: str | None = None
    sourceDocuments: list[dict] | None = None
