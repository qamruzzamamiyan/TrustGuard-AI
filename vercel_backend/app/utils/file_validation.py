"""Upload validation. Never trust the client: check extension, MIME type AND content."""
import re
from dataclasses import dataclass

# extension -> (file type, MIME types we accept for it)
_ALLOWED: dict[str, tuple[str, set[str]]] = {
    ".pdf": ("pdf", {"application/pdf"}),
    ".txt": ("txt", {"text/plain"}),
    # Some Windows setups label .json files as text/plain.
    ".json": ("json", {"application/json", "text/json", "text/plain"}),
}
# Browsers sometimes send no useful type; the content check below still applies.
_NEUTRAL_MIME = {"", "application/octet-stream"}

ALLOWED_EXTENSIONS = tuple(_ALLOWED)


class FileProblem(Exception):
    """A file cannot be accepted. The message is safe to show to the user."""


@dataclass(frozen=True)
class ValidatedFile:
    file_type: str  # pdf | txt | json
    mime_type: str | None


def safe_display_name(filename: str | None) -> str:
    """A cleaned-up version of the client's filename, for display/metadata ONLY.

    It is never used to build a path on disk (see document_service).
    """
    name = (filename or "").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return name[:255] or "unnamed"


def _extension(name: str) -> str:
    dot = name.rfind(".")
    return name[dot:].lower() if dot > 0 else ""


def validate_file(filename: str | None, content_type: str | None, data: bytes, max_bytes: int) -> ValidatedFile:
    name = safe_display_name(filename)
    ext = _extension(name)
    if ext not in _ALLOWED:
        raise FileProblem("is not a PDF, TXT or JSON file.")
    file_type, allowed_mime = _ALLOWED[ext]

    if len(data) == 0:
        raise FileProblem("is empty.")
    if len(data) > max_bytes:
        raise FileProblem(f"exceeds the {max_bytes // (1024 * 1024)} MB limit.")

    mime = (content_type or "").split(";")[0].strip().lower()
    if mime not in allowed_mime and mime not in _NEUTRAL_MIME:
        raise FileProblem(f"has content type '{mime[:60]}', which does not match a {file_type.upper()} file.")

    # Content checks: the extension and MIME header alone can be faked.
    if file_type == "pdf":
        if b"%PDF-" not in data[:1024]:
            raise FileProblem("does not look like a valid PDF (missing %PDF header).")
    else:
        if b"\x00" in data[:8192]:
            raise FileProblem(f"looks like a binary file, not {file_type.upper()} text.")
        try:
            data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise FileProblem("must be UTF-8 encoded text.") from None

    return ValidatedFile(file_type=file_type, mime_type=mime or None)
