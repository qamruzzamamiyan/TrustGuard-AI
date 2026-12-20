"""Exact-byte approval of complete source bundles; no web endpoint grants trust."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from app.core.exceptions import ValidationAppError
from expogen_engine.schemas import Policy, Transaction, ExceptionRegister
from expogen_engine.mock_validator import InMemoryValidator

ROOT = Path(__file__).resolve().parents[3]
DEMO_MANIFEST = ROOT / "demo_uploads" / "manifest.json"
OPERATOR_MANIFEST = ROOT / ".local-data" / "approved-bundles.json"
SCHEMAS = {"policy": ("policies", Policy, "POL"),
           "transaction": ("transactions", Transaction, "TXN"),
           "exception": ("registers", ExceptionRegister, "REG")}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON property")
        result[key] = value
    return result


def _parse(doc):
    if doc.extraction_status != "ok":
        raise ValueError("document has no readable text")
    text = (re.sub(r"(?m)^\[Page \d+\]\s*$", "", doc.text)
            if doc.file_type == "pdf" else doc.data.decode("utf-8-sig"))
    if len(text) > 200_000:
        raise ValueError("structured text too long")
    key, model, prefix = SCHEMAS[doc.category]
    body = json.loads(text, object_pairs_hook=_unique_pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("invalid JSON number")))
    if not isinstance(body, dict) or set(body) != {key} or not isinstance(body[key], list) or not body[key]:
        raise ValueError(f"expected a JSON object containing a nonempty {key} array")
    if len(body[key]) > 1000:
        raise ValueError("too many records")
    records = [model.model_validate_json(json.dumps(row), strict=True).model_dump(mode="json") for row in body[key]]
    for record in records:
        if not re.fullmatch(prefix+r"-[A-Za-z0-9_-]{1,80}", record["id"]):
            raise ValueError("invalid source record ID")
        for entry in record.get("entries", []):
            if not re.fullmatch(r"EXC-[A-Za-z0-9_-]{1,80}", entry["id"]):
                raise ValueError("invalid exception record ID")
    return records


def build_validator(documents, transaction_id, customer_id):
    """Decode only an already approved bundle, or validate during local operator approval."""
    grouped = {category: [] for category in SCHEMAS}
    provenance = {}
    for doc in documents:
        try:
            records = _parse(doc)
        except (ValueError, TypeError, KeyError, UnicodeError, RecursionError):
            raise ValidationAppError(f"{doc.original_filename}: invalid structured {doc.category} record. Use the supplied JSON schema/template; prose or OCR is not authoritative.") from None
        grouped[doc.category].extend(records)
        for row in records:
            for item in [row, *row.get("entries", [])]:
                if item["id"] in provenance:
                    raise ValidationAppError("Duplicate evidence ID across source documents.")
                provenance[item["id"]] = doc
    if not grouped["policy"] or not grouped["transaction"]:
        raise ValidationAppError("Policy and transaction documents are required.")
    txids = [row["transaction_id"] for row in grouped["exception"]]
    if len(txids) != len(set(txids)):
        raise ValidationAppError("Multiple registers for one transaction are ambiguous.")
    if transaction_id not in {row["id"] for row in grouped["transaction"]}:
        raise ValidationAppError("Approved transaction is missing from the uploaded bundle.")
    if not customer_id or not transaction_id:
        raise ValidationAppError("Approved case context is incomplete.")
    return InMemoryValidator(grouped["policy"], grouped["transaction"], grouped["exception"]), provenance


def signature(documents):
    return sorted((doc.category, doc.file_type, digest(doc.data)) for doc in documents)


def bundle_signature(bundle):
    return sorted((d["category"], d["fileType"], d["sha256"]) for d in bundle["documents"])


def read_manifest(path):
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["bundles"]


def match_bundle(documents):
    try:
        bundles = read_manifest(DEMO_MANIFEST) + read_manifest(OPERATOR_MANIFEST)
        matches = [b for b in bundles if bundle_signature(b) == signature(documents)]
    except (OSError, ValueError, KeyError, TypeError):
        raise ValidationAppError("Approved source registry is unavailable or invalid; no decision generated.") from None
    if len(matches) != 1:
        raise ValidationAppError("Source bundle is not uniquely approved. Upload every exact file from one approved bundle, or have a local operator review and register the full bundle. No decision generated.")
    return matches[0]


def describe_documents(documents, bundle):
    # Use operator-approved filename, not a name chosen by the submitter.
    approved = {(d["category"], d["fileType"], d["sha256"]):d for d in bundle["documents"]}
    return [{**approved[(doc.category, doc.file_type, digest(doc.data))],
             "sizeBytes": doc.size_bytes, "extractionStatus": doc.extraction_status,
             "verification": "approved_hash_match"} for doc in documents]
