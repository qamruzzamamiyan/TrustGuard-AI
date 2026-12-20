"""The PROPOSED request sent to the AI engine (see README -> AI integration contract)."""
from typing import Literal

from pydantic import BaseModel


class AIDocument(BaseModel):
    documentId: str
    filename: str
    fileType: Literal["pdf", "txt", "json"]
    # "ok" = text extracted; "ocr_required" = scanned PDF, no text available.
    extractionStatus: Literal["ok", "ocr_required"]
    truncated: bool = False
    text: str


class AIAnalyzeRequest(BaseModel):
    caseId: str
    customerName: str | None = None  # only sent when AI_ENGINE_SEND_CUSTOMER_NAME=true
    requestType: str
    customerMessage: str
    policyDocuments: list[AIDocument]
    transactionRecords: list[AIDocument]
    exceptionRegister: list[AIDocument] = []
