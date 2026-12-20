"""Fixture-only protocol, distinct from Aditya's multipart API."""
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.orm import Session
from app.core.exceptions import NotFoundError
from app.database import get_db
from app.schemas.report import ReportResponse

router = APIRouter(prefix="/api", tags=["fictional demo"])

class FixtureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    caseId: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9_-]{3,32}$")]
    fixtureId: Annotated[str, StringConstraints(min_length=1,max_length=32)]
    customerName: Annotated[str, StringConstraints(strip_whitespace=True,min_length=2,max_length=120)]
    customerMessage: Annotated[str, StringConstraints(min_length=20,max_length=5000)]
    requestType: Literal["Refund"] = "Refund"

def _require_fixture(request):
    if request.app.state.settings.ai_engine_mode != "local_fixture":
        raise NotFoundError("Fictional fixtures are disabled.")

@router.get("/fixtures")
def fixtures(request: Request):
    _require_fixture(request)
    from app.services.expogen_service import list_fixtures
    return list_fixtures()

@router.post("/cases/analyze-fixture", response_model=ReportResponse, response_model_exclude_none=True)
def analyze(request: Request, draft: FixtureRequest, db: Session = Depends(get_db)):
    _require_fixture(request)
    from app.services.expogen_service import analyze_fixture
    if len(draft.customerMessage.strip()) < 20:
        from app.core.exceptions import ValidationAppError
        raise ValidationAppError("Enter at least 20 characters of customer message.")
    return analyze_fixture(db, draft)
