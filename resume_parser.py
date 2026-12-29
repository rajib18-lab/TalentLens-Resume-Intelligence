"""Extract readable text from PDF resumes."""

from dataclasses import dataclass

import pymupdf as fitz


MAX_RESUME_CHARS = 40_000


class ResumeParseError(ValueError):
    """Raised when a PDF cannot be read or contains no extractable text."""


@dataclass(frozen=True)
class ExtractedResume:
    text: str
    truncated: bool


def extract_resume_text(pdf_bytes: bytes) -> ExtractedResume:
    """Extract text from a PDF, limiting the amount sent to the language model."""
    if not pdf_bytes:
        raise ResumeParseError("The PDF file is empty.")

    try:
        document = fitz.open(stream=pdf_bytes, filetype="pdf")
        with document:
            text_parts: list[str] = []
            characters_used = 0
            truncated = False

            for page in document:
                page_text = page.get_text()
                if not page_text:
                    continue
                separator_length = 1 if text_parts else 0
                characters_remaining = (
                    MAX_RESUME_CHARS - characters_used - separator_length
                )
                if len(page_text) > characters_remaining:
                    if characters_remaining > 0:
                        text_parts.append(page_text[:characters_remaining])
                    truncated = True
                    break
                text_parts.append(page_text)
                characters_used += separator_length + len(page_text)

    except (fitz.FileDataError, fitz.EmptyFileError, RuntimeError, ValueError) as exc:
        raise ResumeParseError("This PDF is unreadable or password-protected.") from exc

    text = "\n".join(text_parts).strip()
    if not text:
        raise ResumeParseError("Could not read PDF: no selectable text was found.")

    return ExtractedResume(text=text, truncated=truncated)
