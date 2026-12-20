from fastapi import APIRouter, Depends
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import DatabaseError
from app.database import get_db
from app.schemas.report import ReportResponse
from app.services import report_service

router = APIRouter(prefix="/api/cases", tags=["reports"])


@router.get("/{case_id}/report", response_model=ReportResponse, response_model_exclude_none=True)
def get_case_report(case_id: str, db: Session = Depends(get_db)):
    """The saved report for one case (404 for unknown IDs)."""
    try:
        return report_service.get_report_response(db, case_id)
    except SQLAlchemyError:
        raise DatabaseError("The report could not be read from the database.") from None
