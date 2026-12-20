from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy.orm import Session

from app.core.exceptions import PayloadTooLargeError, ValidationAppError
from app.database import get_db
from app.schemas.case import CaseListResponse
from app.schemas.common import FIELD_EXCEPTION, FIELD_POLICY, FIELD_TRANSACTION
from app.schemas.report import ReportResponse
from app.services import case_service

router = APIRouter(prefix="/api/cases", tags=["cases"])


# The parameter names below are the exact multipart field names the frontend sends.
@router.post("/analyze", response_model=ReportResponse, response_model_exclude_none=True)
async def analyze_case(
    request: Request,
    caseId: str | None = Form(None, description="Optional; generated if empty."),
    customerName: str | None = Form(None),
    requestType: str | None = Form(None),
    customerMessage: str | None = Form(None),
    policyDocuments: list[UploadFile] | None = File(None),
    transactionRecords: list[UploadFile] | None = File(None),
    exceptionRegister: list[UploadFile] | None = File(None),
    db: Session = Depends(get_db),
):
    """Validate a case, store it, run the AI analysis and return the report."""
    settings = request.app.state.settings
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > settings.max_request_bytes:
        raise PayloadTooLargeError(f"The request exceeds the {settings.max_request_bytes // (1024 * 1024)} MB limit.")

    if settings.ai_engine_mode == "local_fixture":
        from app.services.upload_analysis import analyze_upload
        return await analyze_upload(db, settings, case_id=caseId, customer_name=customerName,
                                    request_type=requestType, customer_message=customerMessage,
                                    uploads_by_field={FIELD_POLICY: policyDocuments or [],
                                                      FIELD_TRANSACTION: transactionRecords or [],
                                                      FIELD_EXCEPTION: exceptionRegister or []})
    return await case_service.analyze_case(
        db,
        settings,
        request.app.state.ai_engine,
        case_id=caseId,
        customer_name=customerName,
        request_type=requestType,
        customer_message=customerMessage,
        uploads_by_field={
            FIELD_POLICY: policyDocuments or [],
            FIELD_TRANSACTION: transactionRecords or [],
            FIELD_EXCEPTION: exceptionRegister or [],
        },
    )


@router.get("", response_model=CaseListResponse)
def list_cases(
    limit: int = Query(500, ge=1, le=1000, description="Page size (the frontend loads one big page)."),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """All cases, newest first."""
    return case_service.list_cases(db, limit, offset)
