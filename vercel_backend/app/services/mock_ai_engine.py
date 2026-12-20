"""DEMO / MOCK adapter - NOT an AI engine.

Only used when AI_ENGINE_MODE=mock is set explicitly (refused when
APP_ENV=production). It performs NO verification: every stage is reported as
"unverified" and the decision is always ESCALATE for human review. The only
real content is short excerpts copied from the uploaded documents, so the
report format can be demonstrated end to end.
"""
from app.schemas.ai_engine import AIAnalyzeRequest, AIDocument
from app.schemas.common import AIEngineHealth
from app.schemas.report import AnalysisContent

MOCK_LABEL = "[MOCK / DEMO - NOT A REAL AI ANALYSIS]"


def _excerpt(text: str, limit: int = 200) -> str | None:
    text = " ".join(text.split())
    return (text[:limit] + "...") if len(text) > limit else (text or None)


class MockAIEngine:
    mode = "mock"

    async def analyze(self, request: AIAnalyzeRequest) -> AnalysisContent:
        evidence: list[dict] = []
        stage_ids: dict[str, list[str]] = {"policy": [], "transaction": [], "exception": [], "claim": []}

        def add(source_type: str, stage: str, label: str, text: str) -> None:
            evidence_id = f"EVID-{len(evidence) + 1:03d}"
            evidence.append({"id": evidence_id, "sourceType": source_type, "label": label, "excerpt": _excerpt(text)})
            stage_ids[stage].append(evidence_id)

        groups: list[tuple[str, str, list[AIDocument]]] = [
            ("policy", "policy", request.policyDocuments),
            ("transaction", "transaction", request.transactionRecords),
            ("exception", "exception", request.exceptionRegister),
        ]
        for source_type, stage, docs in groups:
            for doc in docs:
                add(source_type, stage, doc.filename, doc.text)
        add("customer_claim", "claim", "Customer message", request.customerMessage)

        def stage(key: str, provided: bool) -> dict:
            if not provided:
                return {"key": key, "status": "not_provided", "summary": "No documents were provided for this stage.", "evidenceIds": []}
            return {
                "key": key,
                "status": "unverified",
                "summary": f"{MOCK_LABEL} No verification was performed.",
                "evidenceIds": stage_ids[key],
            }

        return AnalysisContent.model_validate(
            {
                "decision": "ESCALATE",
                "reasonCode": "MOCK-DEMO",
                "explanation": (
                    f"{MOCK_LABEL} No AI engine was consulted. This placeholder only demonstrates the report "
                    "format and must not be used for any business decision."
                ),
                "confidence": None,
                "evidence": evidence,
                "missingFields": [],
                "inconsistencies": [],
                "verifiedFacts": [],
                "customerClaims": [],
                "humanReview": {"recommended": True, "reason": f"{MOCK_LABEL} A human must review this case."},
                "stages": [
                    stage("policy", bool(request.policyDocuments)),
                    stage("transaction", bool(request.transactionRecords)),
                    stage("claim", True),
                    stage("exception", bool(request.exceptionRegister)),
                ],
            }
        )

    async def health(self) -> AIEngineHealth:
        return AIEngineHealth(
            mode=self.mode, status="mock", message="MOCK adapter active: results are DEMO output, not real AI analysis."
        )
