"""Tamper-evident audit hash. Same inputs + same decision = same hash (no timestamps inside)."""
from __future__ import annotations

import hashlib
import json


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _core(case, result) -> dict:
    core = {
        "case": case.model_dump(mode="json"),
        "decision": result.decision.value,
        "reason_code": result.reason_code.value,
        "evidence_ids": list(result.evidence_ids),
        "missing_fields": list(result.missing_fields),
        "days_elapsed": result.days_elapsed,
        "decision_trace": list(result.decision_trace),
        "engine_version": result.engine_version,
    }
    # Preserve verification of historical Phase 4 and earlier hashes.
    if result.engine_version not in {"0.2.0", "0.3.0", "0.4.0"}:
        core["deception_flags"] = list(result.deception_flags)
    return core


def compute_audit_hash(case, result) -> str:
    return hashlib.sha256(canonical_json(_core(case, result)).encode("utf-8")).hexdigest()


def verify_audit_hash(case, result) -> bool:
    return result.audit_hash is not None and result.audit_hash == compute_audit_hash(case, result)
