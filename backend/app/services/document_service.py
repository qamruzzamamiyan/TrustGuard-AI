"""Reading, validating, extracting and storing uploaded documents."""
import logging
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from app.config import Settings
from app.schemas.common import CATEGORY_BY_FIELD
from app.utils.document_extraction import extract_text
from app.utils.file_validation import FileProblem, safe_display_name, validate_file

logger = logging.getLogger("trustguard.documents")

_REQUIRED_MESSAGES = {
    "policyDocuments": "Upload at least one official policy document.",
    "transactionRecords": "Upload at least one verified transaction record.",
}


@dataclass
class ProcessedDocument:
    field: str
    category: str
    original_filename: str
    file_type: str
    mime_type: str | None
    size_bytes: int
    extraction_status: str
    text: str
    data: bytes


async def process_uploads(
    uploads_by_field: dict[str, list[UploadFile]], settings: Settings
) -> tuple[list[ProcessedDocument], list[dict]]:
    """Validate and extract every upload. Returns (documents, field errors).

    Nothing is written to disk here, so a rejected submission leaves no files behind.
    """
    documents: list[ProcessedDocument] = []
    errors: list[dict] = []

    for field, uploads in uploads_by_field.items():
        # Browsers send an empty part when no file was chosen; ignore those.
        real = [u for u in uploads if u.filename]
        if len(real) > settings.max_files_per_field:
            errors.append({"field": field, "message": f"Maximum {settings.max_files_per_field} files per field."})
            continue

        field_docs: list[ProcessedDocument] = []
        for upload in real:
            name = safe_display_name(upload.filename)
            # Read one byte past the limit so oversized files are detected cheaply.
            data = await upload.read(settings.max_file_bytes + 1)
            try:
                checked = validate_file(upload.filename, upload.content_type, data, settings.max_file_bytes)
                result = extract_text(checked.file_type, data)
            except FileProblem as problem:
                errors.append({"field": field, "message": f"{name} {problem}"})
                continue
            field_docs.append(
                ProcessedDocument(
                    field=field,
                    category=CATEGORY_BY_FIELD[field],
                    original_filename=name,
                    file_type=checked.file_type,
                    mime_type=checked.mime_type,
                    size_bytes=len(data),
                    extraction_status=result.status,
                    text=result.text,
                    data=data,
                )
            )

        if not real and field in _REQUIRED_MESSAGES:
            errors.append({"field": field, "message": _REQUIRED_MESSAGES[field]})
        elif field_docs and field in _REQUIRED_MESSAGES and all(d.extraction_status != "ok" for d in field_docs):
            names = ", ".join(d.original_filename for d in field_docs)
            errors.append(
                {
                    "field": field,
                    "message": (
                        f"No text could be extracted from: {names}. These look like scanned PDFs; "
                        "OCR is required and is not enabled in this backend. Upload a text-based PDF, TXT or JSON file."
                    ),
                }
            )
        documents.extend(field_docs)

    return documents, errors


def _resolved_root(settings: Settings) -> Path:
    root = settings.upload_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def store_files(documents: list[ProcessedDocument], settings: Settings) -> list[str]:
    """Write files under random names and return those names (index-aligned).

    The client's filename is never used on disk, which rules out path traversal.
    """
    root = _resolved_root(settings)
    stored: list[str] = []
    try:
        for doc in documents:
            name = f"{uuid.uuid4().hex}.{doc.file_type}"
            path = root / name
            if path.resolve().parent != root:  # defensive; cannot happen with generated names
                raise OSError("unsafe storage path")
            with open(path, "xb") as handle:
                handle.write(doc.data)
            stored.append(name)
    except OSError:
        delete_files(stored, settings)
        raise
    return stored


def delete_files(stored_names: list[str], settings: Settings) -> None:
    root = _resolved_root(settings)
    for name in stored_names:
        path = (root / name).resolve()
        if path.parent != root:
            continue
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not delete stored file %s", name)
