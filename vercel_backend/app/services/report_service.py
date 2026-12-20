"""Building the AI request, checking the AI result, saving and serialising reports."""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.core.exceptions import AIEngineBadResponseError, CaseNotFoundError, ReportNotFoundError
from app.models import Case, Evidence, Report
from app.schemas.ai_engine import AIAnalyzeRequest, AIDocument
from app.schemas.report import AnalysisContent, EvidenceItem, ReportResponse, VerificationStage
from app.services.document_service import ProcessedDocument
from app.utils.timeutil import to_iso, utcnow


def build_ai_request(case_id: str, customer_name: str, request_type: str, customer_message: str,
                     documents: list[ProcessedDocument], settings: Settings) -> AIAnalyzeRequest:
    def convert(category: str) -> list[AIDocument]:
        items: list[AIDocument] = []
        for index, doc in enumerate((d for d in documents if d.category == category), start=1):
            limit = settings.max_text_chars_per_document
            items.append(
                AIDocument(
                    documentId=f"{category.upper()[:3]}-{index}",
                    filename=doc.original_filename,
                    fileType=doc.file_type,
                    extractionStatus=doc.extraction_status,
                    truncated=len(doc.text) > limit,
                    text=doc.text[:limit],
                )
            )
        return items

    return AIAnalyzeRequest(
        caseId=case_id,
        customerName=customer_name if settings.ai_engine_send_customer_name else None,
        requestType=request_type,
        customerMessage=customer_message,
        policyDocuments=convert("policy"),
        transactionRecords=convert("transaction"),
        exceptionRegister=convert("exception"),
    )


def check_ai_result(content: AnalysisContent, documents: list[ProcessedDocument], settings: Settings) -> AnalysisContent:
    """Extra consistency checks the AI schema alone cannot express.

    Raises AIEngineBadResponseError (HTTP 502) rather than saving a report that
    contradicts what the backend knows about the submission.
    """
    problems: list[str] = []
    if settings.ai_engine_strict_evidence_refs:
        problems += content.dangling_references()

    provided = {c: any(d.category == c for d in documents) for c in ("policy", "transaction", "exception")}
    for stage in content.stages:
        if stage.key == "claim":
            continue
        if provided[stage.key] and stage.status == "not_provided":
            problems.append(f"stage '{stage.key}' is 'not_provided' although documents were submitted")
        if not provided[stage.key] and stage.status != "not_provided":
            problems.append(f"stage '{stage.key}' is '{stage.status}' although no documents were submitted")
    if problems:
        raise AIEngineBadResponseError("The AI engine result is inconsistent with the submission: " + "; ".join(problems[:5]))

    # The backend knows for certain whether an exception register was uploaded,
    # so it can fill in a missing "exception" stage as not_provided (a fact, not analysis).
    if not provided["exception"] and not any(s.key == "exception" for s in content.stages):
        content.stages.append(
            VerificationStage(key="exception", status="not_provided", summary="No exception register provided.", evidenceIds=[])
        )
    return content


def save_report(db: Session, case: Case, content: AnalysisContent, engine_mode: str, diagnostics: dict | None = None) -> Report:
    """Add the report (and its evidence rows) to the session. The caller commits."""
    report = Report(
        decision=content.decision,
        reason_code=content.reasonCode,
        explanation=content.explanation,
        confidence=content.confidence,
        missing_fields=list(content.missingFields),
        inconsistencies=[i.model_dump(exclude_none=True) for i in content.inconsistencies],
        verified_facts=[f.model_dump(exclude_none=True) for f in content.verifiedFacts],
        customer_claims=[c.model_dump(exclude_none=True) for c in content.customerClaims],
        human_review=content.humanReview.model_dump(exclude_none=True),
        stages=[s.model_dump() for s in content.stages],
        engine_mode=engine_mode,
        diagnostics=diagnostics,
        analyzed_at=utcnow(),
        evidence=[
            Evidence(evidence_id=e.id, source_type=e.sourceType, label=e.label, excerpt=e.excerpt, position=i)
            for i, e in enumerate(content.evidence)
        ],
    )
    case.report = report
    case.status = content.decision
    db.add(report)
    return report


def to_response(case: Case, report: Report) -> ReportResponse:
    return ReportResponse(
        caseId=case.case_id,
        customerName=case.customer_name,
        requestType=case.request_type,
        decision=report.decision,
        reasonCode=report.reason_code,
        explanation=report.explanation,
        confidence=report.confidence,
        evidence=[
            EvidenceItem(id=e.evidence_id, sourceType=e.source_type, label=e.label, excerpt=e.excerpt)
            for e in report.evidence
        ],
        missingFields=report.missing_fields or [],
        inconsistencies=report.inconsistencies or [],
        verifiedFacts=report.verified_facts or [],
        customerClaims=report.customer_claims or [],
        humanReview=report.human_review or {"recommended": True},
        stages=report.stages or [],
        analyzedAt=to_iso(report.analyzed_at),
        **(report.diagnostics or {}),
    )


def get_report_response(db: Session, case_id: str) -> ReportResponse:
    case = db.scalar(
        select(Case).where(Case.case_id == case_id).options(selectinload(Case.report).selectinload(Report.evidence))
    )
    if case is None:
        raise CaseNotFoundError(f"No case with ID '{case_id}' was found.")
    if case.report is None:
        raise ReportNotFoundError(f"Case '{case_id}' has no analysis report yet (its analysis has not completed).")
    return to_response(case, case.report)
