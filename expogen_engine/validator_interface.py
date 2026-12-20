"""Read-only interface to trusted records. The real backend validator implements this later.

The engine NEVER writes through this interface. A failed lookup is reported with an explicit
status so it can never be mistaken for 'confirmed absence'.
"""
from __future__ import annotations

from enum import Enum
from typing import List, Protocol

from pydantic import BaseModel, ConfigDict, Field


class LookupStatus(str, Enum):
    FOUND = "found"
    NOT_FOUND = "not_found"
    UNAVAILABLE = "unavailable"
    ERROR = "error"


class LookupResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: LookupStatus
    records: List[dict] = Field(default_factory=list)


class TrustedValidator(Protocol):
    def get_policies(self, action: str) -> LookupResult: ...
    def get_transaction(self, transaction_id: str) -> LookupResult: ...
    def get_exception_register(self, transaction_id: str) -> LookupResult: ...
