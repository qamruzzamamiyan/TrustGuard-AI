"""Turn validated uploads into plain text for the AI engine."""
import json
from dataclasses import dataclass

import pymupdf

from app.utils.file_validation import FileProblem


@dataclass(frozen=True)
class ExtractionResult:
    status: str  # "ok" | "ocr_required"
    text: str


def extract_text(file_type: str, data: bytes) -> ExtractionResult:
    if file_type == "pdf":
        return _extract_pdf(data)
    if file_type == "json":
        return _extract_json(data)
    return _extract_txt(data)


def _extract_pdf(data: bytes) -> ExtractionResult:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        raise FileProblem("could not be opened as a PDF (it may be corrupt).") from None
    try:
        if doc.needs_pass:
            raise FileProblem("is password-protected; upload an unlocked copy.")
        pages: list[str] = []
        for number, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            if text:
                # Page markers let evidence excerpts be traced back to a page.
                pages.append(f"[Page {number}]\n{text}")
    except FileProblem:
        raise
    except Exception:
        raise FileProblem("could not be read as a PDF (it may be corrupt).") from None
    finally:
        doc.close()

    if not pages:
        # Pages exist but carry no text layer: most likely a scan.
        return ExtractionResult(status="ocr_required", text="")
    return ExtractionResult(status="ok", text="\n\n".join(pages))


def _extract_json(data: bytes) -> ExtractionResult:
    try:
        parsed = json.loads(data.decode("utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise FileProblem(f"is not valid JSON (line {exc.lineno}, column {exc.colno}).") from None
    return ExtractionResult(status="ok", text=json.dumps(parsed, indent=2, ensure_ascii=False))


def _extract_txt(data: bytes) -> ExtractionResult:
    text = data.decode("utf-8-sig").strip()
    if not text:
        raise FileProblem("contains no text.")
    return ExtractionResult(status="ok", text=text)
