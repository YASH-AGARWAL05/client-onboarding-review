"""Deterministic parsing and extraction for text PDFs and labelled demo files."""

import io
import re
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_PAGES = 50
MAX_PAGE_STREAM_BYTES = 20 * 1024 * 1024
FIELD_LABELS = {
    "company name": "company_name",
    "registration number": "registration_number",
    "invoice number": "invoice_number",
    "invoice date": "invoice_date",
}


class UnreadableDocument(ValueError):
    pass


@dataclass(frozen=True)
class ExtractedValue:
    field_name: str
    value: str
    source_excerpt: str
    page_number: int | None


def parse_document(data: bytes, suffix: str) -> list[tuple[int | None, str]]:
    if not data:
        raise UnreadableDocument("The file is empty")
    if len(data) > MAX_FILE_BYTES:
        raise UnreadableDocument("File exceeds the 8 MB limit")
    if suffix == ".txt":
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise UnreadableDocument("Plain text must use UTF-8") from exc
        if not text.strip():
            raise UnreadableDocument("The text file has no readable content")
        return [(None, text)]
    if suffix != ".pdf" or not data.startswith(b"%PDF-"):
        raise UnreadableDocument("The file is not a valid PDF or text document")
    try:
        reader = PdfReader(io.BytesIO(data), strict=True)
        if reader.is_encrypted:
            raise UnreadableDocument("Password-protected PDFs are not supported")
        if len(reader.pages) > MAX_PAGES:
            raise UnreadableDocument("PDF exceeds the 50-page limit")
        pages = []
        for page_number, page in enumerate(reader.pages, start=1):
            content = page.get_contents()
            if content and len(content.get_data()) > MAX_PAGE_STREAM_BYTES:
                raise UnreadableDocument("PDF page content is too large to process")
            pages.append((page_number, page.extract_text() or ""))
    except (PdfReadError, OSError, ValueError, TypeError, KeyError) as exc:
        if isinstance(exc, UnreadableDocument):
            raise
        raise UnreadableDocument("PDF could not be read") from exc
    if not any(text.strip() for _, text in pages):
        raise UnreadableDocument("No extractable text found. Scanned PDFs need OCR, which is not available")
    return pages


def extract_labelled_fields(pages: list[tuple[int | None, str]]) -> list[ExtractedValue]:
    results: list[ExtractedValue] = []
    seen: set[str] = set()
    for page_number, text in pages:
        for raw_line in text.splitlines():
            line = " ".join(raw_line.split())[:600]
            match = re.match(r"^(Company Name|Registration Number|Invoice Number|Invoice Date)\s*:\s*(.+)$", line, re.IGNORECASE)
            if not match:
                continue
            field_name = FIELD_LABELS[match.group(1).lower()]
            value = match.group(2).strip()[:500]
            if field_name not in seen and value:
                results.append(ExtractedValue(field_name, value, line, page_number))
                seen.add(field_name)
    return results


def normalize_company_name(value: str) -> str:
    words = re.findall(r"[a-z0-9]+", value.casefold())
    if words and words[-1] in {"ltd", "limited", "inc", "incorporated", "llc"}:
        words.pop()
    return " ".join(words)


def normalize_registration(value: str) -> str:
    return "".join(re.findall(r"[a-z0-9]+", value.casefold()))
