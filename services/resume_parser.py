"""Secure PDF validation and text extraction using PyMuPDF (fitz)."""

from __future__ import annotations

import os
import uuid
from pathlib import Path
import fitz  # PyMuPDF
from werkzeug.utils import secure_filename

PDF_MAGIC_BYTES = b"%PDF-"


class ResumeValidationError(ValueError):
    """Raised when an uploaded resume file fails validation or PDF integrity checks."""


def validate_and_extract_pdf(file_bytes: bytes, original_filename: str, max_bytes: int) -> dict:
    """Validate PDF extension, magic header, size, corruption, and empty/scanned state."""
    safe_name = secure_filename(original_filename or "")
    if not safe_name or not safe_name.lower().endswith(".pdf"):
        raise ResumeValidationError("Only PDF resume files (.pdf) are allowed.")

    if not file_bytes:
        raise ResumeValidationError("The uploaded PDF file is empty.")

    if len(file_bytes) > max_bytes:
        mb = max_bytes / (1024 * 1024)
        raise ResumeValidationError(f"File exceeds the maximum allowed size of {mb:.1f} MB.")

    if not file_bytes.lstrip()[:5].startswith(PDF_MAGIC_BYTES):
        raise ResumeValidationError("Invalid file content: file does not appear to be a valid PDF document.")

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise ResumeValidationError("The PDF file appears to be corrupted or unreadable.") from exc

    try:
        if doc.is_encrypted:
            raise ResumeValidationError("Password-protected PDFs cannot be processed. Please upload an unlocked PDF.")
        page_count = len(doc)
        if page_count == 0:
            raise ResumeValidationError("The uploaded PDF contains zero pages.")

        text_parts = []
        image_count = 0
        for page in doc:
            page_text = page.get_text("text") or ""
            if page_text.strip():
                text_parts.append(page_text)
            image_count += len(page.get_images(full=False))
    finally:
        doc.close()

    full_text = "\n\n".join(text_parts).strip()

    if len(full_text) < 25:
        if image_count > 0:
            return {
                "safe_filename": safe_name,
                "page_count": page_count,
                "extracted_text": full_text,
                "extraction_status": "needs_ocr",
                "status_message": (
                    "This PDF appears to be a scanned or image-based resume. "
                    "Optical Character Recognition (OCR) is required to extract text from scanned PDFs. "
                    "Please upload a text-based PDF or add your skills manually."
                ),
            }
        raise ResumeValidationError("The uploaded PDF contains no extractable text.")

    return {
        "safe_filename": safe_name,
        "page_count": page_count,
        "extracted_text": full_text,
        "extraction_status": "processed",
        "status_message": f"Successfully extracted text from {page_count} page(s).",
    }


def save_resume_file(file_bytes: bytes, upload_folder: str) -> tuple[str, Path]:
    """Persist validated PDF under a random UUID filename outside static directory."""
    folder = Path(upload_folder)
    folder.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid.uuid4().hex}.pdf"
    dest = folder / stored_filename
    dest.write_bytes(file_bytes)
    return stored_filename, dest


def delete_resume_file(stored_filename: str, upload_folder: str) -> None:
    if not stored_filename:
        return
    # Prevent path traversal
    safe = os.path.basename(stored_filename)
    path = Path(upload_folder) / safe
    if path.exists() and path.is_file():
        path.unlink()
