from pydantic import BaseModel

from app.schemas.common import CaseStatus


class CaseSummary(BaseModel):
    id: str
    customerName: str
    requestType: str
    status: CaseStatus
    date: str
    reasonCode: str | None = None


class CaseListResponse(BaseModel):
    cases: list[CaseSummary]
    # Pagination info. The frontend ignores these; it only reads "cases".
    total: int
    limit: int
    offset: int
