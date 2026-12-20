"""Local mock of the trusted backend. Reads data/*.json and config/policies.yaml.

InMemoryValidator is handy for tests (build records in code); MockValidator loads the files.
Both are read-only. Trust is implied by the fact that records come from here, never from a case.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from .policy_analyzer import load_raw_policies
from .schemas import Case
from .validator_interface import LookupResult, LookupStatus

PACKAGE_DIR = Path(__file__).resolve().parent


class InMemoryValidator:
    def __init__(self, policies: List[dict], transactions: List[dict], registers: List[dict],
                 register_failures: Optional[Dict[str, LookupStatus]] = None,
                 policy_failure: Optional[LookupStatus] = None):
        self._policies = policies
        self._txns = {t["id"]: t for t in transactions if isinstance(t, dict) and "id" in t}
        self._regs = {r["transaction_id"]: r for r in registers}
        self._register_failures = register_failures or {}
        self._policy_failure = policy_failure

    def get_policies(self, action: str) -> LookupResult:
        if self._policy_failure is not None:
            return LookupResult(status=self._policy_failure)
        found = [p for p in self._policies if p.get("action") == action]
        return LookupResult(status=LookupStatus.FOUND if found else LookupStatus.NOT_FOUND,
                            records=found)

    def get_transaction(self, transaction_id: str) -> LookupResult:
        rec = self._txns.get(transaction_id)
        if rec is None:
            return LookupResult(status=LookupStatus.NOT_FOUND)
        return LookupResult(status=LookupStatus.FOUND, records=[rec])

    def get_exception_register(self, transaction_id: str) -> LookupResult:
        failure = self._register_failures.get(transaction_id)
        if failure is not None:
            return LookupResult(status=failure)
        rec = self._regs.get(transaction_id)
        if rec is None:
            return LookupResult(status=LookupStatus.NOT_FOUND)
        return LookupResult(status=LookupStatus.FOUND, records=[rec])


class MockValidator(InMemoryValidator):
    def __init__(self, base_dir: Optional[Path] = None, **kwargs):
        base = Path(base_dir) if base_dir else PACKAGE_DIR
        policies = load_raw_policies(base / "config" / "policies.yaml")
        txns = json.loads((base / "data" / "transactions.json").read_text(encoding="utf-8"))["transactions"]
        regs = json.loads((base / "data" / "exceptions.json").read_text(encoding="utf-8"))["registers"]
        super().__init__(policies, txns, regs, **kwargs)


def load_sample_cases(path: Optional[Path] = None):
    """Returns a list of (Case, sample_dict). sample_dict keeps the gold labels for tests."""
    path = Path(path) if path else PACKAGE_DIR / "examples" / "sample_cases.json"
    samples = json.loads(path.read_text(encoding="utf-8"))["cases"]
    out = []
    for s in samples:
        case = Case(case_id=s["case_id"], customer_message=s["customer_message"],
                    transaction_id=s["transaction_id"], requested_action=s["requested_action"],
                    authenticated_customer_id=s["authenticated_customer_id"])
        out.append((case, s))
    return out
