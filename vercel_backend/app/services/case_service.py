"""Case lifecycle: validate -> store -> ask the AI engine -> save the report."""
import logging
import re
import secrets
import string
from dataclasses import dataclass

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.core.exceptions import ConflictError, DatabaseError, ValidationAppError
from app.models import Case, Document
from app.schemas.case import CaseListResponse, CaseSummary
from app.schemas.common import REQUEST_TYPES
from app.schemas.report import ReportResponse
from app.services import document_service, report_service
from app.services.ai_engine_client import AIEngine
from app.utils.timeutil import to_iso, utcnow

logger = logging.getLogger("trustguard.cases")

# Same rules as the frontend's lib/new-case.ts.
CASE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{3,32}$")
MESSAGE_MIN, MESSAGE_MAX, NAME_MIN, NAME_MAX = 20, 5000, 2, 120


@dataclass
class CaseFields:
    case_id: str
    customer_name: str
    request_type: str
    customer_message: str


def generate_case_id() -> str:
    suffix = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(4))
    return f"TG-{utcnow().strftime('%y%m%d')}-{suffix}"


def validate_fields(case_id: str | None, customer_name: str | None, request_type: str | None,
                    customer_message: str | None) -> tuple[CaseFields | None, list[dict]]:
    errors: list[dict] = []

    cid = (case_id or "").strip()
    if cid and not CASE_ID_PATTERN.match(cid):
        errors.append({"field": "caseId", "message": "Use 3-32 letters, numbers, dashes or underscores, or leave empty to auto-generate."})

    name = (customer_name or "").strip()
    if len(name) < NAME_MIN:
        errors.append({"field": "customerName", "message": "Enter the customer's full name."})
    elif len(name) > NAME_MAX:
        errors.append({"field": "customerName", "message": f"Name must be under {NAME_MAX} characters."})

    rtype = (request_type or "").strip()
    if not rtype:
        errors.append({"field": "requestType", "message": "Select the type of request."})
    elif rtype not in REQUEST_TYPES:
        errors.append({"field": "requestType", "message": f"Request type must be one of: {', '.join(REQUEST_TYPES)}."})

    message = customer_message or ""
    if len(message.strip()) < MESSAGE_MIN:
        errors.append({"field": "customerMessage", "message": f"Paste the full customer message (at least {MESSAGE_MIN} characters)."})
    elif len(message) > MESSAGE_MAX:
        errors.append({"field": "customerMessage", "message": f"Maximum {MESSAGE_MAX:,} characters."})

    if errors:
        return None, errors
    return CaseFields(cid or generate_case_id(), name, rtype, message), []


async def analyze_case(
    db: Session,
    settings: Settings,
    ai_engine: AIEngine,
    *,
    case_id: str | None,
    customer_name: str | None,
    request_type: str | None,
    customer_message: str | None,
    uploads_by_field: dict[str, list[UploadFile]],
) -> ReportResponse:
    # 1-3. Validate the form fields and every uploaded file (nothing is saved yet).
    fields, errors = validate_fields(case_id, customer_name, request_type, customer_message)
    documents, file_errors = await document_service.process_uploads(uploads_by_field, settings)
    errors += file_errors
    if errors:
        summary = errors[0]["message"] if len(errors) == 1 else f"{errors[0]['message']} (+{len(errors) - 1} more issue(s))"
        raise ValidationAppError(summary, details=errors)
    assert fields is not None

    # A retry of a case whose earlier analysis failed is allowed; a finished case is not.
    existing = db.scalar(select(Case).where(Case.case_id == fields.case_id).options(selectinload(Case.documents), selectinload(Case.report)))
    if existing is not None and existing.report is not None:
        raise ConflictError(f"Case '{fields.case_id}' has already been analyzed. Use a different case ID.")

    # 4. Store the case and document metadata (status PENDING until the AI answers).
    stored_names: list[str] = []
    old_names: list[str] = []
    try:
        stored_names = document_service.store_files(documents, settings)
        case = existing or Case(case_id=fields.case_id, customer_name="", request_type="", customer_message="")
        old_names = [d.stored_filename for d in case.documents]
        case.customer_name = fields.customer_name
        case.request_type = fields.request_type
        case.customer_message = fields.customer_message
        case.status = "PENDING"
        case.documents = [
            Document(
                original_filename=doc.original_filename,
                stored_filename=stored,
                category=doc.category,
                file_type=doc.file_type,
                mime_type=doc.mime_type,
                size_bytes=doc.size_bytes,
                extraction_status=doc.extraction_status,
                extracted_text=doc.text,
            )
            for doc, stored in zip(documents, stored_names)
        ]
        db.add(case)
        db.commit()
    except IntegrityError:
        db.rollback()
        document_service.delete_files(stored_names, settings)
        raise ConflictError(f"Case '{fields.case_id}' already exists. Use a different case ID.") from None
    except (SQLAlchemyError, OSError) as exc:
        db.rollback()
        document_service.delete_files(stored_names, settings)
        logger.error("Could not store case %s (%s)", fields.case_id, type(exc).__name__)
        raise DatabaseError() from None
    document_service.delete_files(old_names, settings)
    logger.info("Case %s stored with %d document(s); calling AI engine (%s)", fields.case_id, len(documents), ai_engine.mode)

    # 5-6. Ask the AI engine and validate its answer. Errors (503/504/502) leave
    # the case PENDING so the same submission can be retried.
    request = report_service.build_ai_request(
        fields.case_id, fields.customer_name, fields.request_type, fields.customer_message, documents, settings
    )
    content = await ai_engine.analyze(request)
    content = report_service.check_ai_result(content, documents, settings)

    # 7. Save the report.
    try:
        report = report_service.save_report(db, case, content, engine_mode=ai_engine.mode)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Could not save report for %s (%s)", fields.case_id, type(exc).__name__)
        raise DatabaseError() from None
    logger.info("Case %s analyzed: decision=%s", fields.case_id, content.decision)
    return report_service.to_response(case, report)


def list_cases(db: Session, limit: int, offset: int) -> CaseListResponse:
    try:
        total = db.scalar(select(func.count()).select_from(Case)) or 0
        rows = db.scalars(
            select(Case).options(selectinload(Case.report)).order_by(Case.created_at.desc(), Case.id.desc()).limit(limit).offset(offset)
        ).all()
    except SQLAlchemyError:
        raise DatabaseError("The case list could not be read from the database.") from None
    cases = [
        CaseSummary(
            id=c.case_id,
            customerName=c.customer_name,
            requestType=c.request_type,
            status=c.status,
            date=to_iso(c.report.analyzed_at if c.report else c.created_at),
            reasonCode=c.report.reason_code if c.report else None,
        )
        for c in rows
    ]
    return CaseListResponse(cases=cases, total=total, limit=limit, offset=offset)
