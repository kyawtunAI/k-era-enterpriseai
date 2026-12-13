"""Read raw text out of uploaded files.

A PDF or Word file is not plain text — the words are wrapped in a file format. This
module pulls the readable text out so the rest of the pipeline can use it.

Supported: .pdf (pypdf), .docx (python-docx), .txt / .md (read directly).
"""
from pathlib import Path

from pypdf import PdfReader
from docx import Document


def extract_text(file_path) -> str:
    """Return the text content of a file, chosen by its extension."""
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return _from_pdf(path)
    if suffix == ".docx":
        return _from_docx(path)
    if suffix in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="ignore").strip()

    raise ValueError(f"Unsupported file type: '{suffix}'. Use PDF, DOCX, TXT, or MD.")


def _from_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(pages).strip()


def _from_docx(path: Path) -> str:
    doc = Document(str(path))
    paragraphs = [p.text for p in doc.paragraphs]
    return "\n".join(paragraphs).strip()
