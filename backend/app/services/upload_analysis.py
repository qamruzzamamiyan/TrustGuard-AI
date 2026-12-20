"""Operator-approved uploaded source bundles -> engine -> persistent report."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import ConflictError, DatabaseError, ValidationAppError, AIEngineBadResponseError
from app.models import Case, Document
from app.schemas.report import AnalysisContent
from app.services import case_service, document_service, report_service, approved_documents as trusted
from app.services.expogen_projection import project
from app.services.expogen_service import FIXTURES, DIAGNOSTIC_KEYS
from expogen_engine import evaluate
from expogen_engine.schemas import Case as EngineCase
from expogen_engine.gemini_client import GeminiClient, selected_provider, gemini_model


async def analyze_upload(db, settings, *, case_id, customer_name, request_type, customer_message, uploads_by_field):
    fields, errors = case_service.validate_fields(case_id, customer_name, request_type, customer_message)
    documents, file_errors = await document_service.process_uploads(uploads_by_field, settings)
    errors += file_errors
    if errors:
        raise ValidationAppError(errors[0]["message"], details=errors)
    if fields.request_type != "Refund":
        raise ValidationAppError("The approved-upload engine currently supports refunds only.")
    if sum(d.size_bytes for d in documents) > settings.max_request_bytes:
        raise ValidationAppError("Combined uploads exceed the request size limit.")
    bundle = trusted.match_bundle(documents)
    validator, provenance = trusted.build_validator(documents, bundle["transactionId"], bundle["customerId"])
    return await run_in_threadpool(_evaluate_and_save, db, settings, fields, documents, bundle, validator, provenance)


def _evaluate_and_save(db, settings, fields, documents, bundle, validator, provenance):
    cid = fields.case_id
    if cid in FIXTURES or db.scalar(select(Case).where(Case.case_id == cid)):
        raise ConflictError("Case ID already exists. Generate a new case ID.")
    engine_case = EngineCase(case_id=cid, customer_message=fields.customer_message,
                             transaction_id=bundle["transactionId"], authenticated_customer_id=bundle["customerId"],
                             requested_action="refund")
    use_gemini = selected_provider() == "gemini"
    raw = evaluate(engine_case, validator, llm_client=GeminiClient() if use_gemini else None)
    mapped = project(engine_case, raw, fields.customer_name, None)
    docs = trusted.describe_documents(documents, bundle)
    file_names = {(d["category"], d["sha256"]):d["filename"] for d in docs}
    for evidence in mapped["evidence"]:
        doc = provenance[evidence["id"]]
        evidence["label"] = file_names[(doc.category, trusted.digest(doc.data))]
    mapped.update(decision=mapped["decision"].upper(), mode="local_upload",
                  llmProvider="gemini" if use_gemini else "none",
                  llmModel=gemini_model() if use_gemini else None,
                  bundleId=bundle["id"], sourceDocuments=docs)
    content = AnalysisContent.model_validate(mapped)
    if content.dangling_references():
        raise AIEngineBadResponseError("Result cites unknown evidence.")
    diagnostic = {k:mapped[k] for k in DIAGNOSTIC_KEYS}
    diagnostic.update(bundleId=bundle["id"], sourceDocuments=docs)
    stored = []
    try:
        stored = document_service.store_files(documents, settings)
        case = Case(case_id=cid, customer_name=fields.customer_name, request_type="Refund",
                    customer_message=fields.customer_message, status="PENDING")
        case.documents = [Document(original_filename=doc.original_filename, stored_filename=name,
                                category=doc.category, file_type=doc.file_type, mime_type=doc.mime_type,
                                size_bytes=doc.size_bytes, extraction_status=doc.extraction_status,
                                extracted_text=doc.text) for doc,name in zip(documents,stored)]
        db.add(case)
        report = report_service.save_report(db, case, content, engine_mode="local_upload", diagnostics=diagnostic)
        db.commit()
    except IntegrityError:
        db.rollback()
        document_service.delete_files(stored, settings)
        raise ConflictError("Case ID already exists.") from None
    except (SQLAlchemyError, OSError):
        db.rollback()
        document_service.delete_files(stored, settings)
        raise DatabaseError() from None
    return report_service.to_response(case, report)
