"""
PDF text extraction using PyMuPDF (fitz).

PyMuPDF is chosen over alternatives because:
- No external system dependencies (unlike poppler)
- Fast C-based extraction
- Preserves page-level structure
- Works well with financial PDFs (tables, multi-column layouts)
"""

import hashlib
from dataclasses import dataclass

import fitz  # PyMuPDF


@dataclass
class ExtractedPage:
    """Represents extracted text from a single PDF page."""
    page_number: int
    text: str
    char_count: int


@dataclass
class ExtractedDocument:
    """Full extraction result from a PDF."""
    pages: list[ExtractedPage]
    total_pages: int
    total_chars: int
    file_hash: str


def extract_pdf(file_bytes: bytes) -> ExtractedDocument:
    """
    Extract text from a PDF file.

    Args:
        file_bytes: Raw PDF file content

    Returns:
        ExtractedDocument with per-page text and metadata

    Raises:
        ValueError: If the file is not a valid PDF or has no extractable text
    """
    file_hash = hashlib.sha256(file_bytes).hexdigest()

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as e:
        raise ValueError(f"Failed to open PDF: {e}")

    pages = []
    total_chars = 0

    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        text = page.get_text("text")

        # Clean up common PDF extraction artifacts
        text = _clean_text(text)

        if text.strip():
            extracted = ExtractedPage(
                page_number=page_num + 1,  # 1-indexed
                text=text,
                char_count=len(text),
            )
            pages.append(extracted)
            total_chars += len(text)

    doc.close()

    if not pages:
        raise ValueError("PDF contains no extractable text (may be scanned/image-only)")

    return ExtractedDocument(
        pages=pages,
        total_pages=len(pages),
        total_chars=total_chars,
        file_hash=file_hash,
    )


def _clean_text(text: str) -> str:
    """Clean common PDF text extraction artifacts."""
    # Normalize whitespace (but preserve paragraph breaks)
    lines = text.split("\n")
    cleaned_lines = []

    for line in lines:
        line = line.strip()
        if line:
            cleaned_lines.append(line)
        elif cleaned_lines and cleaned_lines[-1] != "":
            cleaned_lines.append("")

    return "\n".join(cleaned_lines)
